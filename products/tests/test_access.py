import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse

from products.models import Product


def test_nonowner_can_view_card_without_mutation_controls(
    client, product, another_user
) -> None:
    client.defaults["HTTP_HOST"] = "localhost"
    client.force_login(another_user)

    response = client.get(product.get_absolute_url())

    assert response.status_code == 200
    assert response.context["product"] == product
    assert response.context["can_edit_product"] is False
    assert response.context["can_delete_product"] is False
    html = response.content.decode()
    assert reverse("products:update", args=[product.slug]) not in html
    assert reverse("products:delete", args=[product.slug]) not in html


@pytest.mark.parametrize(
    ("codenames", "can_edit", "can_delete"),
    [
        ((), False, False),
        (("manage_any_product",), False, False),
        (("change_product",), False, False),
        (("delete_product",), False, False),
        (("manage_any_product", "change_product"), True, False),
        (("manage_any_product", "delete_product"), False, True),
        (
            ("manage_any_product", "change_product", "delete_product"),
            True,
            True,
        ),
    ],
)
def test_cross_owner_actions_require_override_and_action_permission(
    client, product, another_user, codenames, can_edit, can_delete
) -> None:
    permissions = Permission.objects.filter(
        content_type__app_label="products",
        content_type__model="product",
        codename__in=codenames,
    )
    another_user.user_permissions.add(*permissions)
    client.defaults["HTTP_HOST"] = "localhost"
    client.force_login(another_user)

    update_url = reverse("products:update", args=[product.slug])
    delete_url = reverse("products:delete", args=[product.slug])
    detail = client.get(product.get_absolute_url())
    update = client.get(update_url)
    delete = client.get(delete_url)

    assert detail.context["can_edit_product"] is can_edit
    assert detail.context["can_delete_product"] is can_delete
    assert update.status_code == (200 if can_edit else 404)
    assert delete.status_code == (200 if can_delete else 404)
    assert Product.objects.filter(pk=product.pk).exists()


def test_revoking_override_blocks_foreign_changes(
    client, product, another_user
) -> None:
    permissions = Permission.objects.filter(
        content_type__app_label="products",
        content_type__model="product",
        codename__in=("manage_any_product", "change_product"),
    )
    another_user.user_permissions.add(*permissions)
    client.defaults["HTTP_HOST"] = "localhost"
    client.force_login(another_user)
    update_url = reverse("products:update", args=[product.slug])
    assert client.get(update_url).status_code == 200

    another_user.user_permissions.remove(
        permissions.get(codename="manage_any_product")
    )
    denied = client.post(
        update_url,
        {
            "name": "Чужое изменение",
            "brand": product.brand_id,
            "category": product.category_id,
            "quantity": 0,
            "expiry_date": product.expiry_date,
        },
    )

    assert denied.status_code == 404
    product.refresh_from_db()
    assert product.name == "Тестовое средство"
    assert product.quantity == 2
