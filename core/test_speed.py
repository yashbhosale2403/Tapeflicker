"""Guards for what keeps the pages fast."""
import importlib.util
import tempfile

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from config.staticfiles import NamedByContentStorage


class TailwindFileTests(SimpleTestCase):
    def test_every_class_name_was_there_when_the_files_were_made(self):
        spec = importlib.util.spec_from_file_location('build_css', settings.BASE_DIR / 'tools/build_css.py')
        build_css = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build_css)
        for name in ('site', 'main'):
            known = set((settings.BASE_DIR / f'tools/tailwind.{name}.txt').read_text(encoding='utf8').split('\n'))
            new = build_css.class_names(name) - known
            self.assertFalse(new, f'New class names. Run: python tools/build_css.py  {sorted(new)}')


@override_settings(STATIC_ROOT=tempfile.gettempdir() + '/tapeflicker-no-static')
class NamedByContentStorageTests(SimpleTestCase):
    def test_videos_and_missing_files_keep_their_names(self):
        storage = NamedByContentStorage()
        for name in ('videos/tapeflicker_demo.mp4', 'images/not-there.png'):
            self.assertEqual(storage.url(name), f'/static/{name}')


class DatabaseTripTests(TestCase):
    def test_main_dashboard_does_not_ask_month_by_month(self):
        self.client.force_login(User.objects.create_superuser('boss', 'boss@example.com', 'password'))
        with self.assertNumQueries(10):
            self.client.get(reverse('manager:dashboard'))
