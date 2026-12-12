from django.urls import path

from .commerce_views import (
    CartAPIView,
    CartCheckoutView,
    CartItemDetailView,
    OrderListCreateView,
    PaymentVerificationView,
    WishlistAPIView,
    WishlistItemDetailView,
)
from .views import CategoryListView, ProductListCreateView

urlpatterns = [
    path('', ProductListCreateView.as_view(), name='product-list'),
    path('categories/', CategoryListView.as_view(), name='category-list'),
    path('cart/', CartAPIView.as_view(), name='cart'),
    path('cart/checkout/', CartCheckoutView.as_view(), name='cart-checkout'),
    path('cart/items/<int:item_id>/', CartItemDetailView.as_view(), name='cart-item'),
    path('wishlist/', WishlistAPIView.as_view(), name='wishlist'),
    path(
        'wishlist/items/<int:product_id>/',
        WishlistItemDetailView.as_view(),
        name='wishlist-item',
    ),
    path('orders/', OrderListCreateView.as_view(), name='order-list'),
    path('payments/verify/', PaymentVerificationView.as_view(), name='payment-verify'),
]
