from decimal import Decimal

import pytest

from cart import ShoppingCart


@pytest.fixture
def cart(repo):
    return ShoppingCart('alice', repo)


@pytest.mark.parametrize('bad', [0, -1, 1.5, '2', True, None])
def test_add_item_rejects_invalid_quantity(cart, bad):
    with pytest.raises(ValueError):
        cart.add_item('USB-01', bad)
    assert cart.lines == []


def test_add_unknown_product_returns_false(cart):
    assert cart.add_item('NOPE', 1) is False
    assert cart.lines == []


def test_duplicate_add_merges_and_checks_combined_stock(cart):
    assert cart.add_item('LAP-01', 3)
    assert cart.add_item('LAP-01', 2)          # 5 == stock, allowed
    assert cart.add_item('LAP-01', 1) is False  # 6 > stock
    assert len(cart.lines) == 1 and cart.lines[0].quantity == 5


def test_remove_item_partial_full_and_missing(cart):
    cart.add_item('USB-01', 5)
    assert cart.remove_item('USB-01', 2) and cart.lines[0].quantity == 3
    assert cart.remove_item('USB-01') and cart.lines == []
    assert cart.remove_item('USB-01') is False


@pytest.mark.parametrize('bad', [0, -3])
def test_remove_item_rejects_non_positive_quantity(cart, bad):
    cart.add_item('USB-01', 2)
    with pytest.raises(ValueError):
        cart.remove_item('USB-01', bad)
    assert cart.lines[0].quantity == 2


def test_subtotal_is_exact_decimal(cart):
    cart.add_item('USB-01', 3)  # 3 x 9.99 is 29.969999... in float
    assert cart.subtotal() == Decimal('29.97')
    assert cart.total() == Decimal('29.97')


def test_percentage_discount_rounds_to_cents(cart):
    cart.add_item('MOU-01', 1)  # 29.95 * 0.9 = 26.955 -> 26.96
    assert cart.apply_discount('WELCOME10')
    assert cart.total() == Decimal('26.96')


def test_discount_is_recomputed_after_cart_edit(cart):
    cart.add_item('MOU-01', 2)
    cart.apply_discount('STUDENT20')
    assert cart.total() == Decimal('47.92')
    cart.remove_item('MOU-01', 1)
    assert cart.total() == Decimal('23.96')
    cart.add_item('USB-01', 1)
    assert cart.total() == Decimal('31.95')  # (29.95 + 9.99) * 0.8 = 31.952


def test_discounts_do_not_stack(cart):
    cart.add_item('MOU-01', 2)
    cart.apply_discount('WELCOME10')
    cart.apply_discount('STUDENT20')
    assert cart.discount_code == 'STUDENT20'
    assert cart.total() == Decimal('47.92')  # 20% only, not 28%


@pytest.mark.parametrize('qty, expected', [(1, '0.00'), (2, '4.98')])
def test_fixed_discount_boundaries(cart, qty, expected):
    cart.add_item('USB-01', qty)  # 9.99 (< 15) and 19.98 (> 15)
    cart.apply_discount('SAVE15')
    assert cart.total() == Decimal(expected)


def test_invalid_coupon_keeps_existing_discount(cart):
    cart.add_item('MOU-01', 1)
    cart.apply_discount('welcome10 ')  # normalized
    assert cart.apply_discount('BOGUS') is False
    assert cart.discount_code == 'WELCOME10'


def test_repeated_load_does_not_duplicate(repo, cart):
    cart.add_item('USB-01', 2)
    cart.save()
    fresh = ShoppingCart('alice', repo)
    fresh.load()
    fresh.load()
    assert [(line.sku, line.quantity) for line in fresh.lines] == [('USB-01', 2)]


def test_load_skips_items_that_are_no_longer_in_stock(repo, cart):
    cart.add_item('LAP-01', 4)
    cart.add_item('USB-01', 1)
    cart.save()
    with repo._transaction() as conn:
        conn.execute("UPDATE products SET stock = 2 WHERE sku = 'LAP-01'")
    fresh = ShoppingCart('alice', repo)
    assert fresh.load() == ['LAP-01']
    assert [line.sku for line in fresh.lines] == ['USB-01']
