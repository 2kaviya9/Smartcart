from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import UserProfile


class UserAuthenticationTests(APITestCase):
    signup_url = '/api/users/signup/'
    login_url = '/api/users/login/'

    def signup_data(self, **overrides):
        data = {
            'username': 'shopper',
            'email': 'shopper@example.com',
            'password': 'Strong-pass-9284!',
            'password_confirm': 'Strong-pass-9284!',
            'name': 'Shopper Name',
            'phone_number': '5551234567',
        }
        data.update(overrides)
        return data

    def test_signup_creates_user_profile_and_returns_jwt(self):
        response = self.client.post(self.signup_url, self.signup_data(), format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['access'])
        self.assertTrue(response.data['refresh'])
        access_token = AccessToken(response.data['access'])
        self.assertEqual(access_token['exp'] - access_token['iat'], 600)
        profile = UserProfile.objects.get(username='shopper')
        self.assertEqual(profile.name, 'Shopper Name')
        self.assertEqual(profile.phone_number, '5551234567')
        self.assertEqual(profile.email, 'shopper@example.com')
        self.assertEqual(profile.role, UserProfile.Role.BUYER)

    def test_signup_can_create_a_seller_account(self):
        response = self.client.post(
            self.signup_url,
            self.signup_data(role=UserProfile.Role.SELLER),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['user']['role'], UserProfile.Role.SELLER)

    def test_profile_update_cannot_change_account_role(self):
        self.client.force_authenticate(user=UserProfile.objects.create_user(
            username='buyer',
            email='buyer@example.com',
            password='Strong-pass-9284!',
            name='Buyer',
        ))

        response = self.client.patch('/api/users/me/', {'role': 'seller'}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['role'], UserProfile.Role.BUYER)

    def test_email_login_and_authenticated_profile(self):
        self.client.post(self.signup_url, self.signup_data(), format='json')

        response = self.client.post(
            self.login_url,
            {'email': 'SHOPPER@example.com', 'password': 'Strong-pass-9284!'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        profile_response = self.client.get('/api/users/me/')
        self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_response.data['username'], 'shopper')

    def test_refresh_endpoint_returns_a_ten_minute_access_token(self):
        signup_response = self.client.post(
            self.signup_url,
            self.signup_data(),
            format='json',
        )

        response = self.client.post(
            '/api/users/token/refresh/',
            {'refresh': signup_response.data['refresh']},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        access_token = AccessToken(response.data['access'])
        self.assertEqual(access_token['exp'] - access_token['iat'], 600)

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post(
            self.signup_url,
            self.signup_data(password_confirm='different-password'),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(UserProfile.objects.exists())

    def test_login_and_signup_pages_render(self):
        login_response = self.client.get('/login/')
        signup_response = self.client.get('/signup/')

        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertEqual(signup_response.status_code, status.HTTP_200_OK)
        self.assertContains(login_response, 'SmartCart')
        self.assertContains(login_response, 'users/smartcart-mark.svg')
        self.assertContains(signup_response, 'SmartCart')
        self.assertContains(signup_response, 'users/smartcart-mark.svg')
