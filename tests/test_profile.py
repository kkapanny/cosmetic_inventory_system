import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse


@pytest.fixture
def users():
    model = get_user_model()
    owner = model.objects.create_user(
        username="profile-owner",
        name="Владелец",
        email="owner@example.com",
        password="Owner-safe-pass-12345",
    )
    other = model.objects.create_user(
        username="profile-other",
        name="Другой пользователь",
        email="other@example.com",
        password="Other-safe-pass-12345",
    )
    yield owner, other
    owner.delete()
    other.delete()


def test_profile_requires_login_for_get_and_post(users) -> None:
    owner, _ = users
    client = Client(HTTP_HOST="localhost")
    url = reverse("users:profile")

    for response in (
        client.get(url),
        client.post(url, {"name": "Чужое имя", "email": "new@example.com"}),
    ):
        assert response.status_code == 302
        assert response.url == f"{reverse('users:login')}?next={url}"
    owner.refresh_from_db()
    assert owner.name == "Владелец"


def test_profile_shows_only_current_user_and_editable_fields(users) -> None:
    owner, other = users
    client = Client(HTTP_HOST="localhost")
    client.force_login(owner)
    response = client.get(reverse("users:profile"))
    html = response.content.decode()

    assert response.status_code == 200
    assert response.templates[0].name == "registration/profile.html"
    assert response.context["object"].pk == owner.pk
    assert list(response.context["form"].fields) == ["name", "email"]
    assert 'id="profile-username"' in html
    assert "readonly" in html
    assert owner.username in html
    assert owner.email in html
    assert other.email not in html
    assert 'href="/users/profile/"' in html
    assert 'name="csrfmiddlewaretoken"' in html
    assert client.get(f"/users/profile/{other.pk}/").status_code == 404


def test_profile_updates_own_name_and_email_only(users) -> None:
    owner, other = users
    client = Client(HTTP_HOST="localhost")
    client.force_login(owner)
    response = client.post(
        reverse("users:profile"),
        {
            "name": "  Новое   имя  ",
            "email": "NEW@example.com",
            "username": other.username,
            "is_staff": "on",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("users:profile")
    assert str(client.session["_auth_user_id"]) == str(owner.pk)
    owner.refresh_from_db()
    other.refresh_from_db()
    assert owner.name == "Новое имя"
    assert owner.email == "new@example.com"
    assert owner.username == "profile-owner"
    assert owner.is_staff is False
    assert other.name == "Другой пользователь"
    assert other.email == "other@example.com"
    assert "Новое имя" in client.get(response.url).content.decode()


@pytest.mark.parametrize(
    ("name", "email", "error_field"),
    [
        ("", "valid@example.com", "name"),
        ("Новое имя", "bad-email", "email"),
        ("Новое имя", "OTHER@example.com", "email"),
    ],
)
def test_profile_rejects_invalid_edits(
    users, name, email, error_field
) -> None:
    owner, _ = users
    client = Client(HTTP_HOST="localhost")
    client.force_login(owner)
    response = client.post(
        reverse("users:profile"), {"name": name, "email": email}
    )

    assert response.status_code == 200
    assert error_field in response.context["form"].errors
    owner.refresh_from_db()
    assert owner.name == "Владелец"
    assert owner.email == "owner@example.com"


def test_profile_requires_csrf_token(users) -> None:
    owner, _ = users
    client = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    client.force_login(owner)
    response = client.post(
        reverse("users:profile"),
        {"name": "Подмена", "email": "new@example.com"},
    )

    assert response.status_code == 403
    owner.refresh_from_db()
    assert owner.name == "Владелец"
