from decimal import Decimal

import razorpay
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from razorpay import errors as razorpay_errors

from users.models import UserProfile

from .models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    Product,
    Wishlist,
    WishlistItem,
)
from .serializers import (
    CartAddSerializer,
    CartSerializer,
    ItemQuantitySerializer,
    OrderAddressSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    PaymentVerificationSerializer,
    WishlistAddSerializer,
    WishlistSerializer,
)


class PaymentConfigurationError(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'Razorpay payment keys are not configured on the server.'


class PaymentGatewayError(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = 'Razorpay could not process the payment request.'


class BuyerOnly(permissions.BasePermission):
    message = 'Only buyer accounts can use shopping actions.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == UserProfile.Role.BUYER
        )


def get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return Cart.objects.prefetch_related('items__product__category').get(pk=cart.pk)


def get_wishlist(user):
    wishlist, _ = Wishlist.objects.get_or_create(user=user)
    return Wishlist.objects.prefetch_related(
        'items__product__category',
    ).get(pk=wishlist.pk)


def get_razorpay_client():
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise PaymentConfigurationError()
    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
    )


def create_razorpay_order(order, client):
    try:
        gateway_order = client.order.create(data={
            'amount': int(order.total_amount * 100),
            'currency': 'INR',
            'receipt': f'smartcart-{order.pk}',
            'notes': {'smartcart_order_id': str(order.pk)},
        })
    except (
        razorpay_errors.BadRequestError,
        razorpay_errors.GatewayError,
        razorpay_errors.ServerError,
    ) as error:
        Order.objects.filter(pk=order.pk).update(
            payment_status=Order.PaymentStatus.FAILED,
        )
        raise PaymentGatewayError() from error

    order.razorpay_order_id = gateway_order['id']
    order.payment_status = Order.PaymentStatus.PENDING
    order.save(update_fields=('razorpay_order_id', 'payment_status'))
    return {
        'key_id': settings.RAZORPAY_KEY_ID,
        'amount': gateway_order['amount'],
        'currency': gateway_order['currency'],
        'razorpay_order_id': gateway_order['id'],
    }


def complete_paid_order(order, payment_id):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.payment_status == Order.PaymentStatus.PAID:
            if order.razorpay_payment_id != payment_id:
                raise ValidationError({
                    'payment': 'This order is already paid with another payment.',
                })
            return order

        order.razorpay_payment_id = payment_id
        order.payment_status = Order.PaymentStatus.PAID
        order.status = Order.Status.CONFIRMED
        order.payment_verified_at = timezone.now()
        order.save(update_fields=(
            'razorpay_payment_id',
            'payment_status',
            'status',
            'payment_verified_at',
        ))

        if order.from_cart:
            cart = Cart.objects.filter(user=order.user).first()
            if cart:
                for order_item in order.items.all():
                    if order_item.product_id is None:
                        continue
                    cart_item = CartItem.objects.select_for_update().filter(
                        cart=cart,
                        product_id=order_item.product_id,
                    ).first()
                    if cart_item is None:
                        continue
                    remaining_quantity = cart_item.quantity - order_item.quantity
                    if remaining_quantity > 0:
                        cart_item.quantity = remaining_quantity
                        cart_item.save(update_fields=('quantity',))
                    else:
                        cart_item.delete()
                cart.save(update_fields=('updated_at',))

    return order


class CartAPIView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def get(self, request):
        cart = get_cart(request.user)
        return Response(CartSerializer(cart, context={'request': request}).data)

    def post(self, request):
        input_serializer = CartAddSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        product = input_serializer.validated_data['product']
        quantity = input_serializer.validated_data['quantity']

        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=product.pk)
            if product.price <= 0:
                raise ValidationError({
                    'product': 'This product needs a price before it can be added to a cart.',
                })
            cart, _ = Cart.objects.get_or_create(user=request.user)
            item = CartItem.objects.filter(cart=cart, product=product).first()
            new_quantity = quantity + (item.quantity if item else 0)
            if new_quantity > product.quantity:
                raise ValidationError({
                    'quantity': 'Requested quantity exceeds available stock.',
                })

            if item:
                item.quantity = new_quantity
                item.save(update_fields=('quantity',))
            else:
                CartItem.objects.create(
                    cart=cart,
                    product=product,
                    quantity=quantity,
                )
            cart.save(update_fields=('updated_at',))

        cart = get_cart(request.user)
        return Response(
            CartSerializer(cart, context={'request': request}).data,
            status=status.HTTP_200_OK,
        )


class CartItemDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def patch(self, request, item_id):
        input_serializer = ItemQuantitySerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        quantity = input_serializer.validated_data['quantity']

        with transaction.atomic():
            item = get_object_or_404(
                CartItem.objects.only('product_id'),
                pk=item_id,
                cart__user=request.user,
            )
            product = Product.objects.select_for_update().get(pk=item.product_id)
            item = get_object_or_404(
                CartItem.objects.select_for_update(),
                pk=item_id,
                cart__user=request.user,
            )
            if quantity > product.quantity:
                raise ValidationError({
                    'quantity': 'Requested quantity exceeds available stock.',
                })

            item.quantity = quantity
            item.save(update_fields=('quantity',))
            item.cart.save(update_fields=('updated_at',))

        cart = get_cart(request.user)
        return Response(CartSerializer(
            cart,
            context={'request': request},
        ).data)

    def delete(self, request, item_id):
        item = get_object_or_404(
            CartItem,
            pk=item_id,
            cart__user=request.user,
        )
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartCheckoutView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def post(self, request):
        address_serializer = OrderAddressSerializer(data=request.data)
        address_serializer.is_valid(raise_exception=True)
        shipping_address = address_serializer.validated_data['shipping_address']

        with transaction.atomic():
            cart, _ = Cart.objects.get_or_create(user=request.user)
            cart_items = list(
                CartItem.objects.select_for_update()
                .filter(cart=cart)
                .select_related('product')
                .order_by('pk')
            )
            if not cart_items:
                raise ValidationError({'cart': 'Your cart is empty.'})

            order_lines = []
            total_amount = Decimal('0.00')
            for cart_item in cart_items:
                product = Product.objects.select_for_update().get(
                    pk=cart_item.product_id,
                )
                if product.price <= 0:
                    raise ValidationError({
                        'product': f'{product.name} needs a price before checkout.',
                    })
                if cart_item.quantity > product.quantity:
                    raise ValidationError({
                        'cart': f'{product.name} no longer has enough stock.',
                    })
                total_amount += product.price * cart_item.quantity
                order_lines.append((cart_item, product))

            client = get_razorpay_client()
            order = Order.objects.create(
                user=request.user,
                total_amount=total_amount,
                shipping_address=shipping_address,
                from_cart=True,
            )
            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    product=product,
                    product_name=product.name,
                    product_code=product.product_id,
                    unit_price=product.price,
                    quantity=cart_item.quantity,
                )
                for cart_item, product in order_lines
            ])

        payment = create_razorpay_order(order, client)
        order = Order.objects.prefetch_related('items').get(pk=order.pk)
        return Response(
            {
                'order': OrderSerializer(order, context={'request': request}).data,
                'payment': payment,
            },
            status=status.HTTP_201_CREATED,
        )


