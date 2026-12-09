import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse


@pytest.fixture
def existing_user():
    user = get_user_model().objects.create_user(
        username="existing-user",
        email="existing@example.com",
        name="Существующий пользователь",
        password="Existing-safe-pass-12345",
    )
    yield user
    user.delete()


def registration_data(**changes):
    data = {
        "username": "new-user",
        "name": "  Новая   запись  ",
        "email": "new@example.com",
        "password1": "New-safe-pass-12345",
        "password2": "New-safe-pass-12345",
    }
    data.update(changes)
    return data


def test_registration_page_and_login_link() -> None:
    client = Client(HTTP_HOST="localhost")
    page = client.get(reverse("users:register"))

    assert page.status_code == 200
    assert page.templates[0].name == "registration/register.html"
    assert list(page.context["form"].fields) == [
        "username", "name", "email", "password1", "password2"
    ]
    assert 'name="csrfmiddlewaretoken"' in page.content.decode()
    assert 'href="/users/register/"' in client.get(
        reverse("users:login")
    ).content.decode()


def test_registration_creates_user_and_shows_confirmation() -> None:
    client = Client(HTTP_HOST="localhost")
    created = client.post(reverse("users:register"), registration_data())
    user = get_user_model().objects.get(username="new-user")
    try:
        assert created.status_code == 302
        assert created.url == reverse("users:register_done")
        assert user.name == "Новая запись"
        assert user.email == "new@example.com"
        assert user.check_password("New-safe-pass-12345")
        assert user.password != "New-safe-pass-12345"
        assert "_auth_user_id" not in client.session

        done = client.get(created.url)
        assert done.status_code == 200
        assert "Регистрация завершена" in done.content.decode()
        assert 'href="/users/login/"' in done.content.decode()
        assert client.login(
            username="new-user", password="New-safe-pass-12345"
        )
    finally:
        user.delete()


@pytest.mark.parametrize(
    ("changes", "error_field"),
    [
        ({"username": "existing-user"}, "username"),
        ({"email": "EXISTING@example.com"}, "email"),
        ({"email": "invalid-email"}, "email"),
        ({"password2": "Different-safe-pass-12345"}, "password2"),
        ({"name": "   "}, "name"),
    ],
)
def test_registration_rejects_invalid_input(
    existing_user, changes, error_field
) -> None:
    client = Client(HTTP_HOST="localhost")
    response = client.post(
        reverse("users:register"), registration_data(**changes)
    )

    assert response.status_code == 200
    assert error_field in response.context["form"].errors
    assert not get_user_model().objects.filter(username="new-user").exists()


def test_registration_requires_csrf_token() -> None:
    client = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    response = client.post(reverse("users:register"), registration_data())

    assert response.status_code == 403
    assert not get_user_model().objects.filter(username="new-user").exists()
