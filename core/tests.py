from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class HomePageTests(TestCase):
    def test_demo_video_is_ours_and_exists(self):
        response = self.client.get(reverse('core:home'))
        self.assertContains(response, 'src="/static/videos/tapeflicker_demo.mp4"')
        self.assertNotContains(response, 'gtv-videos-bucket')
        self.assertIsNotNone(finders.find('videos/tapeflicker_demo.mp4'))
