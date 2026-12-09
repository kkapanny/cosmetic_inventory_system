import pytest
from django.urls import resolve, reverse


@pytest.mark.parametrize(
    ("name", "path"),
    [
        ("products:list", "/products/"),
        ("products:create", "/products/create/"),
        ("products:attention", "/products/attention/"),
        ("products:statistics", "/products/statistics/"),
    ],
)
def test_named_public_product_routes_resolve(name, path) -> None:
    assert reverse(name) == path
    assert resolve(path).view_name == name


@pytest.mark.parametrize(
    ("name", "suffix"),
    [
        ("products:detail", "/"),
        ("products:update", "/edit/"),
        ("products:delete", "/delete/"),
    ],
)
def test_named_product_routes_use_slug(product, name, suffix) -> None:
    path = f"/products/{product.slug}{suffix}"

    assert reverse(name, kwargs={"slug": product.slug}) == path
    assert resolve(path).view_name == name
    assert resolve(path).kwargs == {"slug": product.slug}
