from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from django.utils.timezone import localdate

from products.forms import ProductForm
from products.models import Brand, Category, Product


@pytest.fixture
def users():
    model = get_user_model()
    owner = model.objects.create_user(
        username="inventory-owner", name="Владелец", password="safe-password"
    )
    other = model.objects.create_user(
        username="inventory-other", name="Другой", password="safe-password"
    )
    admin = model.objects.create_superuser(
        username="inventory-admin",
        email="inventory-admin@example.com",
        password="safe-password",
    )
    yield owner, other, admin
    owner.delete()
    other.delete()
    admin.delete()


@pytest.fixture
def product(users):
    owner, _, _ = users
    item = Product.objects.create(
        name="Тестовое средство доступа",
        brand=Brand.objects.get(name="Maybelline"),
        category=Category.objects.get(name="Лицо"),
        quantity=2,
        expiry_date=localdate() + timedelta(days=90),
        owner=owner,
    )
    yield item
    Product.objects.filter(pk=item.pk).delete()


def client_for(user=None) -> Client:
    client = Client(HTTP_HOST="localhost")
    if user is not None:
        client.force_login(user)
    return client


def product_data(**changes):
    data = {
        "name": "Новое средство",
        "brand": Brand.objects.get(name="Maybelline").pk,
        "category": Category.objects.get(name="Лицо").pk,
        "quantity": 2,
        "expiry_date": localdate() + timedelta(days=90),
    }
    data.update(changes)
    return data


def test_anonymous_users_cannot_create_edit_or_delete(product) -> None:
    client = client_for()
    for route in (
        reverse("products:create"),
        reverse("products:update", args=[product.slug]),
        reverse("products:delete", args=[product.slug]),
    ):
        for response in (client.get(route), client.post(route, {})):
            assert response.status_code == 302
            assert response.url == f"{reverse('users:login')}?next={route}"
    assert Product.objects.filter(pk=product.pk).exists()


def test_creation_ignores_forged_owner(users) -> None:
    owner, other, _ = users
    assert "owner" not in ProductForm.Meta.fields
    client = client_for(owner)
    response = client.post(
        reverse("products:create"), product_data(owner=other.pk)
    )
    item = Product.objects.get(name="Новое средство")
    try:
        assert response.status_code == 302
        assert item.owner_id == owner.pk
    finally:
        item.delete()


def test_other_user_cannot_edit_or_delete_product(users, product) -> None:
    _, other, _ = users
    client = client_for(other)
    update_url = reverse("products:update", args=[product.slug])
    delete_url = reverse("products:delete", args=[product.slug])

    assert client.get(update_url).status_code == 404
    assert client.post(update_url, product_data()).status_code == 404
    assert client.get(delete_url).status_code == 404
    assert client.post(delete_url).status_code == 404
    product.refresh_from_db()
    assert product.name == "Тестовое средство доступа"


def test_owner_can_edit_and_delete_product(users, product) -> None:
    owner, _, _ = users
    client = client_for(owner)
    update_url = reverse("products:update", args=[product.slug])
    delete_url = reverse("products:delete", args=[product.slug])

    assert client.get(update_url).status_code == 200
    updated = client.post(update_url, product_data(owner=99999))
    assert updated.status_code == 302
    product.refresh_from_db()
    assert product.name == "Новое средство"
    assert product.owner_id == owner.pk
    assert client.get(delete_url).status_code == 200
    assert client.post(delete_url).status_code == 302
    assert not Product.objects.filter(pk=product.pk).exists()


def test_public_catalog_hides_actions_from_nonowners(users, product) -> None:
    owner, other, _ = users
    detail_url = product.get_absolute_url()
    for account in (None, other):
        client = client_for(account)
        listing = client.get(reverse("products:list"))
        detail = client.get(detail_url)
        detail_html = detail.content.decode()
        assert listing.status_code == 200
        assert detail.status_code == 200
        assert product.name in detail_html
        assert ('href="/products/create/"' in listing.content.decode()) == (
            account is not None
        )
        assert f'href="/products/{product.slug}/edit/"' not in detail_html
        assert f'href="/products/{product.slug}/delete/"' not in detail_html

    owner_detail = client_for(owner).get(detail_url).content.decode()
    assert f'href="/products/{product.slug}/edit/"' in owner_detail
    assert f'href="/products/{product.slug}/delete/"' in owner_detail


def test_superuser_can_manage_legacy_products(users) -> None:
    _, other, admin = users
    legacy = Product.objects.get(name="Шампунь")
    assert legacy.owner_id is None
    url = reverse("products:update", args=[legacy.slug])
    assert client_for(other).get(url).status_code == 404
    assert client_for(admin).get(url).status_code == 200
    assert f'href="/products/{legacy.slug}/edit/"' in client_for(
        admin
    ).get(legacy.get_absolute_url()).content.decode()
