from django.shortcuts import render
from rest_framework import generics, permissions
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from .models import Category, Product
from .serializers import CategorySerializer, ProductSerializer


def shop_page(request):
    return render(request, 'product/shop.html')


def cart_page(request):
    return render(request, 'product/cart.html')


def wishlist_page(request):
    return render(request, 'product/wishlist.html')


def orders_page(request):
    return render(request, 'product/orders.html')


class IsSeller(permissions.BasePermission):
    message = 'Only seller accounts can add products.'

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == request.user.Role.SELLER


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer
    permission_classes = (permissions.IsAuthenticated,)


class ProductListCreateView(generics.ListCreateAPIView):
    serializer_class = ProductSerializer
    permission_classes = (permissions.IsAuthenticated,)
    parser_classes = (JSONParser, FormParser, MultiPartParser)

    def get_queryset(self):
        products = Product.objects.select_related('category', 'seller').order_by('name')
        if self.request.user.role == self.request.user.Role.SELLER:
            return products.filter(seller=self.request.user)
        return products

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.IsAuthenticated(), IsSeller()]
        return super().get_permissions()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)
