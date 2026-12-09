from django.urls import reverse
from django.utils.timezone import localdate

from products.models import Product


def test_catalog_context_and_html_include_new_product(client, product) -> None:
    response = client.get(reverse("products:list"), HTTP_HOST="localhost")

    assert response.status_code == 200
    assert response.templates[0].name == "products/list.html"
    assert product in response.context["products"]
    assert product.name in response.content.decode()


def test_product_detail_uses_saved_object(client, product) -> None:
    response = client.get(product.get_absolute_url(), HTTP_HOST="localhost")

    assert response.status_code == 200
    assert response.templates[0].name == "products/detail.html"
    assert response.context["product"] == product
    assert product.name in response.content.decode()


def test_create_accepts_zero_stock_and_expiry_today(
    authenticated_client, user, product
) -> None:
    count_before = Product.objects.count()
    response = authenticated_client.post(
        reverse("products:create"),
        {
            "name": "Средство с нулевым остатком",
            "brand": product.brand_id,
            "category": product.category_id,
            "quantity": 0,
            "expiry_date": localdate(),
        },
    )

    created = Product.objects.get(name="Средство с нулевым остатком")
    assert response.status_code == 302
    assert response.url == created.get_absolute_url()
    assert Product.objects.count() == count_before + 1
    assert created.owner == user
    assert created.low_stock is True


def test_invalid_create_keeps_inventory_unchanged(
    authenticated_client, product
) -> None:
    count_before = Product.objects.count()
    response = authenticated_client.post(
        reverse("products:create"),
        {
            "name": "Неверное средство",
            "brand": product.brand_id,
            "category": product.category_id,
            "quantity": -1,
            "expiry_date": localdate(),
        },
    )

    assert response.status_code == 200
    assert "quantity" in response.context["form"].errors
    assert Product.objects.count() == count_before
    assert not Product.objects.filter(name="Неверное средство").exists()


def test_statistics_reflect_new_product(client, product) -> None:
    response = client.get(
        reverse("products:statistics"), HTTP_HOST="localhost"
    )

    assert response.status_code == 200
    assert response.templates[0].name == "products/statistics.html"
    assert response.context["totals"]["products_count"] == 4
    assert response.context["totals"]["total_quantity"] == 5
