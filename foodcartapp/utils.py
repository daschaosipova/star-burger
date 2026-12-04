from collections import defaultdict
from datetime import timedelta

import requests
from django.utils import timezone
from geopy import distance

from places.models import Place

from .models import RestaurantMenuItem

GEOCODER_CACHE_TTL = timedelta(days=30)


def fetch_coordinates(apikey, address):
    base_url = "https://geocode-maps.yandex.ru/1.x"
    try:
        response = requests.get(
            base_url,
            params={
                "geocode": address,
                "apikey": apikey,
                "format": "json",
            },
            timeout=10,
        )
        response.raise_for_status()
        found_places = response.json()["response"]["GeoObjectCollection"][
            "featureMember"
        ]
        if not found_places:
            return None
        most_relevant = found_places[0]
        lon, lat = most_relevant["GeoObject"]["Point"]["pos"].split(" ")
        return lat, lon
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return None


def get_distance_km(coordinates_from, coordinates_to):
    if not coordinates_from or not coordinates_to:
        return None
    return round(distance.distance(coordinates_from, coordinates_to).km, 1)


def get_menu_index():
    menu_items = RestaurantMenuItem.objects.filter(availability=True).values_list(
        "restaurant_id",
        "restaurant__name",
        "restaurant__address",
        "product_id",
    )

    restaurants_by_product = defaultdict(set)
    restaurants = {}

    for restaurant_id, restaurant_name, restaurant_address, product_id in menu_items:
        restaurants[restaurant_id] = {
            "name": restaurant_name,
            "address": restaurant_address,
        }
        restaurants_by_product[product_id].add(restaurant_id)

    return restaurants_by_product, restaurants


def get_suitable_restaurant_ids(order_items, menu_index):
    restaurants_by_product, _ = menu_index

    product_ids = {item.product_id for item in order_items}

    if not product_ids:
        return set()

    return set.intersection(
        *(restaurants_by_product.get(product_id, set()) for product_id in product_ids)
    )


def get_places_coordinates(apikey, addresses):
    addresses = set(addresses)
    places_by_address = {
        place.address: place for place in Place.objects.filter(address__in=addresses)
    }

    coordinates_by_address = {address: None for address in addresses if not address}
    new_places = []
    changed_places = []
    requested_at = timezone.now()
    cache_deadline = requested_at - GEOCODER_CACHE_TTL

    for address in addresses:
        if not address:
            continue

        place = places_by_address.get(address)
        is_fresh = bool(place) and place.requested_at > cache_deadline

        if is_fresh:
            has_coordinates = place.lat is not None and place.lon is not None
            coordinates_by_address[address] = (
                (place.lat, place.lon) if has_coordinates else None
            )
            continue

        coordinates = fetch_coordinates(apikey, address)
        coordinates_by_address[address] = coordinates
        lat, lon = coordinates or (None, None)

        if place:
            place.lat = lat
            place.lon = lon
            place.requested_at = requested_at
            changed_places.append(place)
            continue

        new_places.append(
            Place(
                address=address,
                lat=lat,
                lon=lon,
                requested_at=requested_at,
            )
        )

    if changed_places:
        Place.objects.bulk_update(
            changed_places,
            ["lat", "lon", "requested_at"],
        )
    if new_places:
        Place.objects.bulk_create(new_places, ignore_conflicts=True)

    return coordinates_by_address
