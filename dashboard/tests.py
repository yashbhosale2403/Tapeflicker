from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from courses.models import Certificate, Course, CourseReview, Enrollment, Lesson, Module, UserLessonProgress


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


class ReviewTests(TestCase):
    def setUp(self):
        self.course = Course.objects.get(slug='cloud-linux-devops')
        self.lessons = Lesson.objects.filter(module__course=self.course)
        self.user = User.objects.create_user('asha@example.com', password='pw', first_name='Asha', last_name='Rao')
        self.enrollment = Enrollment.objects.create(user=self.user, course=self.course)
        self.url = reverse('courses:review', args=[self.course.id])
        self.detail = reverse('courses:detail', args=[self.course.id])
        self.client.force_login(self.user)

    def finish(self):
        for lesson in self.lessons:
            answer = self.client.post(reverse('courses:mark_lesson_complete', args=[lesson.id])).json()
        return answer['certificate_url']

    def test_asked_once_after_finishing_and_the_review_is_shown(self):
        certificate = self.finish()
        self.assertContains(self.client.get(certificate), 'setTimeout(() => document.getElementById(\'review-dialog\')')
        again = self.client.get(certificate)
        self.assertNotContains(again, 'setTimeout(() => document.getElementById(\'review-dialog\')')
        self.assertContains(again, 'Write a review')
        self.assertContains(self.client.get(reverse('dashboard:home')), 'Write a review')

        response = self.client.post(self.url, {'rating': '4', 'text': ' <b>Great</b> ', 'came_from': 'certificate'})
        self.assertRedirects(response, certificate)
        self.assertContains(self.client.get(certificate), 'Thanks for your review!')
        self.assertContains(self.client.get(reverse('dashboard:home')), 'Edit your review')
        self.client.logout()
        page = self.client.get(self.detail)
        self.assertContains(page, '&lt;b&gt;Great&lt;/b&gt;')
        self.assertContains(page, '4.0 out of 5 (1 review)')
        self.assertContains(page, 'Asha R.')
        self.assertNotContains(page, 'asha@example.com')
        self.assertNotContains(page, 'id="review-dialog"')

    def test_only_people_who_finished_can_review(self):
        self.assertNotContains(self.client.get(self.detail), 'id="review-dialog"')
        self.assertRedirects(self.client.post(self.url, {'rating': '5'}), self.detail)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.client.logout()
        self.assertIn(reverse('accounts:login'), self.client.post(self.url, {'rating': '5'}).url)
        self.assertFalse(CourseReview.objects.exists())

    def test_sending_again_edits_and_bad_stars_are_refused(self):
        self.finish()
        for bad in ('', '0', '6', '-1', 'x'):
            self.client.post(self.url, {'rating': bad})
        self.assertFalse(CourseReview.objects.exists())
        self.client.post(self.url, {'rating': '2'})
        self.client.post(self.url, {'rating': '5', 'text': 'x' * 1500})
        review = CourseReview.objects.get()
        self.assertEqual((review.rating, len(review.text)), (5, 1000))

    def test_a_hidden_review_stays_hidden_after_an_edit(self):
        self.finish()
        CourseReview.objects.create(user=self.user, course=self.course, rating=1, text='rude words', is_visible=False)
        self.client.post(self.url, {'rating': '1', 'text': 'rude words again'})
        self.client.logout()
        page = self.client.get(self.detail)
        self.assertNotContains(page, 'rude words')
        self.assertContains(page, 'No reviews yet.')


class UnenrollTests(TestCase):
    def setUp(self):
        self.course = Course.objects.get(slug='cloud-linux-devops')
        self.user = User.objects.create_user('asha')
        self.enrollment = Enrollment.objects.create(user=self.user, course=self.course)
        self.client.force_login(self.user)

    def unenroll(self, **data):
        self.client.post(reverse('dashboard:delete_enrollment', args=[self.enrollment.id]), data)
        return not Enrollment.objects.filter(id=self.enrollment.id).exists()

    def test_only_the_code_on_the_page_works(self):
        self.assertFalse(self.unenroll(code=''))
        page = self.client.get(reverse('dashboard:home'))
        code = page.context['unenroll_code']
        self.assertContains(page, f'{code[:3]} {code[3:]}')
        self.assertFalse(self.unenroll(two_factor_code='1', expected_code='1'))
        self.assertFalse(self.unenroll(code='000000'))
        self.assertTrue(self.unenroll(code=code))
        self.assertNotIn('unenroll_code', self.client.session)

    def test_an_enrolment_staff_switched_off_cannot_be_removed(self):
        code = self.client.get(reverse('dashboard:home')).context['unenroll_code']
        Enrollment.objects.update(is_active=False)
        self.assertFalse(self.unenroll(code=code))

    def test_very_long_names_are_cut(self):
        self.client.post(reverse('dashboard:settings'), {'first_name': 'x' * 500, 'last_name': 'y' * 500})
        self.user.refresh_from_db()
        self.assertEqual((len(self.user.first_name), len(self.user.last_name)), (150, 150))
