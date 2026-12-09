from datetime import date, timedelta

import pytest

from products.models import Product


@pytest.mark.parametrize(
    ("query", "found"),
    [
        ("Тестовое", True),
        ("Maybelline", True),
        ("Лицо", True),
        ("Несуществующее", False),
    ],
)
def test_matching_searches_product_brand_and_category(
    product, query, found
) -> None:
    assert (
        Product.objects.matching(query).filter(pk=product.pk).exists()
        is found
    )


def test_category_filter_accepts_empty_value_and_excludes_other_category(
    product,
) -> None:
    assert Product.objects.in_category("").filter(pk=product.pk).exists()
    assert Product.objects.in_category("Лицо").filter(pk=product.pk).exists()
    assert not Product.objects.in_category("Глаза").filter(
        pk=product.pk
    ).exists()


def test_attention_query_includes_low_stock_or_near_expiry(product) -> None:
    today = date(2027, 1, 1)
    deadline = today + timedelta(days=30)
    product.quantity = 2
    product.expiry_date = deadline + timedelta(days=1)
    product.save(update_fields=["quantity", "expiry_date"])

    selected = Product.objects.needing_attention(deadline)
    assert not selected.filter(pk=product.pk).exists()

    product.expiry_date = deadline
    product.save(update_fields=["expiry_date"])
    assert selected.filter(pk=product.pk).exists()

    product.expiry_date = deadline + timedelta(days=1)
    product.quantity = 1
    product.save(update_fields=["expiry_date", "quantity"])
    assert selected.filter(pk=product.pk).exists()


def test_queryset_filters_can_be_chained_with_related_objects(product) -> None:
    product.quantity = 1
    product.save(update_fields=["quantity"])

    result = (
        Product.objects.matching("Тестовое")
        .in_category("Лицо")
        .needing_attention(date(2027, 1, 1))
        .with_inventory_relations()
        .get(pk=product.pk)
    )

    assert result == product
    assert set(result._state.fields_cache) == {"brand", "category"}
