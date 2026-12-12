from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings


class SyncCloudinaryMediaCommandTests(SimpleTestCase):
    def test_uploads_only_seed_product_images_with_original_paths(self):
        with TemporaryDirectory() as temp_dir:
            media_root = Path(temp_dir)
            image_paths = (
                'products/canvas-tote.jpg',
                'products/seed/sample.jpg',
                'products/preview/preview.jpg',
                'profiles/private.jpg',
            )
            for relative_path in image_paths:
                path = media_root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'image')

            with override_settings(
                MEDIA_ROOT=media_root,
                CLOUDINARY_URL='cloudinary://key:secret@example',
            ):
                with patch('cloudinary.uploader.upload') as upload:
                    call_command('sync_cloudinary_media')

            self.assertEqual(upload.call_count, 2)
            self.assertEqual(
                {call.kwargs['public_id'] for call in upload.call_args_list},
                {'products/canvas-tote', 'products/seed/sample'},
            )
