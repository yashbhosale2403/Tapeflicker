import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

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
