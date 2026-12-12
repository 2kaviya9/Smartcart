import json
from pathlib import Path

from django.db import migrations, models


STARTER_PHOTO_CREDITS = {
    'SC-ACC-001': {
        'image_credit': 'Unsplash',
        'image_credit_url': 'https://images.unsplash.com/photo-1544816155-12df9643f363',
    },
    'SC-ELE-001': {
        'image_credit': 'Unsplash',
        'image_credit_url': 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e',
    },
    'SC-HOM-001': {
        'image_credit': 'Unsplash',
        'image_credit_url': 'https://images.unsplash.com/photo-1514228742587-6b1558fcca3d',
    },
    'SC-STA-001': {
        'image_credit': 'Unsplash',
        'image_credit_url': 'https://images.unsplash.com/photo-1517842645767-c639042777db',
    },
}


def load_sample_products():
    data_path = Path(__file__).resolve().parent.parent / 'sample_catalog.json'
    with data_path.open(encoding='utf-8') as data_file:
        return json.load(data_file)


def seed_sample_products(apps, schema_editor):
    Category = apps.get_model('product', 'Category')
    Product = apps.get_model('product', 'Product')
    database = schema_editor.connection.alias

    for product_id, credits in STARTER_PHOTO_CREDITS.items():
        Product.objects.using(database).filter(product_id=product_id).update(
            **credits,
            image_license='Unsplash License',
            image_license_url='https://unsplash.com/license',
        )

    for item in load_sample_products():
        category, _ = Category.objects.using(database).get_or_create(
            name=item['category'],
        )
        Product.objects.using(database).get_or_create(
            product_id=item['product_id'],
            defaults={
                'name': item['name'],
                'price': item['price'],
                'quantity': item['quantity'],
                'category': category,
                'description': item['description'],
                'image': item['image'],
                'image_credit': item['image_credit'],
                'image_credit_url': item['image_credit_url'],
                'image_license': item['image_license'],
                'image_license_url': item['image_license_url'],
            },
        )


def remove_sample_products(apps, schema_editor):
    Product = apps.get_model('product', 'Product')
    database = schema_editor.connection.alias
    product_ids = [item['product_id'] for item in load_sample_products()]
    Product.objects.using(database).filter(product_id__in=product_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('product', '0008_starter_product_photos'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='image_credit',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='product',
            name='image_credit_url',
            field=models.URLField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name='product',
            name='image_license',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='product',
            name='image_license_url',
            field=models.URLField(blank=True, max_length=500),
        ),
        migrations.RunPython(seed_sample_products, remove_sample_products),
    ]
