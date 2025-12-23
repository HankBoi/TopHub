from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST, require_http_methods

@require_GET
def guest_home(request):
    return render(request, "guestpage.html")

# -----------------------------
# Session-backed "store" helpers
# -----------------------------
CART_SESSION_KEY = "cart"          # { "<product_id>": quantity_int }
FAV_SESSION_KEY = "favorites"      # [ "<product_id>", ... ]


@dataclass(frozen=True)
class Product:
    id: int
    name: str
    price: str
    category: str


# Minimal catalog (so cart/favorites pages can show *something*).
# You can replace this with real Django models later.
CATALOG: Dict[int, Product] = {
    1: Product(1, "ASUS Vivobook 15", "1200 AZN", "notebooks"),
    2: Product(2, "ASUS Vivobook Go 15 OLED", "1400 AZN", "notebooks"),
    3: Product(3, "Lenovo IdeaPad Slim 3", "1100 AZN", "notebooks"),
    4: Product(4, "HP Laptop 15", "1150 AZN", "notebooks"),
    101: Product(101, "Sweatshirt", "25.99 AZN", "male"),
    102: Product(102, "Hoodie", "39.99 AZN", "male"),
    201: Product(201, "Sweatshirt", "25.99 AZN", "female"),
    202: Product(202, "Hoodie", "39.99 AZN", "female"),
}


def _get_cart(request: HttpRequest) -> Dict[str, int]:
    cart = request.session.get(CART_SESSION_KEY)
    if not isinstance(cart, dict):
        cart = {}
        request.session[CART_SESSION_KEY] = cart
    # Ensure ints
    clean: Dict[str, int] = {}
    for k, v in cart.items():
        try:
            clean[str(int(k))] = int(v)
        except Exception:
            continue
    request.session[CART_SESSION_KEY] = clean
    return clean


def _get_favorites(request: HttpRequest) -> Set[str]:
    fav = request.session.get(FAV_SESSION_KEY)
    if not isinstance(fav, list):
        fav = []
        request.session[FAV_SESSION_KEY] = fav
    out: Set[str] = set()
    for x in fav:
        try:
            out.add(str(int(x)))
        except Exception:
            continue
    request.session[FAV_SESSION_KEY] = sorted(out)
    return out


def _base_context(request: HttpRequest) -> dict:
    cart = _get_cart(request)
    fav = _get_favorites(request)
    return {
        "cart_count": sum(cart.values()),
        "favorites_count": len(fav),
        "is_authenticated": request.user.is_authenticated,
    }


def _wants_json(request: HttpRequest) -> bool:
    # Helpful for fetch/ajax later
    accept = request.headers.get("Accept", "")
    return "application/json" in accept or request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _redirect_back(request: HttpRequest, fallback_name: str = "home") -> HttpResponse:
    ref = request.META.get("HTTP_REFERER")
    if ref:
        return redirect(ref)
    return redirect(fallback_name)


# -----------------------------
# Page views (render your HTMLs)
# -----------------------------
@require_GET
def home(request: HttpRequest) -> HttpResponse:
    # Guest landing page
    # guestpage.html has the same header structure (heart/cart icons + login button). 
    return render(request, "guestpage.html", _base_context(request))


@require_GET
def notebooks(request: HttpRequest) -> HttpResponse:
    # Notbuklar.html includes notebook cards + "Səbətə əlavə et" and heart icons. 
    return render(request, "Notbuklar.html", _base_context(request))


@require_GET
def male_section(request: HttpRequest) -> HttpResponse:
    # MaleSection.html has product boxes and "Səbətə əlavə et". 
    return render(request, "MaleSection.html", _base_context(request))


@require_GET
def female_section(request: HttpRequest) -> HttpResponse:
    # FemaleSection.html has product boxes and "Səbətə əlavə et". 
    return render(request, "FemaleSection.html", _base_context(request))


@require_http_methods(["GET", "POST"])
def choose_role(request: HttpRequest) -> HttpResponse:
    """
    WRU.html: lets user choose buyer/seller. 
    For now we just store the role in session and redirect.
    """
    if request.method == "POST":
        role = request.POST.get("role")
        if role in {"buyer", "seller"}:
            request.session["role"] = role
            request.session.modified = True
            messages.success(request, f"Rol seçildi: {role}")
            # buyers go to shop; sellers could go to an admin/seller panel later
            return redirect("home" if role == "buyer" else "auth")
        messages.error(request, "Rol seçimi tapılmadı.")
    return render(request, "WRU.html", _base_context(request))


