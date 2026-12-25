import time
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from courses.models import Category, Course, Enrollment
from tapeflicker_proj.asgi import application

from .models import ChatMessage, ChatParticipantState, CourseChatRoom


class ChatSocketTests(TransactionTestCase):
    def setUp(self):
        category = Category.objects.create(name='Test', slug='test')
        self.course = Course.objects.create(
            title='Test', slug='test', category=category, instructor='Test', price=0, is_free=True
        )
        CourseChatRoom.objects.create(course=self.course)
        self.user = User.objects.create_user('sam', password='password')

    def socket(self, user=None, origin='http://testserver'):
        headers = [(b'origin', origin.encode())]
        if user:
            client = Client()
            client.force_login(user)
            cookie = client.cookies[settings.SESSION_COOKIE_NAME].value
            headers.append((b'cookie', f'{settings.SESSION_COOKIE_NAME}={cookie}'.encode()))
        return WebsocketCommunicator(
            application, f'/ws/chat/course/{self.course.id}/', headers=headers
        )

    def can_connect(self, socket):
        async def run():
            connected, _ = await socket.connect()
            if connected:
                await socket.disconnect()
            return connected
        return async_to_sync(run)()

    def test_enrolled_user_can_send_message(self):
        Enrollment.objects.create(user=self.user, course=self.course, is_active=True)
        socket = self.socket(self.user)

        async def run():
            connected, _ = await socket.connect()
            self.assertTrue(connected)
            await socket.send_json_to({'event': 'send_message', 'content': 'hello'})
            data = await socket.receive_json_from()
            while data['event'] == 'presence':
                data = await socket.receive_json_from()
            await socket.disconnect()
            return data

        data = async_to_sync(run)()
        self.assertEqual(data['event'], 'message_created')
        self.assertEqual(data['message']['content'], 'hello')
        self.assertEqual(ChatMessage.objects.get().user, self.user)

    def test_outsiders_cannot_connect(self):
        self.assertFalse(self.can_connect(self.socket()))
        self.assertFalse(self.can_connect(self.socket(self.user)))

    def test_other_sites_cannot_connect(self):
        Enrollment.objects.create(user=self.user, course=self.course, is_active=True)
        # The validator copies ALLOWED_HOSTS at import, so override its copy.
        validator = application.application_mapping['websocket']
        with patch.object(validator, 'allowed_origins', ['testserver']):
            self.assertTrue(self.can_connect(self.socket(self.user)))
            self.assertFalse(self.can_connect(self.socket(self.user, origin='http://evil.example')))

    def test_course_page_links_to_the_chat_for_enrolled_students(self):
        client = Client()
        page, chat = f'/courses/{self.course.id}/', f'/chat/course/{self.course.id}/'
        self.assertNotContains(client.get(page), chat)
        client.force_login(self.user)
        self.assertNotContains(client.get(page), chat)
        Enrollment.objects.create(user=self.user, course=self.course)
        self.assertContains(client.get(page), chat)
        self.assertEqual(client.get(chat).status_code, 200)
        # An archived room can't be opened, so there is no button for it
        CourseChatRoom.objects.update(is_archived=True)
        self.assertNotContains(client.get(page), chat)


