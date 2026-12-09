from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import User


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверное имя пользователя или пароль.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Имя пользователя"
        self.fields["password"].label = "Пароль"
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class CustomUserCreationForm(UserCreationForm):
    name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(
        label="Электронная почта", required=True, max_length=254
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "name", "email")

    field_order = ["username", "name", "email", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "Этот адрес электронной почты уже используется."
            )
        return email


class UserProfileForm(forms.ModelForm):
    email = forms.EmailField(
        label="Электронная почта", required=True, max_length=254
    )

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {"name": "Имя для отображения"}

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(
            pk=self.instance.pk
        ).exists():
            raise ValidationError(
                "Этот адрес электронной почты уже используется."
            )
        return email
