import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse


@pytest.fixture
def user():
    account = get_user_model().objects.create_user(
        username="login-test",
        name="Тестовый пользователь",
        password="safe-test-password",
    )
    yield account
    account.delete()


def test_login_page_and_anonymous_navigation() -> None:
    client = Client(HTTP_HOST="localhost")
    response = client.get(reverse("users:login"), {"next": "/products/"})
    html = response.content.decode()

    assert response.status_code == 200
    assert response.templates[0].name == "registration/login.html"
    assert "<title>Вход – Cosmetic Inventory System</title>" in html
    assert "</span> Cosmetic Inventory System" in html
    assert 'name="csrfmiddlewaretoken"' in html
    assert 'name="next" value="/products/"' in html
    assert 'href="/users/login/"' in html
    assert 'action="/users/logout/"' not in html


def test_login_and_logout_flow(user) -> None:
    client = Client(HTTP_HOST="localhost")
    response = client.post(
        reverse("users:login"),
        {"username": user.username, "password": "safe-test-password"},
    )

    assert response.status_code == 302
    assert response.url == reverse("homepage:index")
    assert str(client.session["_auth_user_id"]) == str(user.pk)

    home = client.get(reverse("homepage:index"))
    assert "Тестовый пользователь" in home.content.decode()
    assert 'action="/users/logout/"' in home.content.decode()

    logout = client.post(reverse("users:logout"))
    assert logout.status_code == 302
    assert logout.url == reverse("homepage:index")
    assert "_auth_user_id" not in client.session
    assert 'href="/users/login/"' in client.get("/").content.decode()


def test_login_errors_and_next_redirect(user) -> None:
    client = Client(HTTP_HOST="localhost")
    invalid = client.post(
        reverse("users:login"),
        {"username": user.username, "password": "wrong-password"},
    )
    assert invalid.status_code == 200
    assert "Неверное имя пользователя или пароль" in invalid.content.decode()
    assert "_auth_user_id" not in client.session

    valid = client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "safe-test-password",
            "next": reverse("products:list"),
        },
    )
    assert valid.status_code == 302
    assert valid.url == reverse("products:list")

    unsafe = client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "safe-test-password",
            "next": "https://example.com/",
        },
    )
    assert unsafe.url == reverse("homepage:index")


def test_logout_requires_post_and_csrf(user) -> None:
    client = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    client.force_login(user)

    assert client.get(reverse("users:logout")).status_code == 405
    assert client.post(reverse("users:logout")).status_code == 403
    assert str(client.session["_auth_user_id"]) == str(user.pk)

    page = client.get(reverse("homepage:index"))
    token = page.cookies["csrftoken"].value
    response = client.post(
        reverse("users:logout"),
        {"csrfmiddlewaretoken": token},
    )
    assert response.status_code == 302
    assert "_auth_user_id" not in client.session