class ChatPageTests(TestCase):
    """The chat page works with ordinary requests, so it needs no live socket."""

    def setUp(self):
        category = Category.objects.create(name='Test', slug='test')
        self.course = Course.objects.create(
            title='Test', slug='test', category=category, instructor='Test', price=0, is_free=True
        )
        self.room = CourseChatRoom.objects.create(course=self.course)
        self.url = f'/chat/course/{self.course.id}/'
        self.sam = self.student('sam')
        self.ria = self.student('ria')

    def student(self, name, enrolled=True):
        user = User.objects.create_user(name, password='password')
        if enrolled:
            Enrollment.objects.create(user=user, course=self.course, is_active=True)
        client = Client()
        client.force_login(user)
        client.user = user
        return client

    def send(self, client, content='hello', **extra):
        return client.post(self.url + 'send/', {'content': content, **extra})

    def new(self, client, after):
        return client.get(self.url + 'new/', {'after': after.isoformat()})

    def test_a_message_reaches_the_other_student(self):
        start = timezone.now()
        sent = self.send(self.sam)
        self.assertEqual(sent.status_code, 200)
        data = self.new(self.ria, start).json()
        self.assertEqual([m['content'] for m in data['messages']], ['hello'])
        self.assertEqual(data['messages'][0]['username'], 'sam')

    def test_edits_reactions_and_deletes_reach_the_other_student(self):
        message = self.send(self.sam).json()['message']['id']
        for action, fields in (('edit', {'content': 'changed'}), ('react', {'emoji': '🔥'})):
            self.assertEqual(self.sam.post(f'{self.url}{message}/{action}/', fields).status_code, 200)
        shown = self.new(self.ria, timezone.now()).json()['messages'][0]
        self.assertEqual((shown['content'], shown['is_edited'], shown['reactions']), ('changed', True, {'🔥': 1}))
        self.sam.post(f'{self.url}{message}/react/', {'emoji': '🔥'})
        self.assertEqual(self.new(self.ria, timezone.now()).json()['messages'][0]['reactions'], {})
        self.sam.post(f'{self.url}{message}/delete/')
        shown = self.new(self.ria, timezone.now()).json()['messages'][0]
        self.assertEqual((shown['content'], shown['is_deleted']), ('', True))

    def test_only_the_writer_or_staff_can_change_a_message(self):
        message = self.send(self.sam).json()['message']['id']
        for action in ('edit', 'delete'):
            self.assertEqual(self.ria.post(f'{self.url}{message}/{action}/', {'content': 'x'}).status_code, 400)
        self.assertEqual(ChatMessage.objects.get().content, 'hello')
        staff = self.student('boss', enrolled=False)
        User.objects.filter(username='boss').update(is_staff=True)
        self.assertEqual(staff.post(f'{self.url}{message}/delete/').status_code, 200)

    def test_outsiders_can_do_nothing(self):
        message = self.send(self.sam).json()['message']['id']
        for client in (Client(), self.student('eve', enrolled=False)):
            self.assertEqual(self.new(client, timezone.now()).status_code, 403)
            self.assertEqual(self.send(client).status_code, 403)
            self.assertEqual(client.post(f'{self.url}{message}/delete/').status_code, 403)
        self.assertEqual(ChatMessage.objects.filter(is_deleted=False).count(), 1)

    def test_closed_rooms_and_blocked_people_cannot_post(self):
        self.sam.get(self.url)
        ChatParticipantState.objects.filter(user=self.sam.user).update(is_banned=True)
        self.assertEqual(self.send(self.sam).status_code, 403)
        CourseChatRoom.objects.update(read_only=True)
        self.assertEqual(self.send(self.ria).status_code, 400)
        self.assertFalse(ChatMessage.objects.exists())
        staff = self.student('boss', enrolled=False)
        User.objects.filter(username='boss').update(is_staff=True)
        self.assertEqual(self.send(staff).status_code, 200)  # Only admins can write
        CourseChatRoom.objects.update(is_locked=True)
        self.assertEqual(self.send(staff).status_code, 400)

    def test_a_blocked_person_sees_nothing(self):
        message = self.send(self.ria, 'private').json()['message']['id']
        self.sam.get(self.url)
        ChatParticipantState.objects.filter(user=self.sam.user).update(is_banned=True)
        page = self.sam.get(self.url)
        self.assertContains(page, 'You are blocked from this chat', status_code=403)
        self.assertNotContains(page, 'private', status_code=403)
        self.assertEqual(self.new(self.sam, timezone.now()).status_code, 403)
        self.assertEqual(self.sam.post(f'/chat/report/{message}/', {'reason': 'x'}).status_code, 403)
        self.assertNotContains(self.sam.get('/chat/'), self.url)
        self.assertEqual(self.new(self.ria, timezone.now()).json()['online'], [])

    def test_open_pages_learn_why_they_cannot_write(self):
        self.ria.get(self.url)
        closed = lambda: self.new(self.ria, timezone.now()).json()['closed']
        self.assertEqual(closed(), '')
        state = ChatParticipantState.objects.filter(user=self.ria.user)
        state.update(muted_until=timezone.now() + timezone.timedelta(hours=1))
        self.assertIn('muted until', closed())
        self.assertEqual(self.send(self.ria).status_code, 400)
        state.update(muted_until=timezone.now() - timezone.timedelta(hours=1))
        self.assertEqual(closed(), '')
        CourseChatRoom.objects.update(is_locked=True)
        self.assertIn('closed', closed())

    def test_deleting_a_message_removes_its_file(self):
        with TemporaryDirectory() as folder, self.settings(PRIVATE_MEDIA_ROOT=folder):
            sent = self.send(self.sam, file=SimpleUploadedFile('a.pdf', b'%PDF')).json()['message']
            msg = ChatMessage.objects.get()
            storage, name = msg.attachment.storage, msg.attachment.name
            self.assertTrue(storage.exists(name))
            self.sam.post(f"{self.url}{sent['id']}/delete/")
            self.assertFalse(storage.exists(name))
        self.assertEqual(self.new(self.ria, timezone.now()).json()['messages'][0]['attachment'], '')

    def test_empty_long_and_too_many_messages_are_refused(self):
        self.assertEqual(self.send(self.sam, '  ').status_code, 400)
        self.assertEqual(self.send(self.sam, 'x' * 5000).status_code, 400)
        codes = [self.send(self.sam, str(i)).status_code for i in range(9)]
        self.assertEqual(codes, [200] * 8 + [400])

    def test_bad_requests_do_not_crash(self):
        for after in ('', 'nonsense', '2026-99-99T00:00:00Z', '2026-01-01T00:00:00'):
            self.assertEqual(self.sam.get(self.url + 'new/', {'after': after}).status_code, 400)
        self.assertEqual(self.sam.post(self.url + '999/delete/').status_code, 400)
        self.assertEqual(self.sam.post(self.url + '1/other/').status_code, 404)
        self.assertEqual(self.send(self.sam, reply_to='abc').status_code, 200)

    def test_unsafe_files_are_refused(self):
        page = SimpleUploadedFile('page.html', b'<script></script>')
        self.assertEqual(self.sam.post(self.url + 'send/', {'file': page}).status_code, 400)
        self.assertFalse(ChatMessage.objects.exists())

    def test_page_opens_with_the_newest_messages_and_no_channels(self):
        for i in range(155):
            ChatMessage.objects.create(room=self.room, user=self.sam.user, content=f'm{i}', is_deleted=i == 154)
        response = self.ria.get(self.url)
        shown = [m['content'] for m in response.context['chat_data']['messages']]
        self.assertEqual((len(shown), shown[0], shown[-1]), (150, 'm4', 'm153'))
        self.assertNotContains(response, 'Channels')


