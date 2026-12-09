from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, F, Sum
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from cosmetic_inventory.utils import DataMixin
from products.forms import ProductFilterForm, ProductForm
from products.models import Brand, Category, Product
from products.permissions import can_manage_any_product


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


class ProductListView(DataMixin, ListView):
    model = Product
    template_name = "products/list.html"
    context_object_name = "products"
    allow_empty = True
    title_page = "Косметические средства"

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
            product_items=prepare_product_items(
                context["page_obj"].object_list, current_date()
            ),
            filter_form=self.filter_form,
            query=self.query,
            selected_category=self.selected_category,
            selected_sort=self.selected_sort,
        )
        return context


class ProductCreateView(LoginRequiredMixin, DataMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = "products/form.html"
    http_method_names = ["get", "post"]
    title_page = "Добавить средство"
    extra_context = {
        "form_description": "Заполните данные косметического средства.",
        "submit_label": "Сохранить средство",
        "cancel_url": reverse_lazy("products:list"),
    }

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class ProductUpdateView(LoginRequiredMixin, DataMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = "products/form.html"
    http_method_names = ["get", "post"]
    title_page = "Редактировать средство"
    extra_context = {
        "submit_label": "Сохранить изменения",
    }

    def get_queryset(self):
        queryset = Product.objects.all()
        if can_manage_any_product(
            self.request.user, "products.change_product"
        ):
            return queryset
        return queryset.filter(owner=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            form_description=f"Измените данные средства «{self.object.name}».",
            cancel_url=self.object.get_absolute_url(),
        )
        return context


@login_required
@require_http_methods(["GET", "POST"])
def product_delete(request: HttpRequest, slug: str) -> HttpResponse:
    queryset = Product.objects.with_inventory_relations()
    if not can_manage_any_product(
        request.user, "products.delete_product"
    ):
        queryset = queryset.filter(owner=request.user)
    product = get_object_or_404(
        queryset,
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


class ProductDetailView(DataMixin, DetailView):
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
        is_owner = (
            self.request.user.is_authenticated
            and self.object.owner_id == self.request.user.pk
        )
        return self.get_mixin_context(
            context,
            title=self.object.name,
            quantity_status=self.object.get_quantity_status(),
            expiry_status=self.object.get_expiry_status(today),
            needs_attention=self.object.needs_restock(today),
            can_edit_product=(
                is_owner
                or can_manage_any_product(
                    self.request.user, "products.change_product"
                )
            ),
            can_delete_product=(
                is_owner
                or can_manage_any_product(
                    self.request.user, "products.delete_product"
                )
            ),
        )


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
