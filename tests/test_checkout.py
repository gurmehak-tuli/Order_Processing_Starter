from decimal import Decimal

import pytest

from cart import ShoppingCart
from checkout import CheckoutService
from payments import FakePaymentGateway


class ExplodingGateway:
    def __init__(self):
        self.calls = 0

    def charge(self, amount, payment_token):
        self.calls += 1
        raise TimeoutError('gateway unreachable')


def stock(repo, sku):
    return repo.get_product(sku).stock


@pytest.fixture
def cart(repo):
    c = ShoppingCart('alice', repo)
    c.add_item('MOU-01', 2)
    c.apply_discount('WELCOME10')
    c.save()
    return c


def test_empty_cart_is_rejected_without_charging(repo):
    gateway = FakePaymentGateway()
    result = CheckoutService(repo, gateway).checkout(ShoppingCart('alice', repo), 'TEST_TOKEN', 'r1')
    assert result.status == 'empty' and result.order_id is None
    assert gateway.calls == []


def test_missing_request_id_is_rejected(repo, cart):
    with pytest.raises(ValueError):
        CheckoutService(repo, FakePaymentGateway()).checkout(cart, 'TEST_TOKEN', '')


def test_successful_checkout(repo, cart):
    gateway = FakePaymentGateway()
    result = CheckoutService(repo, gateway).checkout(cart, 'TEST_TOKEN', 'r1')
    assert result.status == 'paid' and result.total == Decimal('53.91')
    assert gateway.calls == [(Decimal('53.91'), 'TEST_TOKEN')]
    assert stock(repo, 'MOU-01') == 18
    assert cart.lines == [] and cart.discount_code is None
    assert repo.get_saved_cart('alice') == []


def test_declined_payment_keeps_stock_and_cart(repo, cart):
    result = CheckoutService(repo, FakePaymentGateway(should_approve=False)).checkout(cart, 'TEST_TOKEN', 'r1')
    assert result.status == 'declined'
    assert stock(repo, 'MOU-01') == 20
    assert cart.lines[0].quantity == 2 and cart.discount_code == 'WELCOME10'
    assert repo.get_saved_cart('alice') == [('MOU-01', 2)]


def test_gateway_exception_releases_stock(repo, cart):
    result = CheckoutService(repo, ExplodingGateway()).checkout(cart, 'TEST_TOKEN', 'r1')
    assert result.status == 'payment_error'
    assert stock(repo, 'MOU-01') == 20
    assert len(cart.lines) == 1


def test_stock_changed_after_adding_blocks_checkout(repo):
    c = ShoppingCart('alice', repo)
    c.add_item('MOU-01', 1)
    c.add_item('LAP-01', 5)
    with repo._transaction() as conn:
        conn.execute("UPDATE products SET stock = 4 WHERE sku = 'LAP-01'")  # someone else bought one
    gateway = FakePaymentGateway()
    result = CheckoutService(repo, gateway).checkout(c, 'TEST_TOKEN', 'r1')
    assert result.status == 'out_of_stock'
    assert gateway.calls == []
    assert stock(repo, 'MOU-01') == 20 and stock(repo, 'LAP-01') == 4  # partial reservation rolled back
    assert repo.list_orders('alice') == []


def test_repeated_checkout_charges_once(repo, cart):
    gateway = FakePaymentGateway()
    service = CheckoutService(repo, gateway)
    first = service.checkout(cart, 'TEST_TOKEN', 'r1')
    cart.add_item('MOU-01', 2)  # simulate a double-click resubmitting the same cart
    second = service.checkout(cart, 'TEST_TOKEN', 'r1')
    assert second == first
    assert len(gateway.calls) == 1
    assert stock(repo, 'MOU-01') == 18
    assert len(repo.list_orders('alice')) == 1


def test_payment_token_is_not_logged(repo, cart, capsys):
    CheckoutService(repo, FakePaymentGateway()).checkout(cart, 'SECRET_TOKEN', 'r1')
    assert 'SECRET_TOKEN' not in capsys.readouterr().out
