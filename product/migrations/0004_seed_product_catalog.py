from django.db import migrations


STARTER_PRODUCTS = (
    {
        'name': 'Everyday Canvas Tote',
        'product_id': 'SC-ACC-001',
        'quantity': 24,
        'category': 'Accessories',
        'description': 'A durable carry-all tote for everyday errands.',
    },
    {
        'name': 'Wireless Headphones',
        'product_id': 'SC-ELE-001',
        'quantity': 12,
        'category': 'Electronics',
        'description': 'Comfortable wireless headphones for work and travel.',
    },
    {
        'name': 'Insulated Travel Mug',
        'product_id': 'SC-HOM-001',
        'quantity': 30,
        'category': 'Home & Kitchen',
        'description': 'A reusable mug designed to keep drinks at the right temperature.',
    },
    {
        'name': 'Classic Notebook',
        'product_id': 'SC-STA-001',
        'quantity': 40,
        'category': 'Stationery',
        'description': 'A lined notebook for notes, plans, and everyday ideas.',
    },
)


def add_starter_products(apps, schema_editor):
    Category = apps.get_model('product', 'Category')
    Product = apps.get_model('product', 'Product')
    database = schema_editor.connection.alias

    for product_data in STARTER_PRODUCTS:
        category, _ = Category.objects.using(database).get_or_create(
            name=product_data['category'],
        )
        Product.objects.using(database).get_or_create(
            product_id=product_data['product_id'],
            defaults={
                'name': product_data['name'],
                'quantity': product_data['quantity'],
                'category': category,
                'description': product_data['description'],
            },
        )


def remove_starter_products(apps, schema_editor):
    Product = apps.get_model('product', 'Product')
    database = schema_editor.connection.alias
    Product.objects.using(database).filter(
        product_id__in=[product['product_id'] for product in STARTER_PRODUCTS],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('product', '0003_product_seller'),
    ]

    operations = [
        migrations.RunPython(add_starter_products, remove_starter_products),
    ]
