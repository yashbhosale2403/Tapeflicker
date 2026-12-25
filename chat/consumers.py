import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from . import services
from .models import CourseChatRoom, ChatParticipantState


class CourseChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.message_timestamps = []
        self.user = self.scope["user"]
        self.course_id = self.scope["url_route"]["kwargs"]["course_id"]
        self.room_key = f"course_chat_{self.course_id}"
        self.room = await self.get_room()
        if not self.room or not await self.has_access():
            await self.close(code=4003)
            return
        await self.channel_layer.group_add(self.room_key, self.channel_name)
        await self.accept()
        await self.mark_online(True)
        await self.channel_layer.group_send(self.room_key, {
            "type": "presence.event",
            "user_id": self.user.id,
            "username": self.user.username,
            "online": True,
        })

    async def disconnect(self, close_code):
        if getattr(self, "room", None):
            await self.channel_layer.group_discard(self.room_key, self.channel_name)
            await self.mark_online(False)
            await self.channel_layer.group_send(self.room_key, {
                "type": "presence.event",
                "user_id": self.user.id,
                "username": self.user.username,
                "online": False,
            })

    async def receive(self, text_data=None, bytes_data=None):
        import time
        now = time.time()
        self.message_timestamps = [t for t in self.message_timestamps if now - t < 5.0]
        if len(self.message_timestamps) >= 10:
            await self.send(text_data=json.dumps({
                "event": "flood_warning",
                "message": "You are sending messages too quickly. Please slow down."
            }))
            return
        self.message_timestamps.append(now)

        payload = json.loads(text_data or "{}")
        event = payload.get("event")

        if event == "typing":
            await self.channel_layer.group_send(self.room_key, {
                "type": "typing.event",
                "user_id": self.user.id,
                "username": self.user.username,
                "is_typing": bool(payload.get("is_typing")),
            })
            return

        if event == "send_message":
            message = await self.create_message(payload)
            if not message:
                return
            await self.channel_layer.group_send(self.room_key, {
                "type": "message.created",
                "message": message,
            })
            return

        if event == "edit_message":
            updated = await self.edit_message(payload)
            if updated:
                await self.channel_layer.group_send(self.room_key, {
                    "type": "message.updated",
                    "message": updated,
                })
            return

        if event == "delete_message":
            deleted = await self.delete_message(payload)
            if deleted:
                await self.channel_layer.group_send(self.room_key, {
                    "type": "message.deleted",
                    "message_id": deleted,
                })
            return

        if event == "react":
            reaction = await self.react(payload)
            if reaction:
                await self.channel_layer.group_send(self.room_key, {
                    "type": "reaction.updated",
                    "payload": reaction,
                })
            return

    async def message_created(self, event):
        await self.send(text_data=json.dumps({"event": "message_created", **event}))

    async def message_updated(self, event):
        await self.send(text_data=json.dumps({"event": "message_updated", **event}))

    async def message_deleted(self, event):
        await self.send(text_data=json.dumps({"event": "message_deleted", **event}))

    async def typing_event(self, event):
        await self.send(text_data=json.dumps({"event": "typing", **event}))

    async def presence_event(self, event):
        await self.send(text_data=json.dumps({"event": "presence", **event}))

    async def reaction_updated(self, event):
        await self.send(text_data=json.dumps({"event": "reaction_updated", **event}))

    @database_sync_to_async
    def get_room(self):
        return CourseChatRoom.objects.filter(course_id=self.course_id).first()

    @database_sync_to_async
    def has_access(self):
        return self.room and self.room.can_access(self.user) and not self.room.is_archived

    @database_sync_to_async
    def mark_online(self, is_online):
        if not self.user.is_authenticated:
            return
        state, _ = ChatParticipantState.objects.get_or_create(room=self.room, user=self.user)
        state.last_read_at = timezone.now()
        state.save(update_fields=["last_read_at", "updated_at"])

    # Someone who may not do this gets None back, and nothing is sent out.
    @database_sync_to_async
    def create_message(self, payload):
        try:
            msg = services.create_message(self.room, self.user, payload.get("content"), payload.get("reply_to"))
        except services.ChatError:
            return None
        return services.serialize_message(msg)

    @database_sync_to_async
    def edit_message(self, payload):
        try:
            msg = services.edit_message(self.room, self.user, payload.get("message_id"), payload.get("content"))
        except services.ChatError:
            return None
        return services.serialize_message(msg)

    @database_sync_to_async
    def delete_message(self, payload):
        try:
            return services.delete_message(self.room, self.user, payload.get("message_id")).id
        except services.ChatError:
            return None

    @database_sync_to_async
    def react(self, payload):
        try:
            msg = services.react(self.room, self.user, payload.get("message_id"), payload.get("emoji"))
        except services.ChatError:
            return None
        return {"message_id": msg.id, "reactions": services.count_reactions(msg)}
