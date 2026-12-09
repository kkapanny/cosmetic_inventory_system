from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction

from products.models import Product


def test_product_is_linked_to_owner_brand_and_category(product, user) -> None:
    saved = Product.objects.get(pk=product.pk)

    assert saved.owner == user
    assert user.products.get(pk=product.pk) == saved
    assert saved.brand.products.get(pk=product.pk) == saved
    assert saved.category.products.get(pk=product.pk) == saved


@pytest.mark.parametrize(
    ("quantity", "low_stock", "status"),
    [
        (0, True, "Средство закончилось"),
        (1, True, "Заканчивается, стоит добавить в список покупок"),
        (2, False, "В наличии"),
    ],
)
def test_stock_status_matches_generated_low_stock_flag(
    product, quantity, low_stock, status
) -> None:
    product.quantity = quantity
    product.save(update_fields=["quantity"])
    product.refresh_from_db()

    assert product.low_stock is low_stock
    assert product.get_quantity_status() == status


@pytest.mark.parametrize(
    ("days_left", "status"),
    [
        (-1, "Просрочено! Необходимо утилизировать"),
        (0, "Срок годности истекает через 0 дн. Пора заменить"),
        (30, "Срок годности истекает через 30 дн. Пора заменить"),
        (31, "Срок годности в порядке (осталось 31 дн.)"),
    ],
)
def test_expiry_status_at_thresholds(product, days_left, status) -> None:
    today = date(2027, 1, 1)
    product.expiry_date = today + timedelta(days=days_left)

    assert product.get_expiry_status(today) == status


@pytest.mark.parametrize(
    ("quantity", "days_left", "needs_restock"),
    [
        (0, 60, True),
        (1, 60, True),
        (2, -1, True),
        (2, 30, True),
        (2, 31, False),
    ],
)
def test_restock_rule_combines_quantity_and_expiry(
    product, quantity, days_left, needs_restock
) -> None:
    today = date(2027, 1, 1)
    product.quantity = quantity
    product.expiry_date = today + timedelta(days=days_left)

    assert product.needs_restock(today) is needs_restock


def test_database_rejects_negative_quantity(product) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Product.objects.filter(pk=product.pk).update(quantity=-1)

    product.refresh_from_db()
    assert product.quantity == 2
