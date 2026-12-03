from django import forms
from django.db.models import Case, IntegerField, Value, When
from django.shortcuts import redirect, render
from django.views import View
from django.urls import reverse_lazy
from django.contrib.auth.decorators import user_passes_test

from django.contrib.auth import authenticate, login
from django.contrib.auth import views as auth_views


from foodcartapp.models import Order, Product, Restaurant
from foodcartapp.utils import get_menu_index, get_suitable_restaurant_ids


class Login(forms.Form):
    username = forms.CharField(
        label='Логин', max_length=75, required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Укажите имя пользователя'
        })
    )
    password = forms.CharField(
        label='Пароль', max_length=75, required=True,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Введите пароль'
        })
    )


class LoginView(View):
    def get(self, request, *args, **kwargs):
        form = Login()
        return render(request, "login.html", context={
            'form': form
        })

    def post(self, request):
        form = Login(request.POST)

        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']

            user = authenticate(request, username=username, password=password)
            if user:
                login(request, user)
                if user.is_staff:  # FIXME replace with specific permission
                    return redirect("restaurateur:RestaurantView")
                return redirect("start_page")

        return render(request, "login.html", context={
            'form': form,
            'ivalid': True,
        })


class LogoutView(auth_views.LogoutView):
    next_page = reverse_lazy('restaurateur:login')


def is_manager(user):
    return user.is_staff  # FIXME replace with specific permission


@user_passes_test(is_manager, login_url='restaurateur:login')
def view_products(request):
    restaurants = list(Restaurant.objects.order_by('name'))
    products = list(Product.objects.prefetch_related('menu_items'))

    products_with_restaurant_availability = []
    for product in products:
        availability = {item.restaurant_id: item.availability for item in product.menu_items.all()}
        ordered_availability = [availability.get(restaurant.id, False) for restaurant in restaurants]

        products_with_restaurant_availability.append(
            (product, ordered_availability)
        )

    return render(request, template_name="products_list.html", context={
        'products_with_restaurant_availability': products_with_restaurant_availability,
        'restaurants': restaurants,
    })


@user_passes_test(is_manager, login_url='restaurateur:login')
def view_restaurants(request):
    return render(request, template_name="restaurants_list.html", context={
        'restaurants': Restaurant.objects.all(),
    })


@user_passes_test(is_manager, login_url='restaurateur:login')
def view_orders(request):
    orders = (
        Order.objects
        .with_total_cost()
        .exclude(status=Order.Status.COMPLETED)
        .select_related('restaurant')
        .prefetch_related('items')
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
        .order_by('status_order', '-created_at')
    )

    menu_index = get_menu_index()

    orders = list(orders)
    for order in orders:
        suitable_ids = get_suitable_restaurant_ids(
            order.items.all(),
            menu_index,
        )
        restaurant_names = menu_index[1]
        order.suitable_restaurants = [
            restaurant_names[restaurant_id]
            for restaurant_id in suitable_ids
        ]

    return render(request, template_name='order_items.html', context={
        'order_items': orders,
    })
