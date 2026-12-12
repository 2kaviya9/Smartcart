from django.db import migrations, models


STARTER_PRODUCT_IMAGES = {
    'SC-ACC-001': 'products/canvas-tote.jpg',
    'SC-ELE-001': 'products/wireless-headphones.jpg',
    'SC-HOM-001': 'products/travel-mug.jpg',
    'SC-STA-001': 'products/classic-notebook.jpg',
}


def update_product_images(apps, schema_editor):
    Product = apps.get_model('product', 'Product')
    database = schema_editor.connection.alias

    Product.objects.using(database).filter(
        image__in=('', 'products/smartcart-placeholder.svg'),
    ).update(image='products/smartcart-placeholder.jpg')

    for product_id, image in STARTER_PRODUCT_IMAGES.items():
        Product.objects.using(database).filter(
            product_id=product_id,
        ).update(image=image)


class Migration(migrations.Migration):

    dependencies = [
        ('product', '0007_order_from_cart_order_payment_status_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='product',
            name='image',
            field=models.ImageField(
                default='products/smartcart-placeholder.jpg',
                upload_to='products/',
            ),
        ),
        migrations.RunPython(update_product_images, migrations.RunPython.noop),
    ]
