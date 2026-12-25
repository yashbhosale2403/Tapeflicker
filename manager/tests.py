import re
from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from chat.models import ChatMessage, ChatParticipantState, ChatReport, CourseChatRoom
from core.models import ContactMessage, Event, SiteSetting
from courses.models import Category, Course, Enrollment, Lesson, LessonResource, LiveClass, Module
from .models import AuditLog, SupportTicket

VIDEO = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'


class DashboardTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('boss', 'boss@example.com', 'x')
        self.client.force_login(self.admin)

    def post(self, name, *args, **data):
        return self.client.post(reverse(f'manager:{name}', args=args), data, follow=True)


class FilledDashboardTests(DashboardTestCase):
    """One of everything, so every page has rows and every row's buttons can be tried."""

    def setUp(self):
        super().setUp()
        self.student = User.objects.create_user('sam', 'sam@example.com', 'x')  # No profile, on purpose
        self.category = Category.objects.create(name='Networking', slug='networking')
        self.course = Course.objects.create(
            title='Packets', slug='packets', category=self.category, instructor='Asha', price=1000,
            discount_price=400, difficulty='Beginner', description='d', is_featured=True,
        )
        self.module = Module.objects.create(course=self.course, title='Start', order=1)
        self.lesson = Lesson.objects.create(module=self.module, title='One', video_url=VIDEO, duration='2:00', order=1)
        self.resource = LessonResource.objects.create(lesson=self.lesson, title='Notes', external_url='https://example.com')
        self.enrollment = Enrollment.objects.create(user=self.student, course=self.course)
        self.event = Event.objects.create(title='Capture night', description='d', date=timezone.now() + timedelta(days=2))
        self.live = LiveClass.objects.create(
            course=self.course, title='Doubts', starts_at=timezone.now() + timedelta(hours=1), meeting_url='https://meet.google.com/abc')
        self.contact = ContactMessage.objects.create(name='Ria', email='ria@example.com', subject='Fees & dates', message='Hi')
        self.ticket = SupportTicket.objects.create(user=self.student, subject='Video stuck')
        self.room = CourseChatRoom.objects.create(course=self.course)
        self.state = ChatParticipantState.objects.create(room=self.room, user=self.student)
        self.message = ChatMessage.objects.create(room=self.room, user=self.student, content='hello all')
        self.report = ChatReport.objects.create(message=self.message, reporter=self.student, reason='spam')
        AuditLog.objects.create(actor=self.admin, action='BLOCK_USER', details='x')

    def test_every_link_in_the_dashboard_opens(self):
        seen, queue = set(), [reverse('manager:dashboard')]
        while queue:
            url = queue.pop()
            if url in seen:
                continue
            seen.add(url)
            response = self.client.get(url, follow=True)
            self.assertEqual(response.status_code, 200, url)
            # Lesson notes in a textarea may teach template code
            html = re.sub(r'<(script|textarea).*?</\1>', '', response.content.decode(), flags=re.S)
            self.assertNotIn('{{', html, url)
            self.assertNotIn('{%', html, url)
            self.assertNotRegex(html, r'\$\s?\d', url)
            queue += [link for link in re.findall(r'href="(/main/[^"]*)"', html)]
        self.assertGreater(len(seen), 25)

    def test_visitors_and_students_are_kept_out(self):
        for name in ('dashboard', 'course_list', 'search', 'settings_view', 'student_list'):
            self.client.logout()
            self.assertEqual(self.client.get(reverse(f'manager:{name}')).status_code, 302)
            self.client.force_login(self.student)
            self.assertEqual(self.client.get(reverse(f'manager:{name}')).status_code, 302)

    def test_money_is_what_students_pay(self):
        self.assertEqual(self.client.get(reverse('manager:dashboard')).context['revenue'], Decimal(400))
        self.assertEqual(self.client.get(reverse('manager:payment_list')).context['total_revenue'], Decimal(400))
        self.assertContains(self.client.get(reverse('manager:course_list')), '₹400')
        Course.objects.update(is_free=True)
        self.assertEqual(self.client.get(reverse('manager:payment_list')).context['total_revenue'], 0)
        self.assertContains(self.client.get(reverse('manager:course_list')), 'Free')

    def test_course_list_counts_and_filters_by_real_categories(self):
        Category.objects.exclude(pk=self.category.pk).delete()
        page = self.client.get(reverse('manager:course_list'))
        self.assertContains(page, '1 Enrolled')
        self.assertContains(page, '<option>Networking</option>', html=True)
        self.assertNotContains(page, '<option>Cybersecurity</option>', html=True)

    def test_dashboard_leaves_out_past_events(self):
        Event.objects.create(title='Long gone', description='d', date=timezone.now() - timedelta(days=9))
        page = self.client.get(reverse('manager:dashboard'))
        self.assertContains(page, 'Capture night')
        self.assertNotContains(page, 'Long gone')

    def test_search(self):
        url = reverse('manager:search')
        self.assertContains(self.client.get(url, {'q': 'pack'}), reverse('manager:course_content', args=[self.course.id]))
        self.assertContains(self.client.get(url, {'q': 'SAM@'}), '?q=sam')
        self.assertContains(self.client.get(url, {'q': 'capture'}), reverse('manager:event_update', args=[self.event.id]))
        self.assertContains(self.client.get(url, {'q': '<b>zz'}), 'Nothing matches')

    def test_students_enrollments_messages_and_tickets(self):
        self.post('student_list', action='toggle_status', student_id=self.student.id)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)
        self.post('enrollment_list', action='toggle_active', enrollment_id=self.enrollment.id)
        self.enrollment.refresh_from_db()
        self.assertFalse(self.enrollment.is_active)
        self.post('enrollment_list', action='delete_enrollment', enrollment_id=self.enrollment.id)
        self.assertFalse(Enrollment.objects.exists())
        self.post('enrollment_list', action='create_enrollment', student_id=self.student.id, course_id=self.course.id)
        self.assertTrue(Enrollment.objects.get().is_active)

        self.assertContains(self.client.get(reverse('manager:contact_messages')), 'subject=Re:%20Fees%20%26%20dates')
        self.post('contact_messages', msg_id=self.contact.id, action='read')
        self.contact.refresh_from_db()
        self.assertTrue(self.contact.is_read)
        self.post('contact_messages', msg_id=self.contact.id, action='delete')
        self.assertFalse(ContactMessage.objects.exists())

        self.post('ticket_status_update', self.ticket.id, status='Resolved')
        self.ticket.refresh_from_db()
        self.assertIsNotNone(self.ticket.resolved_at)
        self.post('ticket_status_update', self.ticket.id, status='Open')
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.resolved_at)

        self.post('student_list', action='delete_student', student_id=self.student.id)
        self.assertFalse(User.objects.filter(username='sam').exists())

    def test_ticket_belongs_to_the_chosen_student(self):
        other = User.objects.create_user('zoe')
        self.post('ticket_list', user=other.id, subject='Refund', category='Billing', priority='High')
        self.assertEqual(SupportTicket.objects.get(subject='Refund').user, other)
        self.assertContains(self.post('ticket_list', subject='Nobody', category='Billing', priority='High'), 'not created')
        self.assertFalse(SupportTicket.objects.filter(subject='Nobody').exists())

    def test_chat_actions_only_work_as_a_post(self):
        for name, pk in (
            ('chat_toggle_pin_message', self.message.id), ('chat_toggle_announcement', self.message.id),
            ('chat_toggle_lock', self.room.id), ('chat_toggle_readonly', self.room.id),
            ('chat_report_resolve', self.report.id), ('chat_delete_message', self.message.id),
            ('chat_toggle_archive', self.room.id),
        ):
            self.assertEqual(self.client.get(reverse(f'manager:{name}', args=[pk])).status_code, 405, name)
            self.assertEqual(self.post(name, pk).status_code, 200, name)
        for name in ('chat_delete_all_from', 'chat_mute_user', 'chat_ban_user'):
            args = [self.room.id, self.student.id]
            self.assertEqual(self.client.get(reverse(f'manager:{name}', args=args)).status_code, 405, name)
            self.assertEqual(self.post(name, *args).status_code, 200, name)
        for row in (self.message, self.state, self.room, self.report):
            row.refresh_from_db()
        self.assertTrue(self.message.is_deleted and self.message.is_announcement)
        self.assertTrue(self.state.is_banned and self.state.is_muted)
        self.assertTrue(self.room.is_locked and self.room.read_only and self.room.is_archived)
        self.assertTrue(self.report.resolved)

    def test_moderation_page_lists_chat_messages(self):
        page = self.client.get(reverse('manager:chat_room_management', args=[self.room.id]))
        self.assertContains(page, 'hello all')
        self.assertNotContains(page, 'toast-enter"')

    def test_every_course_has_a_chat_to_manage(self):
        other = Course.objects.create(title='Quiet', slug='quiet', instructor='Asha', price=1, description='d')
        Enrollment.objects.create(user=self.student, course=other)
        link = reverse('manager:chat_open', args=[other.id])
        self.assertContains(self.client.get(reverse('manager:chat_management')), link)
        self.assertContains(self.client.get(reverse('manager:course_list')), link)
        page = self.client.get(link, follow=True)
        # The student never opened this chat, and can be blocked all the same
        self.assertContains(page, reverse('manager:chat_ban_user', args=[other.chat_room.id, self.student.id]))
        self.assertFalse(ChatParticipantState.objects.filter(room=other.chat_room).exists())

    def test_chat_numbers_for_each_course(self):
        zoe = User.objects.create_user('zoe')
        Enrollment.objects.create(user=zoe, course=self.course)
        ChatMessage.objects.create(room=self.room, user=zoe, content='hi')
        ChatMessage.objects.create(room=self.room, user=zoe, is_deleted=True)
        self.post('chat_ban_user', self.room.id, zoe.id)
        row = self.client.get(reverse('manager:chat_management')).context['courses'].get(id=self.course.id)
        self.assertEqual((row.total_messages, row.students, row.blocked, row.open_reports), (2, 2, 1, 1))

    def test_blocking_is_for_one_course_and_can_be_undone(self):
        self.post('chat_ban_user', self.room.id, self.student.id)
        self.assertFalse(self.room.can_access(self.student))
        other = CourseChatRoom.objects.create(course=Course.objects.create(
            title='Quiet', slug='quiet', instructor='Asha', price=1, description='d'))
        Enrollment.objects.create(user=self.student, course=other.course)
        self.assertTrue(other.can_access(self.student))
        self.assertContains(self.post('chat_ban_user', self.room.id, self.student.id), 'back in this chat')
        self.assertTrue(self.room.can_access(self.student))
        page = self.client.get(reverse('manager:chat_room_management', args=[self.room.id]))
        self.assertContains(page, 'Unblocked · @sam')

    def test_admins_cannot_be_blocked_or_muted(self):
        for name in ('chat_ban_user', 'chat_mute_user'):
            self.assertEqual(self.post(name, self.room.id, self.admin.id).status_code, 404)

    def test_deleting_all_messages_of_one_person(self):
        ChatMessage.objects.create(room=self.room, user=self.student, content='two')
        ChatMessage.objects.create(room=self.room, user=self.admin, content='keep me')
        self.assertContains(self.post('chat_delete_all_from', self.room.id, self.student.id), '2 messages from @sam deleted')
        self.assertEqual(ChatMessage.objects.get(is_deleted=False).content, 'keep me')
        self.assertFalse(ChatMessage.objects.filter(is_deleted=True).exclude(content='').exists())
        self.assertFalse(ChatReport.objects.filter(resolved=False).exists())  # Nothing left to look at

    def test_chat_actions_go_back_to_the_search_but_never_to_another_site(self):
        here = reverse('manager:chat_room_management', args=[self.room.id])
        for sent, expected in ((f'{here}?q=hello', f'{here}?q=hello'), ('https://evil.example/', here), ('//evil.example', here)):
            response = self.client.post(reverse('manager:chat_toggle_pin_message', args=[self.message.id]), {'next': sent})
            self.assertRedirects(response, expected)

    def test_students_cannot_use_chat_management(self):
        self.client.force_login(self.student)
        self.client.post(reverse('manager:chat_delete_message', args=[self.message.id]))
        self.client.post(reverse('manager:chat_ban_user', args=[self.room.id, self.student.id]))
        self.message.refresh_from_db()
        self.assertFalse(self.message.is_deleted or ChatParticipantState.objects.filter(is_banned=True).exists())

    def test_locked_room_takes_no_messages(self):
        self.assertTrue(self.room.is_open)
        self.post('chat_toggle_lock', self.room.id)
        self.room.refresh_from_db()
        self.assertFalse(self.room.is_open)

    def test_deleting_course_content(self):
        for name, row in (('resource_delete', self.resource), ('lesson_delete', self.lesson), ('module_delete', self.module),
                          ('live_class_delete', self.live), ('event_delete', self.event), ('course_delete', self.course)):
            self.assertEqual(self.client.get(reverse(f'manager:{name}', args=[row.pk])).status_code, 200)
            self.assertTrue(type(row).objects.filter(pk=row.pk).exists())  # Only asked so far
            self.assertEqual(self.post(name, row.pk).status_code, 200)
            self.assertFalse(type(row).objects.filter(pk=row.pk).exists())


