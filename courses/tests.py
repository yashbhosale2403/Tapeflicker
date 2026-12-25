import html
import re
from datetime import datetime, timedelta, timezone as dt_timezone

from django.core.cache import cache
from django.contrib.staticfiles import finders
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase, Client
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.urls import reverse
from .models import Course, Category, Module, Lesson, Enrollment, LiveClass, CourseReview
from .notes import notes_html

User = get_user_model()

class LessonAccessTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='password')
        self.category = Category.objects.create(name='Test Category', slug='test-category')
        self.course = Course.objects.create(
            title='Test Course',
            slug='test-course',
            category=self.category,
            instructor='Test Instructor',
            price=0.0,
            is_free=True
        )
        self.module = Module.objects.create(course=self.course, title='Test Module', order=1)
        
        # Create a preview lesson
        self.preview_lesson = Lesson.objects.create(
            module=self.module,
            title='Preview Lesson',
            video_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            duration='10:00',
            order=1,
            is_preview=True,
            is_published=True
        )
        
        # Create a locked lesson
        self.locked_lesson = Lesson.objects.create(
            module=self.module,
            title='Locked Lesson',
            video_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            duration='10:00',
            order=2,
            is_preview=False,
            is_published=True
        )

    def test_anonymous_user_can_access_preview_lesson(self):
        response = self.client.get(reverse('courses:lesson_player', args=[self.preview_lesson.id]))
        self.assertEqual(response.status_code, 200)

    def test_anonymous_user_is_redirected_for_locked_lesson(self):
        response = self.client.get(reverse('courses:lesson_player', args=[self.locked_lesson.id]))
        self.assertEqual(response.status_code, 302)
        expected_url = f"{reverse('courses:detail', args=[self.course.id])}?locked=1"
        self.assertRedirects(response, expected_url)

    def test_enrolled_user_can_access_locked_lesson(self):
        # Enroll user
        Enrollment.objects.create(user=self.user, course=self.course, is_active=True)
        self.client.login(username='testuser', password='password')
        
        response = self.client.get(reverse('courses:lesson_player', args=[self.locked_lesson.id]))
        self.assertEqual(response.status_code, 200)

    def test_unenrolled_authenticated_user_is_redirected_for_locked_lesson(self):
        self.client.login(username='testuser', password='password')
        response = self.client.get(reverse('courses:lesson_player', args=[self.locked_lesson.id]))
        self.assertEqual(response.status_code, 302)
        expected_url = f"{reverse('courses:detail', args=[self.course.id])}?locked=1"
        self.assertRedirects(response, expected_url)


