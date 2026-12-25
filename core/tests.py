import json
import os
import subprocess
import sys

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.template.loader import get_template
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from courses.models import Category, Course, Lesson, Module

from .models import ContactMessage, Event


class HomePageTests(TestCase):
    def test_demo_video_is_ours_and_exists(self):
        response = self.client.get(reverse('core:home'))
        self.assertContains(response, 'src="/static/videos/tapeflicker_demo.mp4"')
        self.assertNotContains(response, 'gtv-videos-bucket')
        self.assertIsNotNone(finders.find('videos/tapeflicker_demo.mp4'))


class HomeCoursesTests(TestCase):
    """The Trending courses section shows what is on the site, nothing invented."""

    def setUp(self):
        Course.objects.all().delete()

    def make(self, title, slug, **kw):
        category, _ = Category.objects.get_or_create(name='Networks', slug='networks')
        fields = dict(title=title, slug=slug, category=category, instructor='Flick', price=0,
                      difficulty='Beginner', description='About it.', is_free=True)
        fields.update(kw)
        return Course.objects.create(**fields)

    def home(self):
        return self.client.get(reverse('core:home'))

    def test_real_course_is_shown_with_its_link_and_length(self):
        course = self.make('Real Course', 'real-course')
        module = Module.objects.create(course=course, title='First steps', order=1)
        Lesson.objects.create(module=module, title='One', hosted_video='videos/tapeflicker_demo.mp4', duration='02:00', order=1)
        Lesson.objects.create(module=module, title='Two', hosted_video='videos/tapeflicker_demo.mp4', duration='03:00', order=2)
        Lesson.objects.create(module=module, title='Draft', hosted_video='videos/tapeflicker_demo.mp4', duration='30:00', order=3, is_published=False)
        card = self.home().context['course_cards_json']
        self.assertIn('Real Course', card)
        self.assertIn(reverse('courses:detail', args=[course.id]), card)
        self.assertIn('2 lessons', card)
        self.assertIn('5 min', card)
        self.assertIn('First steps', card)

    def test_invented_and_locked_courses_are_not_shown(self):
        self.make('Secret Course', 'secret-course', is_locked=True)
        response = self.home()
        self.assertNotContains(response, 'Secret Course')
        self.assertNotContains(response, 'Ethical Hacking & Pentesting')
        self.assertNotContains(response, 'course art')

    def test_paid_course_shows_the_price_students_pay(self):
        self.make('Paid', 'paid', is_free=False, price=999, discount_price=499)
        self.assertIn('499', self.home().context['course_cards_json'])
        self.assertNotIn('999', self.home().context['course_cards_json'])

    def test_a_title_cannot_break_out_of_the_script(self):
        self.make('</script><b>x', 'odd')
        self.assertNotContains(self.home(), '</script><b>x')

    def test_devops_course_uses_its_own_thumbnail(self):
        course = self.make('Cloud', 'cloud-linux-devops')
        self.assertEqual(course.cover_url, '/static/images/courses/cloud-linux-devops.webp')
        self.assertIsNotNone(finders.find('images/courses/cloud-linux-devops.webp'))


class AboutPageTests(TestCase):
    def test_flick_real_courses_and_clean_social_links(self):
        Course.objects.all().delete()
        category = Category.objects.create(name='Networks', slug='networks')
        fields = dict(category=category, instructor='Flick', price=0, difficulty='Beginner', description='x', is_free=True)
        Course.objects.create(title='Open course', slug='open-course', **fields)
        Course.objects.create(title='Hidden course', slug='hidden-course', is_locked=True, **fields)
        response = self.client.get(reverse('core:about'))
        self.assertContains(response, 'Open course')
        self.assertNotContains(response, 'Hidden course')
        self.assertContains(response, 'href="https://www.instagram.com/tapeflicker.official/"')
        self.assertContains(response, 'href="https://www.linkedin.com/company/tapeflicker/"')
        for name in ('flick-wave', 'flick-hello', 'flick-ride', 'flick-teach', 'video-poster'):
            self.assertContains(response, f'images/about/{name}.webp')
            self.assertIsNotNone(finders.find(f'images/about/{name}.webp'))


class ContactPageTests(TestCase):
    GOOD = {'name': 'Asha', 'email': 'asha@example.com', 'subject': 'Hello', 'message': 'A question'}

    def setUp(self):
        cache.clear()   # one address may send three messages a minute

    def post(self, **changes):
        return self.client.post(reverse('core:contact'), {**self.GOOD, **changes})

    def test_page_shows_flick_and_every_way_to_reach_us(self):
        response = self.client.get(reverse('core:contact'))
        self.assertIsNotNone(finders.find('images/about/flick-peek.webp'))
        for text in ('flick-peek.webp', 'mailto:tapeflicker8411@gmail.com', reverse('chat:hub'),
                     'https://www.instagram.com/tapeflicker.official/', 'https://www.linkedin.com/company/tapeflicker/'):
            self.assertContains(response, text)

    def test_message_is_saved(self):
        self.assertEqual(self.post().json(), {'success': True})
        self.assertEqual(ContactMessage.objects.get().email, 'asha@example.com')

    def test_bad_messages_are_refused_with_a_reason(self):
        for changes, reason in (({'message': ' '}, 'fill in'), ({'email': 'nope'}, 'email'), ({'subject': 'x' * 201}, 'too long')):
            response = self.post(**changes)
            self.assertEqual(response.status_code, 400)
            self.assertIn(reason, response.json()['message'])
        self.assertFalse(ContactMessage.objects.exists())

    def test_only_sending_is_limited_not_looking(self):
        for _ in range(5):
            self.assertEqual(self.client.get(reverse('core:contact')).status_code, 200)
        self.assertEqual([self.post().status_code for _ in range(4)], [200, 200, 200, 429])

    def test_link_can_fill_in_the_subject(self):
        response = self.client.get(reverse('core:contact'), {'about': 'Interested in "CTF"<script>'})
        self.assertContains(response, 'value="Interested in &quot;CTF&quot;&lt;script&gt;"')


