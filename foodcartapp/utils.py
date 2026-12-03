from collections import defaultdict

from .models import RestaurantMenuItem


def get_menu_index():
    menu_items = RestaurantMenuItem.objects.filter(
        availability=True
    ).values_list(
        'restaurant_id',
        'restaurant__name',
        'product_id',
    )

    restaurants_by_product = defaultdict(set)
    restaurant_names = {}

    for restaurant_id, restaurant_name, product_id in menu_items:
        restaurant_names[restaurant_id] = restaurant_name
        restaurants_by_product[product_id].add(restaurant_id)

    return restaurants_by_product, restaurant_names


def get_suitable_restaurant_ids(order_items, menu_index):
    restaurants_by_product, _ = menu_index

    product_ids = {item.product_id for item in order_items}

    if not product_ids:
        return set()

    return set.intersection(*(
        restaurants_by_product.get(product_id, set())
        for product_id in product_ids
    ))