class LiveClassTests(TestCase):
    MEETING = 'https://meet.google.com/abc-defg-hij'
    RECORDING = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'

    def setUp(self):
        self.course = Course.objects.create(title='Course', slug='course', instructor='T', price=10)
        self.student = User.objects.create_user('student', password='password')
        self.outsider = User.objects.create_user('outsider', password='password')
        self.staff = User.objects.create_user('staff', password='password', is_staff=True)
        self.enrollment = Enrollment.objects.create(user=self.student, course=self.course)

    def make(self, minutes=0, **extra):
        return LiveClass.objects.create(**{
            'course': self.course, 'title': 'Intro Session', 'meeting_url': self.MEETING,
            'starts_at': timezone.now() + timedelta(minutes=minutes), **extra,
        })

    def join(self, live, user=None):
        if user:
            self.client.force_login(user)
        return self.client.get(reverse('courses:join_live_class', args=[live.id]))

    def form_data(self, **extra):
        return {
            'course': self.course.id, 'title': 'Evening class', 'starts_at': '2099-01-10T18:00',
            'duration_minutes': 60, 'meeting_url': self.MEETING, **extra,
        }

    def test_only_enrolled_students_and_staff_can_join(self):
        live = self.make()
        self.assertIn(reverse('accounts:login'), self.join(live).url)
        self.assertIn('locked=1', self.join(live, self.outsider).url)
        self.assertEqual(self.join(live, self.student).url, self.MEETING)
        self.assertEqual(self.join(live, self.staff).url, self.MEETING)
        self.enrollment.is_active = False
        self.enrollment.save()
        self.assertIn('locked=1', self.join(live, self.student).url)

    def test_join_window(self):
        # Minutes until start, for a 60 minute class with 30 minutes of overrun
        for minutes, allowed in ((11, False), (9, True), (-89, True), (-91, False)):
            with self.subTest(minutes=minutes):
                url = self.join(self.make(minutes), self.student).url
                self.assertEqual(url == self.MEETING, allowed)
        cancelled = self.make(is_cancelled=True)
        self.assertEqual(self.join(cancelled, self.student).url, reverse('dashboard:home'))

    def test_pages_show_classes_to_enrolled_students_without_the_link(self):
        live = self.make()
        self.make(-600, title='Old Session', recording_url=self.RECORDING)
        join_url = reverse('courses:join_live_class', args=[live.id])
        detail = reverse('courses:detail', args=[self.course.id])
        for user, visible in ((self.student, True), (self.outsider, False)):
            self.client.force_login(user)
            for url in (reverse('dashboard:home'), detail):
                html = self.client.get(url).content.decode()
                self.assertEqual(join_url in html, visible)
                self.assertNotIn(self.MEETING, html)
            self.assertEqual(self.RECORDING in html, visible)

    def test_join_button_hidden_until_open(self):
        live = self.make(60)
        self.client.force_login(self.student)
        response = self.client.get(reverse('dashboard:home'))
        self.assertContains(response, 'Intro Session')
        self.assertNotContains(response, reverse('courses:join_live_class', args=[live.id]))

    def test_marking_complete_closes_the_class_and_can_be_undone(self):
        live = self.make()
        url = reverse('manager:live_class_complete', args=[live.id])
        listing = reverse('manager:live_class_list')
        join_url = reverse('courses:join_live_class', args=[live.id])
        self.client.force_login(self.student)
        self.client.post(url)
        live.refresh_from_db()
        self.assertIsNone(live.completed_at)

        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertContains(self.client.get(listing), 'Mark complete')
        self.assertRedirects(self.client.post(url), listing)
        page = self.client.get(listing)
        self.assertContains(page, '✓ Completed')
        self.assertNotContains(page, 'Start meeting')
        self.assertEqual([list(classes) for _, classes in page.context['groups']], [[], [live]])

        self.assertEqual(self.join(live, self.student).url, reverse('dashboard:home'))
        for page_url in (reverse('dashboard:home'), reverse('courses:detail', args=[self.course.id])):
            page = self.client.get(page_url)
            self.assertContains(page, '✓ Completed')
            self.assertNotContains(page, join_url)

        self.client.force_login(self.staff)
        self.client.post(url, {'undo': '1'})
        self.assertEqual(self.join(live, self.student).url, self.MEETING)

    def test_a_class_still_to_come_or_cancelled_cannot_be_completed(self):
        self.client.force_login(self.staff)
        for live in (self.make(60), self.make(is_cancelled=True)):
            self.client.post(reverse('manager:live_class_complete', args=[live.id]))
            live.refresh_from_db()
            self.assertIsNone(live.completed_at)
        self.assertNotContains(self.client.get(reverse('manager:live_class_list')), 'Mark complete')

    def test_manager_times_are_ist(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse('manager:live_class_create'), self.form_data())
        self.assertRedirects(response, reverse('manager:live_class_list'))
        live = LiveClass.objects.get()
        expected = datetime(2099, 1, 10, 12, 30, tzinfo=dt_timezone.utc)
        self.assertEqual(live.starts_at, expected)
        edit = reverse('manager:live_class_update', args=[live.id])
        self.assertContains(self.client.get(edit), 'value="2099-01-10T18:00"')
        self.client.post(edit, self.form_data(title='Renamed'))
        live.refresh_from_db()
        self.assertEqual((live.title, live.starts_at), ('Renamed', expected))
        self.assertContains(self.client.get(reverse('manager:live_class_list')), '6:00 PM')

    def test_manager_rejects_bad_input(self):
        self.client.force_login(self.staff)
        for bad in ({'starts_at': '2020-01-01T10:00'}, {'starts_at': ''}, {'meeting_url': 'javascript:alert(1)'},
                    {'meeting_url': 'http://example.com/x'}, {'duration_minutes': 0}):
            with self.subTest(bad=bad):
                response = self.client.post(reverse('manager:live_class_create'), self.form_data(**bad))
                self.assertEqual(response.status_code, 200)
        self.assertFalse(LiveClass.objects.exists())

    def test_manager_pages_are_staff_only_and_delete_needs_post(self):
        live = self.make()
        delete = reverse('manager:live_class_delete', args=[live.id])
        self.client.force_login(self.student)
        for url in (reverse('manager:live_class_list'), reverse('manager:live_class_create'), delete):
            self.assertEqual(self.client.post(url).status_code, 302)
        self.client.force_login(self.staff)
        self.client.get(delete)
        self.assertTrue(LiveClass.objects.exists())
        self.client.post(delete)
        self.assertFalse(LiveClass.objects.exists())