class HomeEventsTests(TestCase):
    def test_only_upcoming_active_events_are_shown(self):
        now, day = timezone.now(), timezone.timedelta(days=1)
        soon = Event.objects.create(title='Soon', description='<b>Hi</b>', event_type='Workshop', date=now + day)
        Event.objects.create(title='Past', description='x', date=now - day)
        Event.objects.create(title='Off', description='x', date=now + day, is_active=False)
        cards = json.loads(self.client.get(reverse('core:home')).context['event_cards_json'])
        self.assertEqual([c['title'] for c in cards], ['Soon'])
        self.assertEqual((cards[0]['desc'], cards[0]['url']), ('Hi', reverse('core:event_detail', args=[soon.id])))

    def test_template_has_no_conditions_it_cannot_read(self):
        """`{{ a ? b : c }}` silently prints nothing on this page, which once kept the pillars shut."""
        source = get_template('core/home.html').template.source
        self.assertNotRegex(source, r'\{\{[^}]* \? ')


class EventsPageTests(TestCase):
    def event(self, title, hours, **extra):
        date = timezone.now() + timezone.timedelta(hours=hours)
        return Event.objects.create(title=title, description='x', date=date, **extra)

    def test_only_started_events_are_live_and_ended_ones_are_gone(self):
        self.event('Next week', 100)
        self.event('Ended', -5)
        page = self.client.get(reverse('core:event_list'))
        self.assertEqual([e.title for e in page.context['events']], ['Next week'])
        self.assertNotContains(page, 'LIVE\n')
        self.event('Running', -1)
        self.assertContains(self.client.get(reverse('core:event_list')), 'LIVE\n', count=1)

    def test_empty_page_offers_to_suggest_an_event(self):
        self.assertContains(self.client.get(reverse('core:event_list')), 'Suggest an event')

    def test_joining_goes_to_the_contact_form_unless_there_is_a_link(self):
        ask = self.client.get(reverse('core:event_detail', args=[self.event('A & B', 5).id]))
        self.assertContains(ask, '?about=I%20want%20to%20join%3A%20A%20%26%20B"')
        self.assertNotContains(ask, 'wa.me')
        link = self.event('C', 5, registration_link='https://example.com/r')
        self.assertContains(self.client.get(reverse('core:event_detail', args=[link.id])), 'https://example.com/r')
        ended = self.client.get(reverse('core:event_detail', args=[self.event('D', -5).id]))
        self.assertNotContains(ended, 'Ask to join')


class ProtectionTests(TestCase):
    def rules(self, path):
        header = self.client.get(path)['Content-Security-Policy']
        return dict(rule.split(' ', 1) for rule in header.split('; '))

    def test_scripts_only_come_from_the_places_we_use(self):
        for path in ('/', '/courses/', '/accounts/login/'):
            scripts = self.rules(path)['script-src'].split()
            self.assertFalse({'http:', 'https:', '*', 'https://cdn.jsdelivr.net', 'https://unpkg.com'} & set(scripts))
            self.assertEqual("'unsafe-eval'" in scripts, path == '/')
            self.assertEqual(self.rules(path)['default-src'], "'self'")

    def start(self, **env):
        """Loads the settings the way a server would, with only these variables set."""
        code = ('import dotenv; dotenv.load_dotenv = lambda: None; from tapeflicker_proj import settings as s;'
                'print(s.DEBUG, s.ALLOWED_HOSTS)')
        keep = {k: v for k, v in os.environ.items() if k in ('PATH', 'SYSTEMROOT', 'TEMP', 'HOME')}
        return subprocess.run([sys.executable, '-c', code], cwd=settings.BASE_DIR, env=keep | env, capture_output=True, text=True)

    def test_missing_settings_stop_the_site_instead_of_opening_it(self):
        self.assertIn('DJANGO_SECRET_KEY is not set', self.start().stderr)
        self.assertEqual(self.start(DJANGO_SECRET_KEY='x', RENDER_EXTERNAL_HOSTNAME='t.example').stdout.strip(),
                         "False ['t.example', '127.0.0.1']")
        self.assertEqual(self.start(DJANGO_DEBUG='True').stdout.strip(), "True ['*']")
