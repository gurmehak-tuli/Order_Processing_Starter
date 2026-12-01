"""SQLite persistence. All queries are parameterized; multi-step writes are atomic."""
import sqlite3
from contextlib import contextmanager
from decimal import Decimal

from models import OrderResult, Product


class OutOfStockError(Exception):
    pass


class StoreRepository:
    def __init__(self, db_path='shop.db'):
        self.db_path = db_path

    @contextmanager
    def _transaction(self):
        """Commit on success, roll back on any exception, always close."""
        conn = sqlite3.connect(self.db_path, timeout=5)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def get_product(self, sku):
        with self._transaction() as conn:
            row = conn.execute('SELECT sku, name, price, stock FROM products WHERE sku = ?', (sku,)).fetchone()
        if not row:
            return None
        sku, name, price, stock = row
        return Product(sku, name, Decimal(str(price)), stock)

    def get_saved_cart(self, user_id):
        with self._transaction() as conn:
            return conn.execute('SELECT sku, quantity FROM saved_cart WHERE user_id = ?', (user_id,)).fetchall()

    def save_cart(self, user_id, lines):
        with self._transaction() as conn:
            conn.execute('DELETE FROM saved_cart WHERE user_id = ?', (user_id,))
            conn.executemany('INSERT INTO saved_cart VALUES (?, ?, ?)',
                             [(user_id, line.sku, line.quantity) for line in lines])

    def reserve_order(self, user_id, amount, request_id, lines):
        """In one transaction: record a pending order and take stock for every line.
        Raises OutOfStockError (nothing is changed) or sqlite3.IntegrityError on a duplicate request_id."""
        with self._transaction() as conn:
            cur = conn.execute("INSERT INTO orders(user_id, amount, status, request_id) VALUES (?, ?, 'pending', ?)",
                               (user_id, str(amount), request_id))
            for line in lines:
                updated = conn.execute('UPDATE products SET stock = stock - ? WHERE sku = ? AND stock >= ?',
                                       (line.quantity, line.sku, line.quantity)).rowcount
                if updated == 0:
                    raise OutOfStockError(line.sku)
            return cur.lastrowid

    def finalize_order(self, order_id, status, lines, restock):
        """Set the final status; when restock is True, return the reserved stock in the same transaction."""
        with self._transaction() as conn:
            conn.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))
            if restock:
                conn.executemany('UPDATE products SET stock = stock + ? WHERE sku = ?',
                                 [(line.quantity, line.sku) for line in lines])

    def get_order_by_request_id(self, request_id):
        with self._transaction() as conn:
            row = conn.execute('SELECT id, status, amount FROM orders WHERE request_id = ?', (request_id,)).fetchone()
        return OrderResult(row[0], row[1], Decimal(str(row[2]))) if row else None

    def list_orders(self, user_id):
        with self._transaction() as conn:
            return conn.execute('SELECT id, user_id, amount, status FROM orders WHERE user_id = ? ORDER BY id DESC',
                                (user_id,)).fetchall()
