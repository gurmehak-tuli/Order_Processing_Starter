from decimal import Decimal


def test_get_product_returns_decimal_price(repo):
    assert repo.get_product('LAP-01').price == Decimal('999.99')


def test_get_product_is_not_sql_injectable(repo):
    assert repo.get_product("x' OR '1'='1") is None


def test_saved_cart_is_not_sql_injectable(repo):
    with repo._transaction() as conn:
        conn.execute("INSERT INTO saved_cart VALUES ('bob', 'USB-01', 1)")
    assert repo.get_saved_cart("x' OR '1'='1") == []


def test_list_orders_only_returns_that_users_orders(repo):
    with repo._transaction() as conn:
        conn.execute("INSERT INTO orders(user_id, amount, status, request_id) VALUES ('alice', 1, 'paid', 'r1')")
        conn.execute("INSERT INTO orders(user_id, amount, status, request_id) VALUES ('bob', 2, 'paid', 'r2')")
    assert [row[1] for row in repo.list_orders('alice')] == ['alice']
