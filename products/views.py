from datetime import date, timedelta

from django.db.models import Count, F, Sum
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.views.generic import DetailView, ListView

from products.forms import ProductFilterForm, ProductForm
from products.models import Brand, Category, Product


PRODUCTS_PER_PAGE = 6
PRODUCT_SORTS = {
    "expiry": ("expiry_date", "name", "pk"),
    "name": ("name", "pk"),
    "quantity": ("quantity", "name", "pk"),
}


def current_date() -> date:
    return date.today()


def prepare_product_items(
    products,
    today: date,
) -> list[dict[str, object]]:
    return [
        {
            "product": product,
            "needs_attention": product.needs_restock(today),
        }
        for product in products
    ]


class ProductListView(ListView):
    model = Product
    template_name = "products/list.html"
    context_object_name = "products"
    paginate_by = PRODUCTS_PER_PAGE
    allow_empty = True

    def get_queryset(self):
        self.filter_form = ProductFilterForm(self.request.GET or None)
        self.query = ""
        self.selected_category = ""
        self.selected_sort = "expiry"
        if self.filter_form.is_valid():
            self.query = self.filter_form.cleaned_data["q"]
            category = self.filter_form.cleaned_data["category"]
            self.selected_category = category.name if category else ""
            self.selected_sort = self.filter_form.cleaned_data["sort"]
        return (
            Product.objects.with_inventory_relations()
            .matching(self.query)
            .in_category(self.selected_category)
            .order_by(*PRODUCT_SORTS[self.selected_sort])
        )

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get(self.page_kwarg))
        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            page_title="Косметические средства",
            product_items=prepare_product_items(
                context["page_obj"].object_list, current_date()
            ),
            filter_form=self.filter_form,
            query=self.query,
            selected_category=self.selected_category,
            selected_sort=self.selected_sort,
        )
        return context


@require_http_methods(["GET", "POST"])
def product_create(request: HttpRequest) -> HttpResponse:
    form = ProductForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        product = form.save()
        return redirect(product)

    context = {
        "page_title": "Добавить средство",
        "form_description": "Заполните данные косметического средства.",
        "form": form,
        "submit_label": "Сохранить средство",
        "cancel_url": reverse("products:list"),
    }
    return render(request, "products/form.html", context)


@require_http_methods(["GET", "POST"])
def product_update(request: HttpRequest, slug: str) -> HttpResponse:
    product = get_object_or_404(Product, slug=slug)
    form = ProductForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=product,
    )
    if request.method == "POST" and form.is_valid():
        product = form.save()
        return redirect(product)

    context = {
        "page_title": "Редактировать средство",
        "form_description": f"Измените данные средства «{product.name}».",
        "form": form,
        "submit_label": "Сохранить изменения",
        "cancel_url": product.get_absolute_url(),
    }
    return render(request, "products/form.html", context)


@require_http_methods(["GET", "POST"])
def product_delete(request: HttpRequest, slug: str) -> HttpResponse:
    product = get_object_or_404(
        Product.objects.with_inventory_relations(),
        slug=slug,
    )
    if request.method == "POST":
        product.delete()
        return redirect("products:list")

    context = {
        "page_title": "Удалить средство",
        "product": product,
    }
    return render(request, "products/confirm_delete.html", context)


class ProductDetailView(DetailView):
    model = Product
    template_name = "products/detail.html"
    context_object_name = "product"

    def get_queryset(self):
        return Product.objects.with_inventory_relations()

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except Http404:
            return render(
                request,
                "products/not_found.html",
                {
                    "page_title": "Средство не найдено",
                    "product_slug": kwargs["slug"],
                },
                status=404,
            )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = current_date()
        context.update(
            page_title=self.object.name,
            quantity_status=self.object.get_quantity_status(),
            expiry_status=self.object.get_expiry_status(today),
            needs_attention=self.object.needs_restock(today),
        )
        return context


def attention(request: HttpRequest) -> HttpResponse:
    today = current_date()
    deadline = today + timedelta(days=30)
    products_query = (
        Product.objects.with_inventory_relations()
        .needing_attention(deadline)
        .order_by("expiry_date", "name", "pk")
    )
    product_items = prepare_product_items(products_query, today)
    context = {
        "page_title": "Требуют внимания",
        "product_items": product_items,
        "deadline": deadline,
    }
    return render(request, "products/attention.html", context)


def statistics(request: HttpRequest) -> HttpResponse:
    deadline = current_date() + timedelta(days=30)
    totals = Product.objects.aggregate(
        products_count=Count("pk"),
        total_quantity=Sum("quantity", default=0),
        brands_count=Count("brand", distinct=True),
        categories_count=Count("category", distinct=True),
    )
    attention_count = Product.objects.needing_attention(deadline).count()
    category_statistics = (
        Category.objects.annotate(
            products_count=Count("products"),
            total_quantity=Sum("products__quantity", default=0),
        )
        .values(
            "id",
            "products_count",
            "total_quantity",
            category=F("name"),
        )
        .order_by("category")
    )
    brand_statistics = (
        Brand.objects.annotate(
            products_count=Count("products"),
            total_quantity=Sum("products__quantity", default=0),
        )
        .values(
            "id",
            "products_count",
            "total_quantity",
            brand=F("name"),
        )
        .order_by("brand")
    )
    context = {
        "page_title": "Статистика инвентаря",
        "totals": totals,
        "attention_count": attention_count,
        "category_statistics": category_statistics,
        "brand_statistics": brand_statistics,
    }
    return render(request, "products/statistics.html", context)