class FormTests(DashboardTestCase):
    COURSE = {'title': 'New Course', 'instructor': 'Asha', 'price': '12000', 'difficulty': 'Beginner', 'description': 'd'}

    def test_empty_pages_open(self):
        for name in ('dashboard', 'course_list', 'event_list', 'live_class_list', 'student_list', 'enrollment_list',
                     'payment_list', 'settings_view', 'audit_trail', 'ticket_list', 'contact_messages',
                     'chat_management', 'chat_reports', 'search'):
            Course.objects.all().delete()
            self.assertEqual(self.client.get(reverse(f'manager:{name}')).status_code, 200, name)

    def test_course_gets_an_address_and_a_new_category(self):
        self.post('course_create', **self.COURSE, new_category='Cloud  Computing')
        self.post('course_create', **self.COURSE, new_category='cloud computing')
        first, second = Course.objects.filter(title='New Course').order_by('id')
        self.assertEqual((first.slug, second.slug), ('new-course', 'new-course-2'))
        self.assertEqual(first.category.name, 'Cloud Computing')
        self.assertEqual(first.category, second.category)
        # Saving it again without touching the address keeps the address
        self.post('course_update', first.id, **{**self.COURSE, 'title': 'Renamed'}, category=first.category_id)
        first.refresh_from_db()
        self.assertEqual((first.title, first.slug, first.category_id), ('Renamed', 'new-course', second.category_id))

    def test_course_prices(self):
        page = self.post('course_create', **self.COURSE, discount_price='13000')
        self.assertContains(page, 'must not be more than the price')
        self.assertContains(self.post('course_create', **{**self.COURSE, 'price': '-5'}), 'less than 0')
        self.assertContains(self.post('course_create', **{**self.COURSE, 'price': ''}), 'tick Free Course')
        self.post('course_create', **{**self.COURSE, 'price': ''}, is_free='on')
        self.assertEqual(Course.objects.get(title='New Course').current_price, 0)

    def test_event_time_is_indian_time(self):
        data = {'title': 'Talk', 'event_type': 'Webinar', 'instructor': 'Asha', 'description': 'd', 'date': '2099-01-10T18:00', 'is_active': 'on'}
        self.post('event_create', **data)
        event = Event.objects.get()
        self.assertEqual(event.date, datetime(2099, 1, 10, 12, 30, tzinfo=dt_timezone.utc))
        self.assertContains(self.client.get(reverse('manager:event_update', args=[event.id])), 'value="2099-01-10T18:00"')
        self.assertContains(self.client.get(reverse('manager:event_list')), '06:00 PM')
        self.assertContains(self.client.get(reverse('core:event_detail', args=[event.id])), '06:00 PM')
        self.assertContains(self.post('event_create', **{**data, 'date': ''}), 'Not saved yet')

    def test_building_a_course(self):
        course = Course.objects.create(title='C', slug='c', instructor='A', price=0, difficulty='Beginner', description='d')
        self.assertContains(self.client.get(reverse('manager:lesson_create', args=[course.id]), follow=True), 'Create a module first')
        self.post('module_create', course.id, title='Start', order=1)
        module = course.modules.get()
        lesson = {'module': module.id, 'title': 'One', 'duration': '2:00', 'order': 1, 'is_published': 'on'}
        self.assertContains(self.post('lesson_create', course.id, **lesson, video_url='https://example.com/x'), 'Invalid YouTube URL')
        self.post('lesson_create', course.id, **lesson, video_url=VIDEO)
        lesson = module.lessons.get()
        self.assertEqual(self.client.get(reverse('manager:lesson_create', args=[course.id])).context['form'].initial, {'module': module, 'order': 2})
        self.assertContains(self.post('resource_create', lesson.id, title='Notes'), 'Add a file or external URL')
        self.post('resource_create', lesson.id, title='Notes', external_url='https://example.com')
        self.assertEqual(lesson.resources.count(), 1)

    def test_settings(self):
        self.assertContains(self.post('settings_view', site_name='T', contact_email='nope'), 'Not saved yet')
        self.post('settings_view', site_name='Tapeflicker', contact_email='help@example.com', maintenance_mode='on')
        self.assertEqual(self.client.get(reverse('core:home')).status_code, 200)  # Staff still see the site
        self.client.logout()
        closed = self.client.get(reverse('core:home'))
        self.assertContains(closed, 'help@example.com', status_code=503)
        self.assertEqual(self.client.get(reverse('accounts:login')).status_code, 200)
        SiteSetting.objects.update(maintenance_mode=False)
        self.assertContains(self.client.get(reverse('core:contact')), 'mailto:help@example.com')

    def test_admin_without_a_profile_can_save_their_name(self):
        self.client.post(reverse('dashboard:settings'), {'first_name': 'Asha', 'avatar_url': '/static/images/avatars/avatar_1.png'})
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.first_name, 'Asha')
