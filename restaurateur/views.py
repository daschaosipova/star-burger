from django import forms
from django.conf import settings
from django.contrib.auth import authenticate, login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Case, IntegerField, Value, When
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views import View

from foodcartapp.models import Order, Product, Restaurant
from foodcartapp.utils import get_menu_index, get_suitable_restaurant_ids
from places.utils import get_distance_km, get_places_coordinates


class Login(forms.Form):
    username = forms.CharField(
        label="Логин",
        max_length=75,
        required=True,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Укажите имя пользователя"}
        ),
    )
    password = forms.CharField(
        label="Пароль",
        max_length=75,
        required=True,
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": "Введите пароль"}
        ),
    )


class LoginView(View):
    def get(self, request, *args, **kwargs):
        form = Login()
        return render(request, "login.html", context={"form": form})

    def post(self, request):
        form = Login(request.POST)

        if form.is_valid():
            username = form.cleaned_data["username"]
            password = form.cleaned_data["password"]

            user = authenticate(request, username=username, password=password)
            if user:
                login(request, user)
                if user.is_staff:  # FIXME replace with specific permission
                    return redirect("restaurateur:RestaurantView")
                return redirect("start_page")

        return render(
            request,
            "login.html",
            context={
                "form": form,
                "invalid": True,
            },
        )


class LogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("restaurateur:login")


def is_manager(user):
    return user.is_staff  # FIXME replace with specific permission


@user_passes_test(is_manager, login_url="restaurateur:login")
def view_products(request):
    restaurants = list(Restaurant.objects.order_by("name"))
    products = list(Product.objects.prefetch_related("menu_items"))

    products_with_restaurant_availability = []
    for product in products:
        availability = {
            item.restaurant_id: item.availability for item in product.menu_items.all()
        }
        ordered_availability = [
            availability.get(restaurant.id, False) for restaurant in restaurants
        ]

        products_with_restaurant_availability.append((product, ordered_availability))

    products_context = {
        "products_with_restaurant_availability": (
            products_with_restaurant_availability
        ),
        "restaurants": restaurants,
    }
    return render(
        request,
        template_name="products_list.html",
        context=products_context,
    )


@user_passes_test(is_manager, login_url="restaurateur:login")
def view_restaurants(request):
    return render(
        request,
        template_name="restaurants_list.html",
        context={
            "restaurants": Restaurant.objects.order_by("name"),
        },
    )


@user_passes_test(is_manager, login_url="restaurateur:login")
def view_orders(request):
    orders = (
        Order.objects.with_total_cost()
        .exclude(status=Order.Status.COMPLETED)
        .select_related("restaurant")
        .prefetch_related("items")
        .annotate(
            status_order=Case(
                When(status=Order.Status.NEW, then=Value(0)),
                When(status=Order.Status.RESTAURANT, then=Value(1)),
                When(status=Order.Status.COURIER, then=Value(2)),
                When(status=Order.Status.COMPLETED, then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            )
        )
        .order_by("status_order", "-created_at")
    )

    restaurants_by_product, restaurants = get_menu_index()

    orders = list(orders)

    addresses = {order.address for order in orders}
    for restaurant in restaurants.values():
        addresses.add(restaurant["address"])

    coordinates_by_address = get_places_coordinates(
        settings.YANDEX_GEOCODER_API_KEY,
        addresses,
    )

    for order in orders:
        order_coordinates = coordinates_by_address.get(order.address)
        order.address_found = bool(order_coordinates)

        if order.restaurant_id:
            order.restaurant_distance = get_distance_km(
                order_coordinates,
                coordinates_by_address.get(order.restaurant.address),
            )
            continue

        if not order.address_found:
            order.suitable_restaurants = []
            continue

        suitable_ids = get_suitable_restaurant_ids(
            order.items.all(),
            (restaurants_by_product, restaurants),
        )

        suitable_restaurants = []
        for restaurant_id in suitable_ids:
            restaurant = restaurants[restaurant_id]
            restaurant_distance = get_distance_km(
                order_coordinates,
                coordinates_by_address.get(restaurant["address"]),
            )
            suitable_restaurants.append(
                {
                    "name": restaurant["name"],
                    "distance": restaurant_distance,
                }
            )

        suitable_restaurants.sort(
            key=lambda restaurant: (
                restaurant["distance"] is None,
                restaurant["distance"],
            ),
        )
        order.suitable_restaurants = suitable_restaurants

    return render(
        request,
        template_name="order_items.html",
        context={
            "order_items": orders,
        },
    )
