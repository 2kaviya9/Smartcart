from pathlib import Path

import cloudinary.uploader
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Upload local media files to Cloudinary while preserving their paths.'

    def handle(self, *args, **options):
        if not settings.CLOUDINARY_URL:
            raise CommandError('Set CLOUDINARY_URL before syncing media.')

        media_root = Path(settings.MEDIA_ROOT)
        products_root = media_root / 'products'
        starter_images = [
            products_root / name
            for name in (
                'canvas-tote.jpg',
                'classic-notebook.jpg',
                'smartcart-placeholder.jpg',
                'travel-mug.jpg',
                'wireless-headphones.jpg',
            )
        ]
        files = sorted(
            [path for path in starter_images if path.is_file()]
            + list((products_root / 'seed').glob('*.jpg'))
        )

        for path in files:
            public_id = path.relative_to(media_root).with_suffix('').as_posix()
            cloudinary.uploader.upload(
                str(path),
                public_id=public_id,
                overwrite=True,
                resource_type='image',
            )

        self.stdout.write(self.style.SUCCESS(f'Uploaded {len(files)} media files to Cloudinary.'))