class WishlistAPIView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def get(self, request):
        wishlist = get_wishlist(request.user)
        return Response(WishlistSerializer(
            wishlist,
            context={'request': request},
        ).data)

    def post(self, request):
        input_serializer = WishlistAddSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
        _, created = WishlistItem.objects.get_or_create(
            wishlist=wishlist,
            product=input_serializer.validated_data['product'],
        )
        wishlist = get_wishlist(request.user)
        return Response(
            WishlistSerializer(wishlist, context={'request': request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WishlistItemDetailView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def patch(self, request, product_id):
        input_serializer = ItemQuantitySerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        quantity = input_serializer.validated_data['quantity']

        with transaction.atomic():
            item = get_object_or_404(
                WishlistItem.objects.only('product_id'),
                wishlist__user=request.user,
                product__pk=product_id,
            )
            product = Product.objects.select_for_update().get(pk=item.product_id)
            item = get_object_or_404(
                WishlistItem.objects.select_for_update(),
                wishlist__user=request.user,
                product__pk=product_id,
            )
            if quantity > product.quantity:
                raise ValidationError({
                    'quantity': 'Requested quantity exceeds available stock.',
                })

            item.quantity = quantity
            item.save(update_fields=('quantity',))

        wishlist = get_wishlist(request.user)
        return Response(WishlistSerializer(
            wishlist,
            context={'request': request},
        ).data)

    def delete(self, request, product_id):
        item = get_object_or_404(
            WishlistItem,
            wishlist__user=request.user,
            product__pk=product_id,
        )
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrderListCreateView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def get(self, request):
        orders = Order.objects.filter(user=request.user).prefetch_related(
            'items',
        ).order_by('-created_at')
        return Response(OrderSerializer(
            orders,
            many=True,
            context={'request': request},
        ).data)

    def post(self, request):
        input_serializer = OrderCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        client = get_razorpay_client()
        product = input_serializer.validated_data['product']
        quantity = input_serializer.validated_data['quantity']
        shipping_address = input_serializer.validated_data['shipping_address']

        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=product.pk)
            if product.price <= 0:
                raise ValidationError({
                    'product': 'This product needs a price before it can be ordered.',
                })
            if quantity > product.quantity:
                raise ValidationError({
                    'quantity': 'Requested quantity exceeds available stock.',
                })

            order = Order.objects.create(
                user=request.user,
                total_amount=product.price * quantity,
                shipping_address=shipping_address,
            )
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                product_code=product.product_id,
                unit_price=product.price,
                quantity=quantity,
            )

        payment = create_razorpay_order(order, client)
        order = Order.objects.prefetch_related('items').get(pk=order.pk)
        return Response(
            {
                'order': OrderSerializer(order, context={'request': request}).data,
                'payment': payment,
            },
            status=status.HTTP_201_CREATED,
        )


class PaymentVerificationView(APIView):
    permission_classes = (permissions.IsAuthenticated, BuyerOnly)

    def post(self, request):
        serializer = PaymentVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = get_object_or_404(
            Order,
            pk=data['order_id'],
            user=request.user,
        )
        if order.razorpay_order_id != data['razorpay_order_id']:
            raise ValidationError({'razorpay_order_id': 'The payment order does not match.'})

        if order.payment_status == Order.PaymentStatus.PAID:
            if order.razorpay_payment_id != data['razorpay_payment_id']:
                raise ValidationError({'payment': 'This order is already paid.'})
            return Response({
                'order': OrderSerializer(order).data,
                'payment_status': order.payment_status,
            })

        client = get_razorpay_client()
        try:
            client.utility.verify_payment_signature({
                'razorpay_order_id': data['razorpay_order_id'],
                'razorpay_payment_id': data['razorpay_payment_id'],
                'razorpay_signature': data['razorpay_signature'],
            })
            payment = client.payment.fetch(data['razorpay_payment_id'])
        except razorpay_errors.SignatureVerificationError as error:
            raise ValidationError({
                'razorpay_signature': 'Razorpay payment signature verification failed.',
            }) from error
        except (
            razorpay_errors.BadRequestError,
            razorpay_errors.GatewayError,
            razorpay_errors.ServerError,
        ) as error:
            raise PaymentGatewayError() from error

        expected_amount = int(order.total_amount * 100)
        if (
            payment.get('order_id') != order.razorpay_order_id
            or payment.get('amount') != expected_amount
            or payment.get('currency') != 'INR'
        ):
            raise ValidationError({'payment': 'Payment details do not match this order.'})

        if payment.get('status') == 'captured':
            order = complete_paid_order(order, data['razorpay_payment_id'])
        elif payment.get('status') == 'authorized':
            order.razorpay_payment_id = data['razorpay_payment_id']
            order.payment_status = Order.PaymentStatus.AUTHORIZED
            order.save(update_fields=('razorpay_payment_id', 'payment_status'))
        else:
            raise ValidationError({
                'payment': f"Payment is not captured (status: {payment.get('status', 'unknown')}).",
            })

        return Response({
            'order': OrderSerializer(order).data,
            'payment_status': order.payment_status,
        })
