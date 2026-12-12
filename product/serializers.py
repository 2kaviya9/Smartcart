from decimal import Decimal

from rest_framework import serializers

from .models import (
    Cart,
    CartItem,
    Category,
    Order,
    OrderItem,
    Product,
    Wishlist,
    WishlistItem,
)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'name')


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    image = serializers.ImageField(required=True)

    class Meta:
        model = Product
        fields = (
            'id',
            'name',
            'product_id',
            'image',
            'image_credit',
            'image_credit_url',
            'image_license',
            'image_license_url',
            'price',
            'quantity',
            'category',
            'category_name',
            'description',
        )
        read_only_fields = (
            'image_credit',
            'image_credit_url',
            'image_license',
            'image_license_url',
        )


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ('id', 'product', 'quantity', 'line_total')

    def get_line_total(self, item):
        return item.product.price * item.quantity


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_quantity = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ('id', 'items', 'total_quantity', 'total_amount')

    def get_total_quantity(self, cart):
        return sum(item.quantity for item in cart.items.all())

    def get_total_amount(self, cart):
        return sum(
            (item.product.price * item.quantity for item in cart.items.all()),
            start=Decimal('0.00'),
        )


class WishlistItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = WishlistItem
        fields = ('id', 'product', 'quantity', 'created_at')


class WishlistSerializer(serializers.ModelSerializer):
    items = WishlistItemSerializer(many=True, read_only=True)

    class Meta:
        model = Wishlist
        fields = ('id', 'items')


class CartAddSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.IntegerField(min_value=1, default=1)


class ItemQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class WishlistAddSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ('id', 'product_name', 'product_code', 'unit_price', 'quantity')


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            'id',
            'status',
            'payment_status',
            'shipping_address',
            'total_amount',
            'created_at',
            'items',
        )


class OrderAddressSerializer(serializers.Serializer):
    shipping_address = serializers.CharField(max_length=1000)


class OrderCreateSerializer(OrderAddressSerializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.IntegerField(min_value=1, default=1)

    def validate(self, attrs):
        product = attrs['product']
        quantity = attrs['quantity']
        if product.price <= 0:
            raise serializers.ValidationError({
                'product': 'This product needs a price before it can be ordered.',
            })
        if quantity > product.quantity:
            raise serializers.ValidationError({
                'quantity': 'Requested quantity exceeds available stock.',
            })
        return attrs


class PaymentVerificationSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(min_value=1)
    razorpay_order_id = serializers.CharField(max_length=100)
    razorpay_payment_id = serializers.CharField(max_length=100)
    razorpay_signature = serializers.CharField(max_length=256)