class HostedVideoTests(TestCase):
    VIDEO = 'videos/courses/cloud-linux-devops/01.mp4'

    def setUp(self):
        self.course = Course.objects.create(title='Course', slug='course', instructor='T', price=10)
        self.module = Module.objects.create(course=self.course, title='Module', order=1)

    def lesson(self, **extra):
        return Lesson(module=self.module, title='Lesson', duration='02:00', **extra)

    def test_accepts_a_video_in_the_static_folder(self):
        lesson = self.lesson(hosted_video=self.VIDEO)
        lesson.full_clean()
        self.assertEqual(lesson.hosted_video_url, f'/static/{self.VIDEO}')

    def test_rejects_wrong_videos(self):
        youtube = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
        for fields in (
            {},
            {'hosted_video': 'videos/courses/missing.mp4'},
            {'hosted_video': 'videos/../../db.mp4'},
            {'hosted_video': 'https://example.com/a.mp4'},
            {'hosted_video': self.VIDEO, 'video_url': youtube},
        ):
            with self.subTest(fields), self.assertRaises(ValidationError):
                self.lesson(**fields).full_clean()

    def test_locked_lesson_does_not_show_its_video(self):
        lesson = self.lesson(hosted_video=self.VIDEO)
        lesson.save()
        self.assertEqual(self.client.get(reverse('courses:lesson_player', args=[lesson.id])).status_code, 302)
        self.assertNotContains(self.client.get(reverse('courses:detail', args=[self.course.id])), self.VIDEO)

    def test_manager_can_add_a_hosted_lesson(self):
        staff = User.objects.create_user('staff', password='password', is_staff=True)
        self.client.force_login(staff)
        url = reverse('manager:lesson_create', args=[self.course.id])
        data = {'module': self.module.id, 'title': 'New', 'duration': '02:00', 'order': 1, 'is_published': 'on'}
        response = self.client.post(url, {**data, 'hosted_video': 'videos/courses/missing.mp4'})
        self.assertContains(response, 'There is no such file in the static folder.')
        self.assertEqual(self.client.post(url, {**data, 'hosted_video': self.VIDEO}).status_code, 302)
        self.assertTrue(Lesson.objects.filter(title='New', hosted_video=self.VIDEO).exists())


class CloudLinuxDevOpsCourseTests(TestCase):
    """The course is added by migration 0010."""

    def setUp(self):
        self.course = Course.objects.get(slug='cloud-linux-devops')
        self.lessons = list(Lesson.objects.filter(module__course=self.course).order_by('module__order', 'order'))

    def test_syllabus(self):
        self.assertTrue(self.course.is_free)
        self.assertEqual(self.course.modules.count(), 5)
        self.assertEqual(len(self.lessons), 16)
        seconds = 0
        for lesson in self.lessons:
            minutes, rest = map(int, lesson.duration.split(':'))
            seconds += minutes * 60 + rest
            self.assertTrue(lesson.notes)
            lesson.full_clean()  # also checks that the video file exists
            self.assertIsNotNone(finders.find(lesson.hosted_video.replace('.mp4', '.jpg')))
        self.assertTrue(30 * 60 <= seconds <= 60 * 60)

    def test_anyone_can_watch_every_lesson(self):
        for lesson in self.lessons:
            response = self.client.get(reverse('courses:lesson_player', args=[lesson.id]))
            self.assertContains(response, f'src="/static/{lesson.hosted_video}"')
            self.assertNotContains(response, 'youtube.com/iframe_api')

    def test_course_can_be_found(self):
        detail = reverse('courses:detail', args=[self.course.id])
        cover = self.course.cover_url
        self.assertTrue(cover.endswith('/cloud-linux-devops.webp'))
        self.assertContains(self.client.get(reverse('courses:list')), cover)
        self.assertContains(self.client.get(detail), self.lessons[-1].title)
        self.assertContains(self.client.get(reverse('core:home')), f'"url": "{detail}"')


