import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from . import limits
from .models import UserProfile


class FirebaseLoginTests(TestCase):
    def setUp(self):
        cache.clear()  # The login rate limit is stored in the cache

    def sign_in(self, **token):
        with patch('accounts.views.auth.verify_id_token', return_value=token):
            return self.client.post(
                reverse('accounts:verify_firebase_token'),
                json.dumps({'idToken': 'token'}),
                content_type='application/json',
            )

    def logged_in_id(self):
        return self.client.session.get('_auth_user_id')

    def test_unverified_email_cannot_take_over_existing_account(self):
        User.objects.create_superuser('admin', 'admin@example.com', 'password')
        for token in ({}, {'email_verified': False}):
            for email in ('admin@example.com', 'ADMIN@example.com'):
                response = self.sign_in(uid='attacker', email=email, **token)
                self.assertEqual(response.status_code, 403)
                self.assertIsNone(self.logged_in_id())
        self.assertFalse(UserProfile.objects.exists())
        self.assertEqual(User.objects.count(), 1)

    def test_verified_email_links_existing_account(self):
        user = User.objects.create_user('sam', 'sam@example.com', 'password')
        response = self.sign_in(uid='sam-uid', email='sam@example.com', email_verified=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.logged_in_id(), str(user.pk))

    def test_account_linked_to_another_uid_is_not_reused(self):
        user = User.objects.create_user('sam', 'sam@example.com', 'password')
        UserProfile.objects.create(user=user, firebase_uid='first')
        response = self.sign_in(uid='second', email='sam@example.com', email_verified=True)
        self.assertEqual(response.status_code, 409)
        self.assertIsNone(self.logged_in_id())

    def test_new_unverified_user_can_sign_up_and_return(self):
        for _ in range(2):
            response = self.sign_in(uid='new', email='new@example.com', email_verified=False)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(email='new@example.com').count(), 1)

    def test_a_verified_email_never_opens_a_staff_account(self):
        User.objects.create_superuser('admin', 'admin@example.com', 'password')
        User.objects.create_user('helper', 'helper@example.com', 'password', is_staff=True)
        for email in ('admin@example.com', 'Helper@example.com'):
            response = self.sign_in(uid='attacker', email=email, email_verified=True)
            self.assertEqual(response.status_code, 403)
            self.assertIsNone(self.logged_in_id())
        self.assertFalse(UserProfile.objects.exists())

    def test_staff_who_already_use_google_still_can(self):
        user = User.objects.create_user('helper', 'helper@example.com', is_staff=True)
        UserProfile.objects.create(user=user, firebase_uid='helper-uid')
        self.sign_in(uid='helper-uid', email='helper@example.com', email_verified=True)
        self.assertEqual(self.logged_in_id(), str(user.pk))

    def test_visitors_do_not_see_error_details(self):
        with patch('accounts.views.auth.verify_id_token', side_effect=RuntimeError('secret detail')):
            with self.assertLogs('accounts.views', 'ERROR'):
                response = self.client.post(reverse('accounts:verify_firebase_token'), '{"idToken": "t"}', content_type='application/json')
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, 'secret detail', status_code=503)
        for body in ('nope', '[]', '{"idToken": 5}'):
            response = self.client.post(reverse('accounts:verify_firebase_token'), body, content_type='application/json')
            self.assertEqual(response.status_code, 400)


# The real password check is slow on purpose, which only makes these tests longer
@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class PasswordGuessingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser('admin', 'admin@example.com', 'right-password')

    def try_password(self, password='wrong', username='admin', client=None, **headers):
        return (client or self.client).post(
            reverse('accounts:login'), json.dumps({'username': username, 'password': password}),
            content_type='application/json', **headers).status_code

    def try_admin_page(self, password='wrong', **headers):
        return self.client.post('/admin/login/', {'username': 'admin', 'password': password}, **headers)

    def test_guessing_one_account_is_stopped_from_any_address(self):
        codes = [self.try_password(HTTP_X_FORWARDED_FOR=f'9.9.9.{n}', HTTP_CF_CONNECTING_IP=f'8.8.8.{n}')
                 for n in range(limits.PER_USERNAME + 2)]
        self.assertEqual(codes, [400] * limits.PER_USERNAME + [429] * 2)
        self.assertEqual(self.try_password('right-password'), 429)

    def test_the_admin_page_shares_the_limit(self):
        for n in range(limits.PER_USERNAME):
            self.assertNotContains(self.try_admin_page(), limits.MESSAGE)
        self.assertContains(self.try_admin_page('right-password'), limits.MESSAGE)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.try_password('right-password'), 429)

    def test_a_made_up_address_does_not_help(self):
        codes = [self.try_password(username=f'user{n}', HTTP_X_FORWARDED_FOR=f'9.9.9.{n}')
                 for n in range(limits.PER_ADDRESS + 1)]
        self.assertEqual(codes[-2:], [400, 429])

    def test_a_right_password_clears_the_count(self):
        for _ in range(limits.PER_USERNAME - 1):
            self.try_password()
        self.assertEqual(self.try_password('right-password', client=Client()), 200)
        self.assertEqual(self.try_password(), 400)
        self.assertEqual(self.try_admin_page('right-password').status_code, 302)

    def test_a_class_on_one_wifi_can_open_and_sign_in(self):
        for n in range(60):
            self.assertEqual(self.client.get(reverse('accounts:login')).status_code, 200)
        self.assertEqual(self.try_password('right-password'), 200)

    def test_odd_requests_do_not_crash(self):
        for body in ('nope', '[]', '{"username": ["a"], "password": {}}', ''):
            response = self.client.post(reverse('accounts:login'), body, content_type='application/json')
            self.assertEqual(response.status_code, 400)


class SignOutTests(TestCase):
    def test_a_plain_link_asks_first(self):
        self.client.force_login(User.objects.create_user('sam'))
        self.assertContains(self.client.get(reverse('accounts:logout')), 'Stay signed in')
        self.assertIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.post(reverse('accounts:logout')), reverse('core:home'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.get(reverse('accounts:logout')), reverse('core:home'))

    def test_another_site_cannot_send_the_form(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(User.objects.create_user('sam'))
        self.assertEqual(client.post(reverse('accounts:logout')).status_code, 403)
