from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils.timezone import localdate

from db.import_sqlite_to_orm import import_inventory
from products.models import Brand, Category, Product


@pytest.fixture(autouse=True)
def inventory_db(db):
    """Give each test an isolated ORM database with the sample inventory."""
    import_inventory()


@pytest.fixture
def user():
    return get_user_model().objects.create_user(
        username="fixture-owner",
        email="owner@example.com",
        password="safe-test-password",
        name="Владелец",
    )


@pytest.fixture
def another_user():
    return get_user_model().objects.create_user(
        username="fixture-other",
        email="other@example.com",
        password="safe-test-password",
        name="Другой пользователь",
    )


@pytest.fixture
def product(user):
    return Product.objects.create(
        name="Тестовое средство",
        brand=Brand.objects.get(name="Maybelline"),
        category=Category.objects.get(name="Лицо"),
        quantity=2,
        expiry_date=localdate() + timedelta(days=90),
        owner=user,
    )


@pytest.fixture
def authenticated_client(client, user):
    client.defaults["HTTP_HOST"] = "localhost"
    client.force_login(user)
    return client
