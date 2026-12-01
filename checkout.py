"""Checkout coordinator: reserve stock, charge, then confirm or roll back."""
import sqlite3
from decimal import Decimal

from models import OrderResult
from repository import OutOfStockError


class CheckoutService:
    def __init__(self, repository, payment_gateway):
        self.repository = repository
        self.payment_gateway = payment_gateway

    def checkout(self, cart, payment_token, request_id):
        if not cart.lines:
            return OrderResult(None, 'empty', Decimal('0.00'))
        if not request_id or not payment_token:
            raise ValueError('request_id and payment_token are required')

        # Idempotency: a repeated request returns the first result and never charges again.
        previous = self.repository.get_order_by_request_id(request_id)
        if previous:
            return previous

        amount = cart.total()
        try:
            order_id = self.repository.reserve_order(cart.user_id, amount, request_id, cart.lines)
        except OutOfStockError:
            return OrderResult(None, 'out_of_stock', amount)
        except sqlite3.IntegrityError:
            # A concurrent request with the same request_id won the insert.
            previous = self.repository.get_order_by_request_id(request_id)
            if previous is None:
                raise
            return previous

        try:
            response = self.payment_gateway.charge(amount, payment_token)
            status = 'paid' if response.get('approved') is True else 'declined'
        except Exception:  # any gateway failure must still release the reserved stock
            status = 'payment_error'

        self.repository.finalize_order(order_id, status, cart.lines, restock=status != 'paid')
        if status == 'paid':
            cart.clear()
            cart.save()
        return OrderResult(order_id, status, amount)
