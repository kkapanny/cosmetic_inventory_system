from django.urls import reverse


def test_homepage_opens_with_catalog_link(client) -> None:
    response = client.get(reverse("homepage:index"), HTTP_HOST="localhost")

    assert response.status_code == 200
    assert response.templates[0].name == "homepage/index.html"
    assert b"Cosmetic Inventory System" in response.content
    assert reverse("products:list") in response.content.decode()
