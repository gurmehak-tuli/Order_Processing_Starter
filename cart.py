"""Shopping cart and discounts."""
from decimal import Decimal, ROUND_HALF_UP

from models import CartLine

CENT = Decimal('0.01')
PERCENT_CODES = {'WELCOME10': Decimal('0.90'), 'STUDENT20': Decimal('0.80')}
FIXED_CODES = {'SAVE15': Decimal('15.00')}
VALID_CODES = PERCENT_CODES.keys() | FIXED_CODES.keys() | {'FREESHIP'}


def _validate_quantity(quantity):
    # bool is a subclass of int, so True would otherwise count as 1
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError(f'Quantity must be a positive integer, got {quantity!r}')


class ShoppingCart:
    def __init__(self, user_id, repository):
        self.user_id = user_id
        self.repository = repository
        self.lines = []
        self.discount_code = None

    def add_item(self, sku, quantity):
        """Add stock-checked quantity. Raises ValueError on a bad quantity;
        returns False for an unknown product or insufficient stock."""
        _validate_quantity(quantity)
        product = self.repository.get_product(sku)
        if not product:
            return False
        existing = next((x for x in self.lines if x.sku == sku), None)
        already = existing.quantity if existing else 0
        if product.stock < already + quantity:
            return False
        if existing:
            existing.quantity += quantity
        else:
            self.lines.append(CartLine(sku, product.name, product.price, quantity))
        return True

    def remove_item(self, sku, quantity=None):
        """Remove `quantity` units, or the whole line when quantity is None."""
        if quantity is not None:
            _validate_quantity(quantity)
        for line in self.lines:
            if line.sku == sku:
                if quantity is None or quantity >= line.quantity:
                    self.lines.remove(line)
                else:
                    line.quantity -= quantity
                return True
        return False

    def subtotal(self):
        return sum((line.unit_price * line.quantity for line in self.lines), Decimal('0.00'))

    def total(self):
        """Recomputed from the current lines every time, so edits after a coupon are honoured."""
        amount = self.subtotal()
        if self.discount_code in PERCENT_CODES:
            amount *= PERCENT_CODES[self.discount_code]
        elif self.discount_code in FIXED_CODES:
            amount = max(Decimal('0.00'), amount - FIXED_CODES[self.discount_code])
        return amount.quantize(CENT, rounding=ROUND_HALF_UP)

    def apply_discount(self, code):
        """One coupon per cart: a valid code replaces the previous one; an invalid code changes nothing."""
        code = (code or '').strip().upper()
        if code not in VALID_CODES:
            return False
        self.discount_code = code
        return True

    def clear(self):
        self.lines = []
        self.discount_code = None

    def load(self):
        """Replace the cart with the saved one. Returns SKUs that could not be restored."""
        self.lines = []
        skipped = []
        for sku, quantity in self.repository.get_saved_cart(self.user_id):
            if not self.add_item(sku, quantity):
                skipped.append(sku)
        return skipped

    def save(self):
        self.repository.save_cart(self.user_id, self.lines)
