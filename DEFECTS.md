# Defects and fixes

1. **SQL injection** (`repository.py`): `get_product` and `get_saved_cart` built SQL from user input with f-strings. Now they use `?` placeholders.
2. **Invalid quantities accepted** (`cart.add_item`): 0, negative, decimal or text quantities were allowed. Now anything that isn't a positive whole number raises `ValueError`.
3. **Stock check ignored existing quantity** (`cart.add_item`): adding 3 + 3 of a product with only 5 in stock was allowed. Now the combined quantity is checked.
4. **Negative remove increased quantity** (`cart.remove_item`): removing -3 added 3. Now it raises `ValueError`.
5. **Discount went stale after editing the cart** (`cart.apply_discount`): the discounted total was saved once, so items added afterwards were free. Coupons could also be stacked. Now the total is recalculated every time and only one coupon applies.
6. **SAVE15 could make the total negative**: a 9.99 cart cost -5.01. Now the lowest total is 0.00.
7. **Float rounding errors**: prices were floats (3 × 9.99 = 29.969999…). Now prices are `Decimal`, rounded to cents.
8. **Loading the saved cart twice doubled it** (`cart.load`): now the cart is cleared before loading.
9. **Declined payment still used up stock** (`checkout.py`): stock was taken before payment and the cart was cleared either way. Now stock is returned and the cart is kept if the payment is declined or fails.
10. **Stock could go negative** (`repository.update_stock`): there was no check at checkout. Now stock is reserved in one transaction and the whole checkout is cancelled if any item runs out.
11. **Repeated checkout charged twice** (`checkout.py`): `request_id` was never checked. Now it is unique, and a repeat request returns the first order without charging again.
12. **Payment token printed to the logs** (`checkout.py`): removed.
13. **`list_orders` returned every user's orders** (`repository.py`): now filtered by `user_id`.
14. **Connections left open on errors** (`repository.py`): now every query uses a helper that rolls back on error and always closes the connection.
15. **Missing `request_id` only printed a warning** (`checkout.py`): now `request_id` and `payment_token` are required.

## Assumptions

- Only one coupon applies at a time. A new valid code replaces the old one.
- FREESHIP is accepted but changes nothing, because the app has no shipping cost.
- If the payment gateway throws an error, the order counts as not paid.
- Retrying with the same `request_id` returns the first result. To try again after a decline, use a new `request_id`.

## Test results

```
$ python -m pytest -q
..................................                                       [100%]
34 passed in 0.09s
```

## CI

![alt text](image.png)
