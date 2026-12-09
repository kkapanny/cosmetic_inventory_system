from datetime import timedelta

from django.utils.timezone import localdate

from products.forms import ProductForm
from products.models import Brand, Category


def valid_product_data(**changes) -> dict:
    data = {
        "name": "Тестовая сыворотка",
        "brand": Brand.objects.get(name="Maybelline").pk,
        "category": Category.objects.get(name="Лицо").pk,
        "quantity": 0,
        "expiry_date": localdate(),
    }
    data.update(changes)
    return data


def test_form_accepts_zero_stock_and_expiry_today() -> None:
    form = ProductForm(valid_product_data())

    assert form.is_valid(), form.errors
    product = form.save()
    product.refresh_from_db()
    assert product.quantity == 0
    assert product.low_stock is True
    assert product.expiry_date == localdate()


def test_form_rejects_negative_quantity() -> None:
    form = ProductForm(valid_product_data(quantity=-1))

    assert not form.is_valid()
    assert "quantity" in form.errors


def test_form_rejects_unknown_brand() -> None:
    form = ProductForm(valid_product_data(brand=999_999))

    assert not form.is_valid()
    assert "brand" in form.errors


def test_edit_form_preserves_owner_and_slug(product, another_user) -> None:
    original_owner = product.owner
    original_slug = product.slug
    data = valid_product_data(
        name="Обновлённая сыворотка",
        expiry_date=localdate() + timedelta(days=30),
        owner=another_user.pk,
        slug="forged-slug",
    )
    form = ProductForm(data, instance=product)

    assert form.is_valid(), form.errors
    form.save()
    product.refresh_from_db()
    assert product.name == "Обновлённая сыворотка"
    assert product.owner == original_owner
    assert product.slug == original_slug
