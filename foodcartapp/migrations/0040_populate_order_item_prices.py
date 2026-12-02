from django.db import migrations


def populate_order_item_prices(apps, schema_editor):
    OrderItem = apps.get_model('foodcartapp', 'OrderItem')

    for item in OrderItem.objects.select_related('product').iterator():
        item.price = item.product.price
        item.save(update_fields=['price'])


class Migration(migrations.Migration):

    dependencies = [
        ('foodcartapp', '0039_orderitem_price'),
    ]

    operations = [
        migrations.RunPython(
            populate_order_item_prices,
            migrations.RunPython.noop,
        ),
    ]
