from django.urls import path

from . import views

app_name = "tophub"

urlpatterns = [
    # Pages
    path("", views.home, name="home"),
    path("notbuklar/", views.notebooks, name="notebooks"),
    path("kisi/", views.male_section, name="male_section"),
    path("qadin/", views.female_section, name="female_section"),
    path("choose-role/", views.choose_role, name="choose_role"),

    # Auth
    path("auth/", views.auth_page, name="auth"),
    path("logout/", views.logout_view, name="logout"),

    # Cart
    path("cart/", views.cart_detail, name="cart"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),

    # Favorites
    path("favorites/", views.favorites_detail, name="favorites"),
    path("favorites/toggle/<int:product_id>/", views.favorite_toggle, name="favorite_toggle"),
]