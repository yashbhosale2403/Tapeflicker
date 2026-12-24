from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile


class AvatarSettingsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('sam', password='password')
        self.google_url = 'https://lh3.googleusercontent.com/a/photo'
        UserProfile.objects.create(user=self.user, firebase_uid='sam', avatar_url=self.google_url)
        self.client.force_login(self.user)

    def save_avatar(self, url):
        self.client.post(reverse('dashboard:settings'), {'avatar_url': url})
        return UserProfile.objects.get(user=self.user).avatar_url

    def test_gallery_avatar_is_saved(self):
        url = '/static/images/avatars/avatar_15.png'
        self.assertEqual(self.save_avatar(url), url)

    def test_other_values_keep_current_avatar(self):
        for url in ('x" onerror="alert(1)', 'https://example.com/track.png', self.google_url):
            self.assertEqual(self.save_avatar(url), self.google_url)
