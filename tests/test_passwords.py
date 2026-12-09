import re
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.test import Client, override_settings
from django.urls import reverse

from cosmetic_inventory import settings as project_settings


@pytest.fixture
def user():
    account = get_user_model().objects.create_user(
        username="password-test",
        email="password-test@example.com",
        name="Тестовый пользователь",
        password="Old-safe-pass-12345",
    )
    yield account
    account.delete()


def test_file_email_backend_saves_message() -> None:
    assert project_settings.EMAIL_BACKEND.endswith("filebased.EmailBackend")
    assert settings.EMAIL_FILE_PATH == settings.BASE_DIR / "sent_emails"

    with TemporaryDirectory() as directory:
        with override_settings(
            EMAIL_BACKEND=project_settings.EMAIL_BACKEND,
            EMAIL_FILE_PATH=directory,
        ):
            sent = send_mail(
                "Проверка почты",
                "Письмо сохранено.",
                None,
                ["reader@example.com"],
            )
        files = list(Path(directory).iterdir())
        assert sent == 1
        assert len(files) == 1
        message = files[0].read_text()
        assert "reader@example.com" in message
        assert settings.DEFAULT_FROM_EMAIL in message


def test_password_change_requires_login_and_keeps_session(user) -> None:
    client = Client(HTTP_HOST="localhost")
    url = reverse("users:password_change")
    anonymous = client.get(url)
    assert anonymous.status_code == 302
    assert anonymous.url.startswith(reverse("users:login"))

    client.force_login(user)
    page = client.get(url)
    assert page.status_code == 200
    assert "old_password" in page.content.decode()
    assert 'href="/users/password-change/"' in page.content.decode()

    changed = client.post(
        url,
        {
            "old_password": "Old-safe-pass-12345",
            "new_password1": "New-safe-pass-12345",
            "new_password2": "New-safe-pass-12345",
        },
    )
    assert changed.status_code == 302
    assert changed.url == reverse("users:password_change_done")
    assert client.get(changed.url).status_code == 200
    assert str(client.session["_auth_user_id"]) == str(user.pk)
    user.refresh_from_db()
    assert user.check_password("New-safe-pass-12345")


def test_password_reset_email_link_and_new_login(user) -> None:
    client = Client(HTTP_HOST="localhost")
    reset_url = reverse("users:password_reset")
    assert client.get(reset_url).status_code == 200
    assert 'href="/users/password-reset/"' in client.get(
        reverse("users:login")
    ).content.decode()

    with TemporaryDirectory() as directory:
        with override_settings(
            EMAIL_BACKEND=project_settings.EMAIL_BACKEND,
            EMAIL_FILE_PATH=directory,
        ):
            requested = client.post(reset_url, {"email": user.email})
        assert requested.status_code == 302
        assert requested.url == reverse("users:password_reset_done")
        assert client.get(requested.url).status_code == 200
        files = list(Path(directory).iterdir())
        assert len(files) == 1
        message = files[0].read_text()
        assert "password-test@example.com" in message
        match = re.search(
            r"http://localhost(/users/password-reset/[^\s]+/)", message
        )
        assert match is not None

    form_page = client.get(match.group(1), follow=True)
    assert form_page.status_code == 200
    assert form_page.context["validlink"] is True
    assert "new_password1" in form_page.content.decode()
    changed = client.post(
        form_page.request["PATH_INFO"],
        {
            "new_password1": "Reset-safe-pass-12345",
            "new_password2": "Reset-safe-pass-12345",
        },
    )
    assert changed.status_code == 302
    assert changed.url == reverse("users:password_reset_complete")
    assert client.get(changed.url).status_code == 200
    user.refresh_from_db()
    assert user.check_password("Reset-safe-pass-12345")
    reused = client.get(match.group(1), follow=True)
    assert reused.context["validlink"] is False
    assert client.login(
        username=user.username, password="Reset-safe-pass-12345"
    )


def test_reset_does_not_reveal_unknown_or_inactive_email(user) -> None:
    client = Client(HTTP_HOST="localhost")
    url = reverse("users:password_reset")
    user.is_active = False
    user.save(update_fields=["is_active"])

    with TemporaryDirectory() as directory:
        with override_settings(
            EMAIL_BACKEND=project_settings.EMAIL_BACKEND,
            EMAIL_FILE_PATH=directory,
        ):
            unknown = client.post(url, {"email": "unknown@example.com"})
            inactive = client.post(url, {"email": user.email})
        assert unknown.url == reverse("users:password_reset_done")
        assert inactive.url == reverse("users:password_reset_done")
        assert list(Path(directory).iterdir()) == []


def test_invalid_reset_link_and_csrf_rejection(user) -> None:
    client = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    invalid = client.get(
        reverse(
            "users:password_reset_confirm",
            kwargs={"uidb64": "MQ", "token": "invalid-token"},
        )
    )
    assert invalid.status_code == 200
    assert "недействительна" in invalid.content.decode()
    assert client.post(
        reverse("users:password_reset"), {"email": user.email}
    ).status_code == 403