class ChatFileTests(TestCase):
    PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 20

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        settings_ = override_settings(PRIVATE_MEDIA_ROOT=folder.name + '/private', MEDIA_ROOT=folder.name + '/media')
        settings_.enable()
        self.addCleanup(settings_.disable)
        category = Category.objects.create(name='Test', slug='test')
        self.course = Course.objects.create(title='Test', slug='test', category=category, instructor='T', price=0, is_free=True)
        self.room = CourseChatRoom.objects.create(course=self.course)
        self.sam, self.eve = self.person('sam', enrolled=True), self.person('eve')

    def person(self, name, enrolled=False, **extra):
        client = Client()
        client.user = User.objects.create_user(name, **extra)
        client.force_login(client.user)
        if enrolled:
            Enrollment.objects.create(user=client.user, course=self.course)
        return client

    def send(self, name, data):
        return self.sam.post(f'/chat/course/{self.course.id}/send/', {'file': SimpleUploadedFile(name, data)})

    def test_only_real_files_are_accepted(self):
        good = {'a.png': self.PNG, 'a.JPG': b'\xff\xd8\xff\xe0', 'a.gif': b'GIF89a', 'a.webp': b'RIFF0000WEBPVP8',
                'a.pdf': b'%PDF-1.7', 'a.zip': b'PK\x03\x04'}
        for name, data in good.items():
            self.assertEqual(self.send(name, data).status_code, 200, name)
            ChatMessage.objects.all().delete()  # Stay under the limit on messages
        bad = {'a.pdf': b'MZ\x90\x00', 'a.png': b'<html><script>', 'a.webp': b'RIFF0000WAVE', 'a.zip': b'MZ', 'a.exe': b'MZ',
               'a.svg': b'<svg/>', 'a.html': b'<p>', 'noending': self.PNG}
        for name, data in bad.items():
            self.assertEqual(self.send(name, data).status_code, 400, name)
        self.assertFalse(ChatMessage.objects.exists())

    def test_only_people_in_the_chat_can_open_a_file(self):
        link = self.send('notes.png', self.PNG).json()['message']['attachment']
        response = self.sam.get(link)
        self.assertEqual(b''.join(response.streaming_content), self.PNG)
        self.assertIn('notes.png', response['Content-Disposition'])
        for_staff = self.person('boss', is_staff=True).get(link)
        self.assertEqual(for_staff.status_code, 200)
        for_staff.close()
        self.assertEqual(self.eve.get(link).status_code, 404)
        self.assertRedirects(Client().get(link), f'/accounts/login/?next={link}')
        self.assertEqual(Client().get('/media/' + ChatMessage.objects.get().attachment.name).status_code, 404)
        ChatParticipantState.objects.create(room=self.room, user=self.sam.user, is_banned=True)
        self.assertEqual(self.sam.get(link).status_code, 404)

    def test_old_files_open_for_the_chat_but_not_from_their_old_address(self):
        old = FileSystemStorage(settings.MEDIA_ROOT).save('chat_attachments/old.png', ContentFile(self.PNG))
        msg = ChatMessage.objects.create(room=self.room, user=self.sam.user, attachment=old)
        self.assertEqual(b''.join(self.sam.get(msg.attachment_link).streaming_content), self.PNG)
        for address in (old, 'x/../' + old, '/' + old):
            self.assertEqual(self.sam.get('/media/' + address).status_code, 404)

    def test_a_missing_file_does_not_crash(self):
        msg = ChatMessage.objects.create(room=self.room, user=self.sam.user, attachment='chat_files/gone.png')
        self.assertEqual(self.sam.get(msg.attachment_link).status_code, 404)

    @override_settings(CLOUDINARY_CLOUD_NAME='cloud', CLOUDINARY_API_KEY='key', CLOUDINARY_API_SECRET='secret')
    def test_cloudinary_keeps_files_private(self):
        import cloudinary
        from config import storage as files
        before = dict(cloudinary.config().__dict__)
        self.addCleanup(lambda: (cloudinary.config().__dict__.clear(), cloudinary.config().__dict__.update(before)))
        with patch.object(files, '_cloudinary_configured', False), \
                patch.object(files.cloudinary.uploader, 'upload') as upload, \
                patch.object(files.cloudinary.uploader, 'destroy') as destroy:
            storage = files.PrivateCloudinaryStorage()
            for name, public_id, kind in (('chat_files/a.jpeg', 'chat_files/a', 'image'), ('chat_files/b.zip', 'chat_files/b.zip', 'raw')):
                self.assertEqual(storage.save(name, ContentFile(b'x')), name)
                self.assertEqual(upload.call_args.kwargs['type'], 'authenticated')
                self.assertEqual((upload.call_args.kwargs['public_id'], upload.call_args.kwargs['resource_type']), (public_id, kind))
                link = urlsplit(storage.url(name))
                query = parse_qs(link.query)
                self.assertEqual(link.path, f'/v1_1/cloud/{kind}/download')
                self.assertEqual((query['public_id'], query['type']), ([public_id], ['authenticated']))
                self.assertIn('signature', query)
                self.assertLessEqual(int(query['expires_at'][0]), time.time() + 300)
                storage.delete(name)
                destroy.assert_called_with(public_id, resource_type=kind, type='authenticated')
            with patch.object(ChatMessage._meta.get_field('attachment'), 'storage', storage):
                msg = ChatMessage.objects.create(room=self.room, user=self.sam.user, attachment='chat_files/a.jpeg')
                self.assertTrue(self.sam.get(msg.attachment_link)['Location'].startswith('https://api.cloudinary.com/'))
                self.assertEqual(self.eve.get(msg.attachment_link).status_code, 404)
                upload.side_effect = RuntimeError('refused')
                with self.assertLogs('chat.services', 'ERROR'):
                    self.assertEqual(self.send('a.png', self.PNG).status_code, 400)
