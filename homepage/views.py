from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.generic import TemplateView


class IndexView(TemplateView):
    template_name = "homepage/index.html"
    extra_context = {"page_title": "Cosmetic Inventory System"}


def page_not_found(
    request: HttpRequest, exception: Exception
) -> HttpResponse:
    context = {
        "page_title": "404: страница не найдена",
    }
    return render(
        request,
        "404.html",
        context,
        status=404,
    )
