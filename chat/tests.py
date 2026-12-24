from unittest.mock import patch

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TransactionTestCase

from courses.models import Category, Course, Enrollment
from tapeflicker_proj.asgi import application

from .models import ChatMessage, CourseChatRoom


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
