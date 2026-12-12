from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken

from .models import UserProfile

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ('username', 'email', 'name', 'phone_number', 'profile_image', 'role')
        read_only_fields = ('role',)


class SignupSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=UserProfile.Role.choices,
        required=False,
        default=UserProfile.Role.BUYER,
    )
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    name = serializers.CharField(max_length=150)
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True)
    profile_image = serializers.ImageField(required=False, allow_empty_file=False)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('A user with this username already exists.')
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                'password_confirm': 'Passwords do not match.',
            })

        candidate = User(username=attrs['username'], email=attrs['email'])
        validate_password(attrs['password'], user=candidate)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        profile_data = {
            'name': validated_data.pop('name'),
            'phone_number': validated_data.pop('phone_number', ''),
            'role': validated_data.pop('role', UserProfile.Role.BUYER),
        }
        profile_image = validated_data.pop('profile_image', None)

        return UserProfile.objects.create_user(
            password=password,
            profile_image=profile_image,
            **profile_data,
            **validated_data,
        )


class EmailLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user_by_email = User.objects.filter(email__iexact=attrs['email']).first()
        user = None
        if user_by_email is not None:
            user = authenticate(
                request=self.context.get('request'),
                username=user_by_email.get_username(),
                password=attrs['password'],
            )

        if user is None or not user.is_active:
            raise AuthenticationFailed('Invalid email or password.')

        refresh = RefreshToken.for_user(user)
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': user,
        }
