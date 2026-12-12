from io import BytesIO
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from PIL import Image
from razorpay.errors import SignatureVerificationError
from rest_framework import status
from rest_framework.test import APITestCase

from product.commerce_views import get_razorpay_client
from users.models import UserProfile
from .models import CartItem, Category, Order, Product, WishlistItem


def test_image_file():
    image = BytesIO()
    Image.new('RGB', (1, 1), color='purple').save(image, format='PNG')
    return SimpleUploadedFile(
        'test-product.png',
        image.getvalue(),
        content_type='image/png',
    )


class ProductModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Books')

    def test_product_stores_catalog_fields_and_category(self):
        product = Product.objects.create(
            name='Example book',
            product_id='BOOK-001',
            price=Decimal('12.50'),
            quantity=5,
            category=self.category,
            description='A sample product description.',
        )

        self.assertEqual(product.category, self.category)
        self.assertEqual(product.quantity, 5)
        self.assertEqual(product.product_id, 'BOOK-001')
        self.assertEqual(product.image.name, 'products/smartcart-placeholder.jpg')
        self.assertEqual(str(product), 'Example book')

    def test_product_id_must_be_unique(self):
        Product.objects.create(
            name='First book',
            product_id='BOOK-001',
            price=Decimal('12.50'),
            category=self.category,
            description='First product.',
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.create(
                    name='Second book',
                    product_id='BOOK-001',
                    price=Decimal('10.00'),
                    category=self.category,
                    description='Second product.',
                )


@override_settings(
    RAZORPAY_KEY_ID='rzp_test_smartcart',
    RAZORPAY_KEY_SECRET='test-only-secret',
)
class ProductCatalogAPITests(APITestCase):
    products_url = '/api/products/'
    shipping_address = '123 Sample Street, Chennai, Tamil Nadu, 600001'

    def setUp(self):
        self.razorpay_client = Mock()

        def create_gateway_order(data):
            return {
                'id': f'gateway-{data["receipt"]}',
                'amount': data['amount'],
                'currency': data['currency'],
            }

        self.razorpay_client.order.create.side_effect = create_gateway_order
        self.razorpay_client_patch = patch(
            'product.commerce_views.get_razorpay_client',
            return_value=self.razorpay_client,
        )
        self.razorpay_client_patch.start()
        self.addCleanup(self.razorpay_client_patch.stop)

        self.buyer = UserProfile.objects.create_user(
            username='buyer',
            email='buyer@example.com',
            password='Strong-pass-9284!',
            name='Buyer',
            role=UserProfile.Role.BUYER,
        )
        self.seller = UserProfile.objects.create_user(
            username='seller',
            email='seller@example.com',
            password='Strong-pass-9284!',
            name='Seller',
            role=UserProfile.Role.SELLER,
        )
        self.other_seller = UserProfile.objects.create_user(
            username='other-seller',
            email='other@example.com',
            password='Strong-pass-9284!',
            name='Other Seller',
            role=UserProfile.Role.SELLER,
        )
        self.category = Category.objects.create(name='Test products')
        self.seller_product = Product.objects.create(
            name='Seller item',
            product_id='SELLER-001',
            price=Decimal('499.00'),
            quantity=5,
            category=self.category,
            description='Owned by this seller.',
            seller=self.seller,
        )
        self.other_product = Product.objects.create(
            name='Other item',
            product_id='OTHER-001',
            price=Decimal('299.00'),
            quantity=2,
            category=self.category,
            description='Owned by another seller.',
            seller=self.other_seller,
        )

    def tearDown(self):
        uploaded_product = Product.objects.filter(product_id='SELLER-002').first()
        if uploaded_product and uploaded_product.image:
            uploaded_product.image.delete(save=False)

    def test_starter_products_have_images_and_prices(self):
        expected_images = {
            'SC-ACC-001': 'products/canvas-tote.jpg',
            'SC-ELE-001': 'products/wireless-headphones.jpg',
            'SC-HOM-001': 'products/travel-mug.jpg',
            'SC-STA-001': 'products/classic-notebook.jpg',
        }
        starter_products = Product.objects.filter(product_id__in=expected_images)

        self.assertEqual(starter_products.count(), 4)
        for product in starter_products:
            self.assertEqual(product.image.name, expected_images[product.product_id])
            self.assertTrue(Path(product.image.path).is_file())
            self.assertGreater(product.price, Decimal('0.00'))

    def test_seeded_catalog_adds_fifty_distinct_photos_per_category(self):
        expected_category_counts = {
            'Accessories': 51,
            'Electronics': 51,
            'Home & Kitchen': 51,
            'Stationery': 51,
        }
        actual_category_counts = {
            category.name: Product.objects.filter(
                category=category,
                product_id__startswith='SC-',
            ).count()
            for category in Category.objects.filter(name__in=expected_category_counts)
        }
        sample_products = Product.objects.filter(
            product_id__startswith='SC-',
        ).exclude(product_id__endswith='001')

        self.assertEqual(actual_category_counts, expected_category_counts)
        self.assertEqual(sample_products.count(), 200)
        self.assertEqual(
            sample_products.values_list('image', flat=True).distinct().count(),
            200,
        )
        for product in sample_products:
            self.assertTrue(Path(product.image.path).is_file())
            self.assertTrue(product.image_credit)
            self.assertTrue(product.image_credit_url)
            self.assertTrue(product.image_license_url)

    def test_shop_page_renders_smartcart_product_dashboard(self):
        response = self.client.get('/shop/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, 'SmartCart')
        self.assertContains(response, 'product/shop.js')
        self.assertContains(response, 'data-category-filters')
        self.assertContains(response, 'data-account-phone')
        self.assertContains(response, 'data-orders-link')
        self.assertContains(response, 'data-shipping-address-dialog')

    def test_cart_and_wishlist_pages_render(self):
        cart_response = self.client.get('/cart/')
        wishlist_response = self.client.get('/wishlist/')

        self.assertEqual(cart_response.status_code, status.HTTP_200_OK)
        self.assertContains(cart_response, 'Checkout and place order')
        self.assertContains(cart_response, 'product/cart.js')
        self.assertContains(cart_response, 'data-shipping-address-dialog')
        self.assertEqual(wishlist_response.status_code, status.HTTP_200_OK)
        self.assertContains(wishlist_response, 'Your wishlist')
        self.assertContains(wishlist_response, 'product/wishlist.js')

    def test_orders_page_renders_history_view(self):
        response = self.client.get('/orders/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, 'My Orders')
        self.assertContains(response, 'product/orders.js')

    def test_buyer_can_view_catalog(self):
        self.client.force_authenticate(user=self.buyer)

        response = self.client.get(self.products_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), Product.objects.count())
        product_ids = {item['product_id'] for item in response.data}
        self.assertIn(self.seller_product.product_id, product_ids)
        self.assertIn(self.other_product.product_id, product_ids)

    def test_seller_only_sees_their_own_products(self):
        self.client.force_authenticate(user=self.seller)

        response = self.client.get(self.products_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product_ids = {item['product_id'] for item in response.data}
        self.assertIn(self.seller_product.product_id, product_ids)
        self.assertNotIn(self.other_product.product_id, product_ids)

    def test_buyer_cannot_add_products(self):
        self.client.force_authenticate(user=self.buyer)

        response = self.client.post(self.products_url, {
            'name': 'Unauthorized item',
            'product_id': 'BUYER-001',
            'category': self.category.id,
            'description': 'Buyers cannot create products.',
        })

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_seller_can_add_a_product_to_their_own_list(self):
        self.client.force_authenticate(user=self.seller)

        response = self.client.post(self.products_url, {
            'name': 'New seller item',
            'product_id': 'SELLER-002',
            'price': '25.50',
            'category': self.category.id,
            'description': 'Added by the seller.',
            'image': test_image_file(),
        }, format='multipart')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        product = Product.objects.get(product_id='SELLER-002')
        self.assertEqual(product.seller, self.seller)
        self.assertEqual(product.price, Decimal('25.50'))

    def test_seller_must_upload_an_image(self):
        self.client.force_authenticate(user=self.seller)

        response = self.client.post(self.products_url, {
            'name': 'No image item',
            'product_id': 'SELLER-003',
            'price': '10.00',
            'category': self.category.id,
            'description': 'The product image is required.',
        }, format='multipart')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('image', response.data)

    def test_buyer_can_add_and_remove_cart_items(self):
        self.client.force_authenticate(user=self.buyer)

        first_response = self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 2,
        }, format='json')
        second_response = self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 2,
        }, format='json')

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.data['total_quantity'], 4)
        self.assertEqual(second_response.data['total_amount'], Decimal('1996.00'))

        item_id = second_response.data['items'][0]['id']
        delete_response = self.client.delete(
            f'/api/products/cart/items/{item_id}/',
        )
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)

    def test_cart_rejects_quantity_above_stock(self):
        self.client.force_authenticate(user=self.buyer)

        response = self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 6,
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_buyer_can_update_cart_quantity_within_stock(self):
        self.client.force_authenticate(user=self.buyer)
        cart_response = self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 1,
        }, format='json')
        item_id = cart_response.data['items'][0]['id']

        response = self.client.patch(
            f'/api/products/cart/items/{item_id}/',
            {'quantity': 4},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['items'][0]['quantity'], 4)
        self.assertEqual(response.data['items'][0]['line_total'], Decimal('1996.00'))
        self.assertEqual(response.data['total_quantity'], 4)

    def test_cart_quantity_update_rejects_quantity_above_stock(self):
        self.client.force_authenticate(user=self.buyer)
        cart_response = self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
        }, format='json')
        item_id = cart_response.data['items'][0]['id']

        response = self.client.patch(
            f'/api/products/cart/items/{item_id}/',
            {'quantity': 6},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            CartItem.objects.get(pk=item_id).quantity,
            1,
        )

    def test_buyer_wishlist_is_idempotent_and_removable(self):
        self.client.force_authenticate(user=self.buyer)
        payload = {'product': self.seller_product.id}

        first_response = self.client.post(
            '/api/products/wishlist/',
            payload,
            format='json',
        )
        second_response = self.client.post(
            '/api/products/wishlist/',
            payload,
            format='json',
        )

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(second_response.data['items']), 1)
        self.assertEqual(second_response.data['items'][0]['quantity'], 1)

        response = self.client.delete(
            f'/api/products/wishlist/items/{self.seller_product.id}/',
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_buyer_can_update_wishlist_quantity_within_stock(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post(
            '/api/products/wishlist/',
            {'product': self.seller_product.id},
            format='json',
        )

        response = self.client.patch(
            f'/api/products/wishlist/items/{self.seller_product.id}/',
            {'quantity': 4},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['items'][0]['quantity'], 4)

    def test_wishlist_quantity_update_rejects_quantity_above_stock(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post(
            '/api/products/wishlist/',
            {'product': self.seller_product.id},
            format='json',
        )

        response = self.client.patch(
            f'/api/products/wishlist/items/{self.seller_product.id}/',
            {'quantity': 6},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            WishlistItem.objects.get(
                wishlist__user=self.buyer,
                product=self.seller_product,
            ).quantity,
            1,
        )

    def test_order_now_creates_pending_order_with_price_snapshot(self):
        self.client.force_authenticate(user=self.buyer)

        response = self.client.post('/api/products/orders/', {
            'product': self.seller_product.id,
            'quantity': 2,
            'shipping_address': self.shipping_address,
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['order']['status'], 'pending')
        self.assertEqual(response.data['order']['payment_status'], 'pending')
        self.assertEqual(
            response.data['order']['shipping_address'],
            self.shipping_address,
        )
        self.assertEqual(response.data['order']['total_amount'], '998.00')
        self.assertEqual(response.data['order']['items'][0]['unit_price'], '499.00')
        self.assertEqual(response.data['order']['items'][0]['quantity'], 2)
        self.assertEqual(response.data['payment']['amount'], 99800)

        orders_response = self.client.get('/api/products/orders/')
        self.assertEqual(orders_response.status_code, status.HTTP_200_OK)
        self.assertEqual(orders_response.data[0]['payment_status'], 'pending')
        self.assertEqual(
            orders_response.data[0]['shipping_address'],
            self.shipping_address,
        )

    def test_order_creation_requires_a_delivery_address(self):
        self.client.force_authenticate(user=self.buyer)

        response = self.client.post('/api/products/orders/', {
            'product': self.seller_product.id,
            'quantity': 1,
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('shipping_address', response.data)
        self.assertFalse(Order.objects.exists())

    def test_cart_checkout_creates_payment_and_clears_cart_after_verification(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 2,
        }, format='json')
        self.client.post('/api/products/cart/', {
            'product': self.other_product.id,
            'quantity': 1,
        }, format='json')

        response = self.client.post(
            '/api/products/cart/checkout/',
            {'shipping_address': self.shipping_address},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['order']['status'], 'pending')
        self.assertEqual(response.data['order']['payment_status'], 'pending')
        self.assertEqual(
            response.data['order']['shipping_address'],
            self.shipping_address,
        )
        self.assertEqual(response.data['order']['total_amount'], '1297.00')
        self.assertEqual(len(response.data['order']['items']), 2)
        self.assertEqual(response.data['payment']['amount'], 129700)

        cart_before_payment = self.client.get('/api/products/cart/')
        self.assertEqual(cart_before_payment.data['total_quantity'], 3)

        self.razorpay_client.payment.fetch.return_value = {
            'order_id': response.data['payment']['razorpay_order_id'],
            'amount': 129700,
            'currency': 'INR',
            'status': 'captured',
        }
        verification_response = self.client.post('/api/products/payments/verify/', {
            'order_id': response.data['order']['id'],
            'razorpay_order_id': response.data['payment']['razorpay_order_id'],
            'razorpay_payment_id': 'pay_smartcart_test',
            'razorpay_signature': 'valid-test-signature',
        }, format='json')

        self.assertEqual(verification_response.status_code, status.HTTP_200_OK)
        self.assertEqual(verification_response.data['payment_status'], 'paid')
        self.assertEqual(verification_response.data['order']['status'], 'confirmed')
        cart_after_payment = self.client.get('/api/products/cart/')
        self.assertEqual(cart_after_payment.data['items'], [])
        self.assertEqual(cart_after_payment.data['total_quantity'], 0)

    def test_payment_verification_rejects_mismatched_amount(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 1,
        }, format='json')
        checkout_response = self.client.post(
            '/api/products/cart/checkout/',
            {'shipping_address': self.shipping_address},
            format='json',
        )
        self.razorpay_client.payment.fetch.return_value = {
            'order_id': checkout_response.data['payment']['razorpay_order_id'],
            'amount': 1,
            'currency': 'INR',
            'status': 'captured',
        }

        response = self.client.post('/api/products/payments/verify/', {
            'order_id': checkout_response.data['order']['id'],
            'razorpay_order_id': checkout_response.data['payment']['razorpay_order_id'],
            'razorpay_payment_id': 'pay_bad_amount',
            'razorpay_signature': 'valid-test-signature',
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        order = Order.objects.get(pk=checkout_response.data['order']['id'])
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)

    def test_invalid_payment_signature_does_not_clear_cart(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 1,
        }, format='json')
        checkout_response = self.client.post(
            '/api/products/cart/checkout/',
            {'shipping_address': self.shipping_address},
            format='json',
        )
        self.razorpay_client.utility.verify_payment_signature.side_effect = (
            SignatureVerificationError('Invalid signature')
        )

        response = self.client.post('/api/products/payments/verify/', {
            'order_id': checkout_response.data['order']['id'],
            'razorpay_order_id': checkout_response.data['payment']['razorpay_order_id'],
            'razorpay_payment_id': 'pay_invalid_signature',
            'razorpay_signature': 'invalid',
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        order = Order.objects.get(pk=checkout_response.data['order']['id'])
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        cart_response = self.client.get('/api/products/cart/')
        self.assertEqual(cart_response.data['total_quantity'], 1)

    def test_authorized_payment_keeps_order_pending_and_cart_items(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 1,
        }, format='json')
        checkout_response = self.client.post(
            '/api/products/cart/checkout/',
            {'shipping_address': self.shipping_address},
            format='json',
        )
        self.razorpay_client.payment.fetch.return_value = {
            'order_id': checkout_response.data['payment']['razorpay_order_id'],
            'amount': 49900,
            'currency': 'INR',
            'status': 'authorized',
        }

        response = self.client.post('/api/products/payments/verify/', {
            'order_id': checkout_response.data['order']['id'],
            'razorpay_order_id': checkout_response.data['payment']['razorpay_order_id'],
            'razorpay_payment_id': 'pay_authorized',
            'razorpay_signature': 'valid-test-signature',
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['payment_status'], 'authorized')
        self.assertEqual(response.data['order']['status'], 'pending')
        cart_response = self.client.get('/api/products/cart/')
        self.assertEqual(cart_response.data['total_quantity'], 1)

    def test_checkout_requires_server_payment_credentials(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
            'quantity': 1,
        }, format='json')

        with override_settings(RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET=''):
            with patch(
                'product.commerce_views.get_razorpay_client',
                wraps=get_razorpay_client,
            ):
                response = self.client.post(
                    '/api/products/cart/checkout/',
                    {'shipping_address': self.shipping_address},
                    format='json',
                )

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.assertFalse(Order.objects.exists())
        cart_response = self.client.get('/api/products/cart/')
        self.assertEqual(cart_response.data['total_quantity'], 1)

    def test_checkout_rejects_an_empty_cart(self):
        self.client.force_authenticate(user=self.buyer)

        response = self.client.post(
            '/api/products/cart/checkout/',
            {'shipping_address': self.shipping_address},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cart_checkout_requires_a_delivery_address(self):
        self.client.force_authenticate(user=self.buyer)
        self.client.post('/api/products/cart/', {
            'product': self.seller_product.id,
        }, format='json')

        response = self.client.post(
            '/api/products/cart/checkout/',
            {},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('shipping_address', response.data)
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.client.get('/api/products/cart/').data['total_quantity'], 1)

    def test_sellers_cannot_use_buyer_shopping_actions(self):
        self.client.force_authenticate(user=self.seller)

        response = self.client.get('/api/products/cart/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
