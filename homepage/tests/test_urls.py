from django.urls import resolve, reverse


def test_homepage_route_resolves_to_index_view() -> None:
    url = reverse("homepage:index")

    assert url == "/"
    assert resolve(url).view_name == "homepage:index"
