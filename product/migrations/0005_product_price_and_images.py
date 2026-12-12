from decimal import Decimal

import django.core.validators
from django.db import migrations, models


STARTER_PRODUCT_DETAILS = {
    'SC-ACC-001': {
        'image': 'products/canvas-tote.svg',
        'price': Decimal('499.00'),
    },
    'SC-ELE-001': {
        'image': 'products/wireless-headphones.svg',
        'price': Decimal('2499.00'),
    },
    'SC-HOM-001': {
        'image': 'products/travel-mug.svg',
        'price': Decimal('599.00'),
    },
    'SC-STA-001': {
        'image': 'products/classic-notebook.svg',
        'price': Decimal('199.00'),
    },
}


def backfill_product_images_and_prices(apps, schema_editor):
    Product = apps.get_model('product', 'Product')
    database = schema_editor.connection.alias

    Product.objects.using(database).filter(image='').update(
        image='products/smartcart-placeholder.svg',
    )
    for product_id, details in STARTER_PRODUCT_DETAILS.items():
        Product.objects.using(database).filter(product_id=product_id).update(
            image=details['image'],
            price=details['price'],
        )


class Migration(migrations.Migration):

    dependencies = [
        ('product', '0004_seed_product_catalog'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='price',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                max_digits=10,
                validators=[django.core.validators.MinValueValidator(Decimal('0.01'))],
            ),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name='product',
            name='image',
            field=models.ImageField(
                default='products/smartcart-placeholder.svg',
                upload_to='products/',
            ),
        ),
        migrations.RunPython(backfill_product_images_and_prices, migrations.RunPython.noop),
    ]
