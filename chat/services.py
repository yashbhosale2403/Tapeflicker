"""Chat rules shared by the web page (plain requests) and the live socket."""
import logging
import os
import re

from django.db import models
from django.utils import timezone

from .models import ChatMessage, ChatModerationLog, ChatParticipantState, ChatReaction, ChatReport
from .utils import can_moderate_chat

logger = logging.getLogger(__name__)

MAX_LENGTH = 4000
FLOOD_LIMIT = 8  # messages from one person in FLOOD_SECONDS
FLOOD_SECONDS = 10
REACTIONS = ('👍', '🔥', '✅')


class ChatError(Exception):
    """The action isn't allowed; the text is safe to show to the person."""


def message_queryset(room):
    return room.messages.select_related('user__profile').prefetch_related('reactions')


def count_reactions(msg):
    counts = {}
    for reaction in msg.reactions.all():
        counts[reaction.emoji] = counts.get(reaction.emoji, 0) + 1
    return dict(sorted(counts.items()))


def serialize_message(msg):
    return {
        "id": msg.id,
        "user_id": msg.user_id,
        "username": msg.user.get_full_name() or msg.user.username,
        "avatar": msg.user.profile.get_avatar_url() if hasattr(msg.user, "profile") else "",
        "content": msg.content,
        "attachment": msg.attachment_link,
        "attachment_name": msg.attachment_name,
        "created_at": msg.created_at.isoformat(),
        "updated_at": msg.updated_at.isoformat(),
        "is_edited": msg.is_edited,
        "is_deleted": msg.is_deleted,
        "reply_to": msg.reply_to_id,
        "is_pinned": msg.is_pinned,
        "is_announcement": msg.is_announcement,
        "reactions": count_reactions(msg),
    }


def why_cannot_post(room, user):
    """The reason this person can't write here right now, or '' if they can."""
    state = ChatParticipantState.objects.filter(room=room, user=user).first()
    if state and state.is_banned:
        return "You have been blocked from this chat."
    if state and state.is_muted:
        until = timezone.localtime(state.muted_until).strftime("%d %b, %I:%M %p")
        return f"You are muted until {until}. You can still read the chat."
    if room.is_locked or room.is_archived:
        return "This chat is closed for new messages."
    if room.read_only and not can_moderate_chat(user):
        return "Only admins can write in this chat right now."
    return ""


def check_can_post(room, user):
    room.refresh_from_db()  # Staff may have closed it since the page was opened
    reason = why_cannot_post(room, user)
    if reason:
        raise ChatError(reason)


def log_action(room, actor, action, target_user=None, message=None, details=""):
    ChatModerationLog.objects.create(
        room=room, actor=actor, action=action, target_user=target_user, message=message, details=details)


def _clean(content):
    content = str(content or "").strip()
    if len(content) > MAX_LENGTH:
        raise ChatError(f"That message is too long. The limit is {MAX_LENGTH} characters.")
    return content


def _find(room, message_id):
    try:
        return room.messages.filter(id=int(message_id), is_deleted=False).first()
    except (TypeError, ValueError):
        return None


def _find_own(room, user, message_id):
    msg = _find(room, message_id)
    if not msg:
        raise ChatError("That message no longer exists.")
    if msg.user_id != user.id and not can_moderate_chat(user):
        raise ChatError("You can only change your own messages.")
    return msg


# How a real file of each kind begins. The name alone says nothing about what is inside.
FILE_STARTS = {
    '.png': (b'\x89PNG\r\n\x1a\n',),
    '.jpg': (b'\xff\xd8\xff',),
    '.jpeg': (b'\xff\xd8\xff',),
    '.gif': (b'GIF87a', b'GIF89a'),
    '.webp': (b'RIFF',),
    '.pdf': (b'%PDF',),
    '.zip': (b'PK\x03\x04', b'PK\x05\x06'),
}
MAX_FILE_MB = 12


