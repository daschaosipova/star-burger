from collections import defaultdict

import requests
from geopy import distance

from .models import RestaurantMenuItem


def fetch_coordinates(apikey, address):
    base_url = "https://geocode-maps.yandex.ru/1.x"
    try:
        response = requests.get(base_url, params={
            "geocode": address,
            "apikey": apikey,
            "format": "json",
        }, timeout=10)
        response.raise_for_status()
        found_places = response.json()['response']['GeoObjectCollection']['featureMember']
        if not found_places:
            return None
        most_relevant = found_places[0]
        lon, lat = most_relevant['GeoObject']['Point']['pos'].split(" ")
        return lat, lon
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return None


def get_distance_km(coordinates_from, coordinates_to):
    if not coordinates_from or not coordinates_to:
        return None
    return round(distance.distance(coordinates_from, coordinates_to).km, 1)


def get_menu_index():
    menu_items = RestaurantMenuItem.objects.filter(
        availability=True
    ).values_list(
        'restaurant_id',
        'restaurant__name',
        'restaurant__address',
        'product_id',
    )

    restaurants_by_product = defaultdict(set)
    restaurants = {}

    for restaurant_id, restaurant_name, restaurant_address, product_id in menu_items:
        restaurants[restaurant_id] = {
            'name': restaurant_name,
            'address': restaurant_address,
        }
        restaurants_by_product[product_id].add(restaurant_id)

    return restaurants_by_product, restaurants


def get_suitable_restaurant_ids(order_items, menu_index):
    restaurants_by_product, _ = menu_index

    product_ids = {item.product_id for item in order_items}

    if not product_ids:
        return set()

    return set.intersection(*(
        restaurants_by_product.get(product_id, set())
        for product_id in product_ids
    ))