class CybersecurityCourseTests(TestCase):
    """The course is added by migration 0015."""

    def setUp(self):
        self.course = Course.objects.get(slug='cybersecurity')
        self.lessons = list(Lesson.objects.filter(module__course=self.course).order_by('module__order', 'order'))

    def test_syllabus(self):
        self.assertTrue(self.course.is_free)
        self.assertEqual(self.course.category.name, 'Cybersecurity')
        self.assertEqual(self.course.modules.count(), 10)
        self.assertEqual(len(self.lessons), 58)
        for lesson in self.lessons:
            with self.subTest(lesson.title):
                self.assertGreater(len(lesson.notes.split()), 300)
                self.assertRegex(lesson.duration, r'^0[3-6]:[0-5]\d$')
                lesson.full_clean()  # also checks that the video file exists
                self.assertIsNotNone(finders.find(lesson.hosted_video.replace('.mp4', '.jpg')))
        minutes = sum(lesson.get_duration_in_minutes() for lesson in self.lessons)
        self.assertGreaterEqual(minutes, 4 * 60)  # the title promises four hours

    def test_every_lesson_shows_its_video_and_all_its_notes(self):
        for lesson in self.lessons:
            with self.subTest(lesson.title):
                response = self.client.get(reverse('courses:lesson_player', args=[lesson.id]))
                self.assertContains(response, f'src="/static/{lesson.hosted_video}"')
                page = re.sub(r'\W', '', html.unescape(re.sub(r'<[^>]+>', '', response.content.decode())))
                for line in lesson.notes.splitlines():
                    line = re.sub(r'^\d+\. ', '', line)
                    self.assertIn(re.sub(r'\W', '', line), page)

    def test_course_can_be_found(self):
        self.assertTrue(self.course.cover_url.endswith('/cybersecurity.webp'))
        self.assertContains(self.client.get(reverse('courses:list')), self.course.cover_url)
        detail = reverse('courses:detail', args=[self.course.id])
        self.assertContains(self.client.get(detail), self.lessons[-1].title)
        self.assertContains(self.client.get(reverse('core:home')), f'"url": "{detail}"')


class LessonNotesTests(SimpleTestCase):
    def test_headings_lists_and_text(self):
        self.assertEqual(
            notes_html('KEY IDEAS (SHORT)\n- Risk: how bad.\n- Plain\nMore text here, friend.\n\nSTEPS\n1. One\n2. Two'),
            '<h3>KEY IDEAS (SHORT)</h3><ul><li><strong>Risk:</strong> how bad.</li><li>Plain</li></ul>'
            '<p>More text here, friend.</p><h3>STEPS</h3><ol start="1"><li>One</li><li>Two</li></ol>')

    def test_code_keeps_its_shape(self):
        for notes, code in (
            ('Run this.\n    if a:\n        b()', 'if a:\n    b()'),
            ('COMMANDS\nls -l   list\npwd', 'ls -l   list\npwd'),
            ('DOCKERFILE\nFROM python\nCOPY . .', 'FROM python\nCOPY . .'),
            ('test.yml\njobs:\n  test:\n    steps:', 'test.yml\njobs:\n  test:\n    steps:'),
        ):
            with self.subTest(notes):
                self.assertIn(f'<code>{code}</code>', notes_html(notes))

    def test_html_in_notes_is_shown_not_run(self):
        bad = '<script>alert(1)</script>'
        for notes in (bad, f'- {bad}', f'- {bad}: x', f'1. {bad}', f'    {bad}', f'A{bad.upper()}'):
            with self.subTest(notes):
                self.assertNotIn('<script', notes_html(notes).lower())

    def test_empty_notes(self):
        self.assertEqual(notes_html(''), '')
        self.assertEqual(notes_html(' \n\n '), '')