def check_file(uploaded):
    ending = os.path.splitext(uploaded.name)[1].lower()
    if ending not in FILE_STARTS:
        raise ChatError("That file type isn't allowed. Use an image, PDF or ZIP.")
    if uploaded.size > MAX_FILE_MB * 1024 * 1024:
        raise ChatError(f"That file is too large. The limit is {MAX_FILE_MB} MB.")
    uploaded.seek(0)
    start = uploaded.read(12)
    uploaded.seek(0)
    if not start.startswith(FILE_STARTS[ending]) or (ending == '.webp' and start[8:] != b'WEBP'):
        raise ChatError(f"That isn't a real {ending[1:].upper()} file. Use an image, PDF or ZIP.")


def create_message(room, user, content, reply_to=None, attachment=None):
    check_can_post(room, user)
    content = _clean(content)
    if not content and not attachment:
        raise ChatError("Write a message first.")
    since = timezone.now() - timezone.timedelta(seconds=FLOOD_SECONDS)
    if room.messages.filter(user=user, created_at__gte=since).count() >= FLOOD_LIMIT:
        raise ChatError("You are sending messages too quickly. Please slow down.")
    msg = ChatMessage(room=room, user=user, content=content, reply_to=_find(room, reply_to))
    if attachment:
        check_file(attachment)
        msg.attachment_name = attachment.name[:255]
        try:
            msg.attachment.save(attachment.name, attachment, save=False)
        except Exception:
            logger.exception("Could not store a chat file")
            raise ChatError("Your file couldn't be sent. Please try again or use another file.")
    msg.save()
    usernames = set(re.findall(r'@([A-Za-z0-9_.-]+)', content))
    if usernames:
        msg.mentions.add(*room.course.enrollments.filter(
            user__username__in=usernames).values_list('user_id', flat=True))
    ChatParticipantState.objects.filter(room=room).exclude(user=user).update(
        unread_count=models.F('unread_count') + 1)
    return msg


def edit_message(room, user, message_id, content):
    check_can_post(room, user)
    msg = _find_own(room, user, message_id)
    content = _clean(content)
    if not content and not msg.attachment:
        raise ChatError("A message can't be empty.")
    msg.content = content
    msg.is_edited = True
    msg.save(update_fields=["content", "is_edited", "updated_at"])
    return msg


def _erase(msg):
    """Empties a message and removes its file. The empty row stays, so open pages know to drop it."""
    if msg.attachment:
        msg.attachment.delete(save=False)
    msg.attachment = None
    msg.attachment_name = ""
    msg.content = ""
    msg.is_deleted = True
    msg.is_pinned = False
    msg.save(update_fields=["attachment", "attachment_name", "content", "is_deleted", "is_pinned", "updated_at"])
    ChatReport.objects.filter(message=msg).update(resolved=True)


def delete_message(room, user, message_id):
    msg = _find_own(room, user, message_id)
    _erase(msg)
    if msg.user_id != user.id:
        log_action(room, user, "Deleted a message", target_user=msg.user, message=msg)
    return msg


def delete_all_from(room, actor, person):
    messages = list(room.messages.filter(user=person, is_deleted=False))
    for msg in messages:
        _erase(msg)
    if messages:
        log_action(room, actor, f"Deleted all messages ({len(messages)})", target_user=person)
    return len(messages)


def set_blocked(room, actor, person, blocked):
    ChatParticipantState.objects.update_or_create(room=room, user=person, defaults={"is_banned": blocked})
    log_action(room, actor, "Blocked" if blocked else "Unblocked", target_user=person)


def set_muted_until(room, actor, person, until):
    ChatParticipantState.objects.update_or_create(room=room, user=person, defaults={"muted_until": until})
    log_action(room, actor, "Muted" if until else "Unmuted", target_user=person)


def react(room, user, message_id, emoji):
    check_can_post(room, user)
    msg = _find(room, message_id)
    if not msg:
        raise ChatError("That message no longer exists.")
    if emoji not in REACTIONS:
        raise ChatError("That reaction isn't available.")
    reaction, created = ChatReaction.objects.get_or_create(message=msg, user=user, emoji=emoji)
    if not created:
        reaction.delete()
    msg.save(update_fields=["updated_at"])  # So open pages pick up the change
    return msg
