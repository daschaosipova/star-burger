from collections import defaultdict

from .models import RestaurantMenuItem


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