# --------------------------------
# Auth (uses your LogIn.html design)
# --------------------------------
@require_http_methods(["GET", "POST"])
def auth_page(request: HttpRequest) -> HttpResponse:
    """
    Your LogIn.html contains both Sign up and Sign in forms (toggle with JS). 

    IMPORTANT:
    - In the HTML, inputs currently don't have 'name=""' attributes. Without them, Django receives nothing.
      Add names like: name, email, password for register; email, password for login; plus hidden action=login/register.
    """
    if request.method == "POST":
        action = (request.POST.get("action") or "").lower().strip()

        if action == "register":
            name = (request.POST.get("name") or "").strip()
            email = (request.POST.get("email") or "").strip().lower()
            password = request.POST.get("password") or ""

            if not email or not password:
                messages.error(request, "Email və şifrə mütləqdir.")
                return _redirect_back(request, "auth")

            if User.objects.filter(username=email).exists():
                messages.error(request, "Bu email ilə artıq hesab var.")
                return _redirect_back(request, "auth")

            user = User.objects.create_user(username=email, email=email, password=password)
            if name:
                user.first_name = name
                user.save(update_fields=["first_name"])

            login(request, user)
            messages.success(request, "Qeydiyyat tamamlandı. Xoş gəlmisiniz!")
            return redirect("home")

        if action == "login":
            email = (request.POST.get("email") or "").strip().lower()
            password = request.POST.get("password") or ""

            user = authenticate(request, username=email, password=password)
            if user is None:
                messages.error(request, "Email və ya şifrə yanlışdır.")
                return _redirect_back(request, "auth")

            login(request, user)
            messages.success(request, "Uğurla daxil oldunuz.")
            return redirect("home")

        messages.error(request, "Action düzgün deyil (login/register).")

    # If already logged in, you can send them to home.
    if request.user.is_authenticated:
        return redirect("home")

    return render(request, "LogIn.html", _base_context(request))


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    messages.info(request, "Çıxış edildi.")
    return redirect("home")


# -----------------------------
# Cart endpoints (session based)
# -----------------------------
@require_POST
def cart_add(request: HttpRequest, product_id: int) -> HttpResponse:
    cart = _get_cart(request)
    key = str(product_id)
    qty = int(request.POST.get("qty") or 1)
    qty = max(1, min(qty, 99))
    cart[key] = cart.get(key, 0) + qty
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True

    if _wants_json(request):
        return JsonResponse({"ok": True, "cart_count": sum(cart.values())})
    messages.success(request, "Məhsul səbətə əlavə olundu.")
    return _redirect_back(request, "home")


@require_POST
def cart_remove(request: HttpRequest, product_id: int) -> HttpResponse:
    cart = _get_cart(request)
    key = str(product_id)
    if key in cart:
        del cart[key]
        request.session[CART_SESSION_KEY] = cart
        request.session.modified = True

    if _wants_json(request):
        return JsonResponse({"ok": True, "cart_count": sum(cart.values())})
    messages.info(request, "Məhsul səbətdən silindi.")
    return _redirect_back(request, "home")


@require_GET
def cart_detail(request: HttpRequest) -> HttpResponse:
    cart = _get_cart(request)
    items: List[dict] = []
    for pid_str, qty in cart.items():
        pid = int(pid_str)
        p = CATALOG.get(pid)
        items.append({
            "id": pid,
            "name": p.name if p else f"Product #{pid}",
            "price": p.price if p else "",
            "qty": qty,
        })

    ctx = _base_context(request) | {"cart_items": items}
    # If you make templates/cart.html later, it will render nicely.
    # For now, return JSON if requested, otherwise a minimal HTML response.
    if _wants_json(request):
        return JsonResponse({"items": items, "cart_count": ctx["cart_count"]})

    return render(request, "cart.html", ctx) if _template_exists("cart.html") else HttpResponse(_mini_list_page("Səbət", items))


# -----------------------------
# Favorites endpoints (session)
# -----------------------------
@require_POST
def favorite_toggle(request: HttpRequest, product_id: int) -> HttpResponse:
    fav = _get_favorites(request)
    key = str(product_id)
    if key in fav:
        fav.remove(key)
        added = False
    else:
        fav.add(key)
        added = True
    request.session[FAV_SESSION_KEY] = sorted(fav)
    request.session.modified = True

    if _wants_json(request):
        return JsonResponse({"ok": True, "added": added, "favorites_count": len(fav)})
    messages.success(request, "Seçilmişlərə əlavə edildi." if added else "Seçilmişlərdən çıxarıldı.")
    return _redirect_back(request, "home")


@require_GET
def favorites_detail(request: HttpRequest) -> HttpResponse:
    fav = _get_favorites(request)
    items: List[dict] = []
    for pid_str in sorted(fav):
        pid = int(pid_str)
        p = CATALOG.get(pid)
        items.append({
            "id": pid,
            "name": p.name if p else f"Product #{pid}",
            "price": p.price if p else "",
        })

    ctx = _base_context(request) | {"favorite_items": items}
    if _wants_json(request):
        return JsonResponse({"items": items, "favorites_count": ctx["favorites_count"]})

    return render(request, "favorites.html", ctx) if _template_exists("favorites.html") else HttpResponse(_mini_list_page("Seçilmişlər", items))


# -----------------------------
# Small helpers (no extra files)
# -----------------------------
def _mini_list_page(title: str, items: List[dict]) -> str:
    rows = "\n".join(
        f"<li>#{i.get('id')}: {i.get('name')} — {i.get('price','')} "
        f"{'x'+str(i.get('qty')) if 'qty' in i else ''}</li>"
        for i in items
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{title}</title></head>
<body style="font-family:system-ui;padding:24px">
<h1>{title}</h1>
<ul>{rows or "<li>Boşdur.</li>"}</ul>
<p><a href="{reverse('home')}">← geri</a></p>
</body></html>"""


def _template_exists(template_name: str) -> bool:
    # Safe check without importing template engine directly.
    try:
        from django.template.loader import get_template
        get_template(template_name)
        return True
    except Exception:
        return False
