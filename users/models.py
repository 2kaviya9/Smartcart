from django.contrib.auth.models import AbstractUser
from django.db import models


class UserProfile(AbstractUser):
    class Role(models.TextChoices):
        BUYER = 'buyer', 'Buyer'
        SELLER = 'seller', 'Seller'

    REQUIRED_FIELDS = ['email', 'name']

    name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.BUYER,
    )
    phone_number = models.CharField(max_length=20, blank=True)
    profile_image = models.ImageField(
        upload_to='profiles/',
        blank=True,
    )

    def __str__(self):
        return self.name or self.username
