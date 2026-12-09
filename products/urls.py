from django.urls import path

from . import views


app_name = "products"

urlpatterns = [
    path("", views.ProductListView.as_view(), name="list"),
    path("create/", views.ProductCreateView.as_view(), name="create"),
    path("attention/", views.attention, name="attention"),
    path("statistics/", views.statistics, name="statistics"),
    path(
        "<slug:slug>/edit/",
        views.ProductUpdateView.as_view(),
        name="update",
    ),
    path("<slug:slug>/delete/", views.product_delete, name="delete"),
    path(
        "<slug:slug>/",
        views.ProductDetailView.as_view(),
        name="detail",
    ),
]
