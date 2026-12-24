from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from courses.models import Category, Course, Lesson, Module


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
