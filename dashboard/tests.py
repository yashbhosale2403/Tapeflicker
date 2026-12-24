from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from courses.models import Certificate, Course, Enrollment, Lesson, Module, UserLessonProgress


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


class CertificateTests(TestCase):
    def setUp(self):
        self.course = Course.objects.get(slug='cloud-linux-devops')
        self.lessons = list(Lesson.objects.filter(module__course=self.course).order_by('module__order', 'order'))
        self.user = User.objects.create_user('asha', password='pw', first_name='Asha', last_name='Rao')
        Enrollment.objects.create(user=self.user, course=self.course)
        self.client.force_login(self.user)

    def finish(self, lesson):
        return self.client.post(reverse('courses:mark_lesson_complete', args=[lesson.id])).json()

    def finish_all(self):
        return [self.finish(lesson)['certificate_url'] for lesson in self.lessons]

    def test_only_the_last_lesson_gives_a_certificate_and_it_celebrates_once(self):
        urls = self.finish_all()
        certificate = Certificate.objects.get(user=self.user)
        self.assertEqual(urls[:-1], [''] * (len(self.lessons) - 1))
        self.assertEqual(urls[-1], reverse('dashboard:certificate', args=[certificate.number]))
        self.assertContains(self.client.get(urls[-1]), 'Course complete!')
        self.assertNotContains(self.client.get(urls[-1]), 'Course complete!')
        self.assertEqual(self.finish(self.lessons[0])['certificate_url'], '')
        self.assertEqual(Certificate.objects.count(), 1)

    def test_tape_shows_the_lessons_of_its_own_course(self):
        other = Course.objects.create(title='Other', slug='other', instructor='T', price=0, difficulty='Beginner', description='d')
        module = Module.objects.create(course=other, title='M')
        Lesson.objects.create(module=module, title='Clip', video_url='https://youtu.be/aqz-KE-bpKQ', duration='1:00')
        self.finish_all()
        mine, _ = Certificate.issue(self.user, self.course)
        self.assertEqual([l['title'] for l in mine.data['lessons']], [l.title for l in self.lessons])
        self.assertTrue(all(l['picture'].endswith('.jpg') for l in mine.data['lessons']))
        theirs, _ = Certificate.issue(self.user, other)
        self.assertEqual(theirs.data['lessons'], [{'title': 'Clip', 'picture': 'https://i.ytimg.com/vi/aqz-KE-bpKQ/mqdefault.jpg'}])
        self.assertNotEqual(mine.number, theirs.number)

    def test_stays_after_a_new_lesson_or_unenrolling(self):
        self.finish_all()
        Lesson.objects.create(module=self.lessons[0].module, title='New', video_url='https://youtu.be/aqz-KE-bpKQ', duration='1:00', order=99)
        data = Certificate.objects.get(user=self.user).data
        self.assertEqual((data['name'], len(data['lessons'])), ('Asha Rao', len(self.lessons)))
        Enrollment.objects.all().delete()
        self.assertContains(self.client.get(reverse('dashboard:certificates')), data['number'])

    def test_courses_finished_earlier_get_one(self):
        Enrollment.objects.update(progress=100)
        self.assertContains(self.client.get(reverse('dashboard:certificates')), 'TF-')
        self.assertEqual(Certificate.objects.count(), 1)

    def test_only_the_student_and_staff_can_open_it(self):
        url = self.finish_all()[-1]
        User.objects.create_user('other', password='pw')
        User.objects.create_user('boss', password='pw', is_staff=True)
        for name, status in (('other', 404), ('boss', 200)):
            self.client.force_login(User.objects.get(username=name))
            self.assertEqual(self.client.get(url).status_code, status)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_a_name_cannot_break_out_of_the_page(self):
        User.objects.filter(id=self.user.id).update(first_name='</script><script>alert(1)', last_name='')
        self.assertNotContains(self.client.get(self.finish_all()[-1]), '<script>alert(1)')

    def test_modules_show_how_much_is_done(self):
        for lesson in self.lessons[:3]:
            self.finish(lesson)
        for url in (reverse('courses:detail', args=[self.course.id]),
                    reverse('courses:lesson_player', args=[self.lessons[0].id])):
            response = self.client.get(url)
            self.assertEqual([m.done_percent for m in response.context['modules']], [75, 0, 0, 0, 0])
            self.assertContains(response, '75%</span> · 4 lessons')
        self.client.logout()
        self.assertNotContains(self.client.get(reverse('courses:detail', args=[self.course.id])), '%</span> · ')
