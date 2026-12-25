from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.cache import never_cache
from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from courses.models import Course, Enrollment
from . import services
from .models import CourseChatRoom, ChatMessage, ChatParticipantState, ChatReport
from .utils import can_moderate_chat


PAGE_SIZE = 150
ONLINE_MINUTES = 5


def _ensure_room(course):
    room, _ = CourseChatRoom.objects.get_or_create(course=course, defaults={"title": f"{course.title} Community"})
    return room


def _is_enrolled(user, course):
    if user.is_authenticated and (user.is_staff or user.is_superuser):
        return True
    return Enrollment.objects.filter(user=user, course=course, is_active=True).exists()


@login_required(login_url='accounts:login')
def chat_hub(request):
    enrollments = Enrollment.objects.filter(user=request.user, is_active=True).select_related("course")
    rooms = []
    for enrollment in enrollments:
        room = _ensure_room(enrollment.course)
        if not room.is_archived and room.can_access(request.user):
            rooms.append(room)
    return render(request, "chat/hub.html", {"rooms": rooms})


@login_required(login_url='accounts:login')
def course_chat_room(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    if not _is_enrolled(request.user, course):
        return redirect(f"/courses/{course.id}/?locked=1")
    room = _ensure_room(course)
    if room.is_archived:
        return redirect("chat:hub")
    if not room.can_access(request.user):
        return render(request, "chat/blocked.html", {"course": course}, status=403)
    state, _ = ChatParticipantState.objects.get_or_create(room=room, user=request.user)
    state.last_read_at = timezone.now()
    state.unread_count = 0
    state.save(update_fields=["last_read_at", "unread_count", "updated_at"])
    now = timezone.now()
    latest = services.message_queryset(room).filter(is_deleted=False).order_by("-created_at")[:PAGE_SIZE]
    pinned = room.messages.filter(is_pinned=True, is_deleted=False).order_by("-created_at")[:20]
    return render(request, "chat/room.html", {
        "course": course,
        "room": room,
        "chat_data": {
            "messages": [services.serialize_message(m) for m in reversed(latest)],
            "cursor": now.isoformat(),
            "online": _online_names(room),
            "closed": services.why_cannot_post(room, request.user),
        },
        "can_moderate": can_moderate_chat(request.user),
        "pinned_messages": pinned,
        "state": state,
    })


def _online_names(room):
    since = timezone.now() - timezone.timedelta(minutes=ONLINE_MINUTES)
    people = room.participants.filter(last_read_at__gte=since, is_banned=False).select_related("user").order_by("user__username")
    return [p.user.get_full_name() or p.user.username for p in people[:50]]


def _open_room(request, course_id):
    """The room, or None if this person can't use it. For requests made by the chat page."""
    room = CourseChatRoom.objects.select_related("course").filter(course_id=course_id, is_archived=False).first()
    return room if room and room.can_access(request.user) else None


def _forbidden():
    return JsonResponse({"status": "forbidden", "message": "You can't use this chat any more. Please ask the Tapeflicker team."}, status=403)


def _message_reply(action, *args, **kwargs):
    try:
        msg = action(*args, **kwargs)
    except services.ChatError as error:
        return JsonResponse({"status": "error", "message": str(error)}, status=400)
    msg = services.message_queryset(msg.room).get(id=msg.id)
    return JsonResponse({"status": "success", "message": services.serialize_message(msg)})


@require_GET
@never_cache
def new_messages(request, course_id):
    """Everything that was written, edited, deleted or reacted to since `after`."""
    room = _open_room(request, course_id)
    if not room:
        return _forbidden()
    try:
        after = parse_datetime(request.GET.get("after", ""))
    except ValueError:
        after = None
    if not after or timezone.is_naive(after):
        return JsonResponse({"status": "error", "message": "Please reload the page."}, status=400)
    now = timezone.now()
    # Look back a little further, so a message saved at the same moment isn't missed.
    # The page ignores what it already shows.
    changed = list(services.message_queryset(room).filter(
        updated_at__gte=after - timezone.timedelta(seconds=5)).order_by("updated_at")[:PAGE_SIZE])
    cursor = changed[-1].updated_at if len(changed) == PAGE_SIZE else now

    # Shows as online, without writing to the database on every request
    seen = ChatParticipantState.objects.filter(room=room, user=request.user)
    seen.filter(Q(last_read_at=None) | Q(last_read_at__lt=now - timezone.timedelta(minutes=1))).update(
        updated_at=now, last_read_at=now, unread_count=0)
    return JsonResponse({
        "status": "success",
        "messages": [services.serialize_message(m) for m in changed],
        "cursor": cursor.isoformat(),
        "online": _online_names(room),
        "closed": services.why_cannot_post(room, request.user),
    })


@require_POST
def send_message(request, course_id):
    room = _open_room(request, course_id)
    if not room:
        return _forbidden()
    return _message_reply(services.create_message, room, request.user, request.POST.get("content"),
                          reply_to=request.POST.get("reply_to"), attachment=request.FILES.get("file"))


@require_POST
def change_message(request, course_id, message_id, action):
    room = _open_room(request, course_id)
    if not room:
        return _forbidden()
    if action == "edit":
        return _message_reply(services.edit_message, room, request.user, message_id, request.POST.get("content"))
    if action == "delete":
        return _message_reply(services.delete_message, room, request.user, message_id)
    if action == "react":
        return _message_reply(services.react, room, request.user, message_id, request.POST.get("emoji"))
    raise Http404


@login_required(login_url='accounts:login')
@require_GET
@never_cache
def attachment(request, message_id):
    """Opens a chat file, for people who can use that chat."""
    msg = get_object_or_404(ChatMessage.objects.select_related("room__course"), id=message_id, is_deleted=False)
    if not msg.attachment or not msg.room.can_access(request.user):
        raise Http404
    try:
        path = msg.attachment.path
    except NotImplementedError:  # Kept on Cloudinary: go to a link that soon stops working
        return redirect(msg.attachment.url)
    try:
        return FileResponse(open(path, "rb"), filename=msg.attachment_name)
    except FileNotFoundError:
        raise Http404


@login_required(login_url='accounts:login')
@require_POST
def report_message(request, message_id):
    msg = get_object_or_404(ChatMessage, id=message_id, is_deleted=False)
    if not msg.room.can_access(request.user):
        return JsonResponse({"status": "forbidden"}, status=403)
    reason = (request.POST.get("reason") or "").strip()[:300]
    if not reason:
        return JsonResponse({"status": "error", "message": "Reason required"}, status=400)
    ChatReport.objects.get_or_create(message=msg, reporter=request.user, defaults={"reason": reason})
    return JsonResponse({"status": "success"})