class EnrollFlowTests(TestCase):
    def setUp(self):
        cache.clear()  # the sign-in rate limiter counts across tests
        self.course = Course.objects.get(slug='cloud-linux-devops')
        self.enroll = reverse('courses:enroll_free', args=[self.course.id])
        self.detail = reverse('courses:detail', args=[self.course.id])
        self.user = User.objects.create_user('learner', password='pw')

    def enrolled(self):
        return Enrollment.objects.filter(user=self.user, course=self.course).exists()

    def test_enrolling_stays_on_the_course_page_and_animates_once(self):
        self.client.force_login(self.user)
        response = self.client.post(self.enroll, follow=True)
        self.assertRedirects(response, self.detail)
        self.assertContains(response, "You're enrolled!")
        self.assertContains(response, 'Continue Learning')
        self.assertNotContains(self.client.get(self.detail), "You're enrolled!")

    def test_visitor_is_enrolled_after_signing_in(self):
        response = self.client.post(self.enroll)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.enroll}")
        self.assertEqual(self.client.get(response.url).context['next_url'], self.enroll)
        self.client.post(reverse('accounts:login'), {'username': 'learner', 'password': 'pw'}, content_type='application/json')
        self.assertContains(self.client.get(self.enroll, follow=True), "You're enrolled!")
        self.assertTrue(self.enrolled())

    def test_a_link_alone_does_not_enroll(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(self.enroll), self.detail)
        self.assertFalse(self.enrolled())

    def test_sign_in_never_sends_people_to_another_site(self):
        for bad in ('https://evil.example/', '//evil.example/', 'javascript:alert(1)'):
            for page in ('accounts:login', 'accounts:signup'):
                response = self.client.get(reverse(page), {'next': bad})
                self.assertEqual(response.context['next_url'], reverse('dashboard:home'))


class CourseListTests(TestCase):
    def setUp(self):
        Course.objects.all().delete()
        Category.objects.all().delete()
        self.tools = Category.objects.create(name='Tools', slug='tools')
        Category.objects.create(name='Empty track', slug='empty')
        self.course = Course.objects.create(
            title='Git', slug='git', category=self.tools, instructor='A', price=499, difficulty='Beginner')
        module = Module.objects.create(course=self.course, title='Start', order=1)
        Lesson.objects.create(module=module, title='One', video_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ', duration='30:00', order=1, is_published=True)
        Lesson.objects.create(module=module, title='Draft', video_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ', duration='30:00', order=2, is_published=False)
        self.user = User.objects.create_user(username='u', password='p')

    def page(self, **params):
        return self.client.get(reverse('courses:list'), params)

    def test_shows_published_lessons_rupees_and_no_empty_tracks(self):
        page = self.page()
        for text in ('1 lesson<', '30 min', '₹499', 'View course', '1 course open now', 'cl-solo"'):
            self.assertContains(page, text)
        for text in ('Empty track', '$499', '★'):
            self.assertNotContains(page, text)
        self.assertContains(self.client.get(reverse('courses:detail', args=[self.course.id])), '₹499')

    def test_student_sees_progress_and_visible_rating(self):
        Enrollment.objects.create(user=self.user, course=self.course, progress=40)
        CourseReview.objects.create(user=self.user, course=self.course, rating=4)
        hidden = User.objects.create_user(username='h', password='p')
        CourseReview.objects.create(user=hidden, course=self.course, rating=1, is_visible=False)
        self.client.force_login(self.user)
        for text in ('40% done', 'Continue', '★ 4.0'):
            self.assertContains(self.page(), text)

    def test_unknown_track_offers_to_suggest_a_course(self):
        self.assertContains(self.page(category='empty'), 'Suggest a course')


class OddProgressTests(TestCase):
    def test_broken_data_is_refused_and_long_times_are_capped(self):
        user = User.objects.create_user('asha')
        lesson = Lesson.objects.filter(module__course__slug='cloud-linux-devops').first()
        Enrollment.objects.create(user=user, course=lesson.module.course)
        self.client.force_login(user)
        send = lambda body: self.client.post(f'/courses/api/track-lesson/{lesson.id}/', body, content_type='application/json')
        for body in ('nope', '[]', '5', '{"watched_seconds": "x"}', '{"watched_seconds": null}', '{"watched_seconds": Infinity}'):
            self.assertEqual(send(body).status_code, 400, body)
        self.assertEqual(send('{"watched_seconds": 99999999999999999999}').json()['watched_seconds'], 86400)
        self.assertEqual(send('').status_code, 200)
