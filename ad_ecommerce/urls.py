"""
URL configuration for ad_ecommerce project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from product.views import cart_page, orders_page, shop_page, wishlist_page
from users.page_views import login_page, signup_page

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', login_page, name='login-page'),
    path('signup/', signup_page, name='signup-page'),
    path('shop/', shop_page, name='shop'),
    path('cart/', cart_page, name='cart-page'),
    path('wishlist/', wishlist_page, name='wishlist-page'),
    path('orders/', orders_page, name='orders-page'),
    path('api/users/', include('users.urls')),
    path('api/products/', include('product.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
