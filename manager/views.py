import datetime
from urllib.parse import quote

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from courses.models import Course, Enrollment, Module, Lesson, LessonResource, LiveClass
from core.models import Event, ContactMessage, SiteSetting
from chat.models import CourseChatRoom, ChatMessage, ChatParticipantState, ChatReport, ChatModerationLog
from django.contrib.auth import get_user_model
from .forms import (
    CourseForm, EventForm, LessonForm, LessonResourceForm, LiveClassForm, ModuleForm, SiteSettingForm,
    SupportTicketForm,
)

User = get_user_model()
from .models import AuditLog, AffiliateRecord, SupportTicket


@staff_member_required
def dashboard(request):
    total_courses = Course.objects.count()
    total_students = User.objects.filter(is_staff=False, is_superuser=False).count()
    total_enrollments = Enrollment.objects.count()
    pending_enrollments = Enrollment.objects.filter(is_active=False).count()
    recent_courses = Course.objects.order_by('-created_at')[:5]
    upcoming_events = Event.objects.filter(is_active=True, date__gte=timezone.now()).order_by('date')[:4]
    featured_courses = Course.objects.filter(is_featured=True).count()
    locked_courses = Course.objects.filter(is_locked=True).count()
    published_courses = max(0, total_courses - locked_courses)

    # Calculate actual revenue from active enrollments
    enrollments = Enrollment.objects.all().select_related('course')
    revenue = sum(e.course.current_price for e in enrollments if e.is_active)

    # Fetch recent logs and tickets
    recent_logs = AuditLog.objects.all().select_related('actor').order_by('-timestamp')[:5]
    recent_tickets = SupportTicket.objects.all().select_related('user').order_by('-created_at')[:5]

    # Monthly statistics: the last 7 months, and this year so far
    def get_month_range(year, month):
        start = timezone.make_aware(datetime.datetime(year, month, 1))
        next_month = datetime.datetime(year + month // 12, month % 12 + 1, 1)
        return start, timezone.make_aware(next_month)

    now = timezone.localtime()
    current_year = now.year
    current_month = now.month

    months_list = []
    for i in range(max(7, current_month)):
        m = current_month - i
        y = current_year
        while m <= 0:
            m += 12
            y -= 1
        months_list.append((y, m))

    months_list.reverse()

    chart_labels = []
    chart_revenue_data = []
    chart_students_data = []

    for y, m in months_list:
        start, end = get_month_range(y, m)
        active_enrolls = Enrollment.objects.filter(is_active=True, enrolled_at__gte=start, enrolled_at__lt=end).select_related('course')
        monthly_rev = sum(e.course.current_price for e in active_enrolls)
        monthly_studs = User.objects.filter(is_staff=False, is_superuser=False, date_joined__gte=start, date_joined__lt=end).count()
        
        chart_labels.append(start.strftime("%b"))
        chart_revenue_data.append(float(monthly_rev))
        chart_students_data.append(monthly_studs)

    # Calculate growth rates (this month vs last month)
    this_month_rev = chart_revenue_data[-1]
    last_month_rev = chart_revenue_data[-2]
    if last_month_rev == 0:
        rev_growth = 100.0 if this_month_rev > 0 else 0.0
    else:
        rev_growth = ((this_month_rev - last_month_rev) / last_month_rev) * 100.0

    this_month_studs = chart_students_data[-1]
    last_month_studs = chart_students_data[-2]
    if last_month_studs == 0:
        studs_growth = 100.0 if this_month_studs > 0 else 0.0
    else:
        studs_growth = ((this_month_studs - last_month_studs) / last_month_studs) * 100.0

    def chart(months):
        return {'labels': chart_labels[-months:], 'data': chart_revenue_data[-months:]}

    # Format growth indicators
    rev_growth_str = f"↑ {rev_growth:.0f}%" if rev_growth >= 0 else f"↓ {abs(rev_growth):.0f}%"
    rev_growth_class = "text-mainemerald bg-mainemerald/10 border border-mainemerald/15" if rev_growth >= 0 else "text-red-400 bg-red-500/10 border border-red-500/20"
    
    studs_growth_str = f"↑ {studs_growth:.0f}%" if studs_growth >= 0 else f"↓ {abs(studs_growth):.0f}%"
    studs_growth_class = "text-mainemerald bg-mainemerald/10 border border-mainemerald/15" if studs_growth >= 0 else "text-red-400 bg-red-500/10 border border-red-500/20"

    context = {
        'total_courses': total_courses,
        'total_students': total_students,
        'total_enrollments': total_enrollments,
        'pending_enrollments': pending_enrollments,
        'revenue': revenue,
        'recent_courses': recent_courses,
        'upcoming_events': upcoming_events,
        'featured_courses': featured_courses,
        'locked_courses': locked_courses,
        'published_courses': published_courses,
        'recent_logs': recent_logs,
        'recent_tickets': recent_tickets,
        'revenue_charts': {'recent': chart(7), 'year': chart(current_month)},
        'rev_growth_str': rev_growth_str,
        'rev_growth_class': rev_growth_class,
        'studs_growth_str': studs_growth_str,
        'studs_growth_class': studs_growth_class,
    }
    return render(request, 'manager/dashboard.html', context)

# ================= COURSES MODULE =================

@staff_member_required
def course_list(request):
    courses = Course.objects.select_related('category').annotate(
        enrolled=Count('enrollments', filter=Q(enrollments__is_active=True))
    ).order_by('-created_at')
    return render(request, 'manager/courses_list.html', {
        'courses': courses,
        'categories': sorted({course.category.name for course in courses if course.category}),
    })

@staff_member_required
def course_create(request):
    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course created successfully.')
            return redirect('manager:course_list')
    else:
        form = CourseForm()
    return render(request, 'manager/course_form.html', {'form': form, 'title': 'Create Course'})

@staff_member_required
def course_update(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES, instance=course)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course updated successfully.')
            return redirect('manager:course_list')
    else:
        form = CourseForm(instance=course)
    return render(request, 'manager/course_form.html', {'form': form, 'title': 'Edit Course', 'course': course})

@staff_member_required
def course_delete(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        course.delete()
        messages.success(request, 'Course deleted successfully.')
        return redirect('manager:course_list')
    return render(request, 'manager/confirm_delete.html', {'object': course, 'cancel_url': 'manager:course_list'})

@staff_member_required
def course_content(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    modules = course.modules.all().prefetch_related('lessons__resources').order_by('order')
    return render(request, 'manager/course_content.html', {
        'course': course,
        'modules': modules,
    })

@staff_member_required
def module_create(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    if request.method == 'POST':
        form = ModuleForm(request.POST)
        if form.is_valid():
            module = form.save(commit=False)
            module.course = course
            module.save()
            messages.success(request, 'Module created.')
            return redirect('manager:course_content', course_id=course.id)
    else:
        last = course.modules.order_by('-order').first()
        form = ModuleForm(initial={'order': last.order + 1 if last else 1})
    return render(request, 'manager/module_form.html', {'form': form, 'course': course, 'title': 'Create Module'})

@staff_member_required
def module_update(request, pk):
    module = get_object_or_404(Module, pk=pk)
    if request.method == 'POST':
        form = ModuleForm(request.POST, instance=module)
        if form.is_valid():
            form.save()
            messages.success(request, 'Module updated.')
            return redirect('manager:course_content', course_id=module.course_id)
    else:
        form = ModuleForm(instance=module)
    return render(request, 'manager/module_form.html', {'form': form, 'course': module.course, 'title': 'Edit Module'})

@staff_member_required
def module_delete(request, pk):
    module = get_object_or_404(Module, pk=pk)
    course_id = module.course_id
    if request.method == 'POST':
        module.delete()
        messages.success(request, 'Module deleted.')
        return redirect('manager:course_content', course_id=course_id)
    return render(request, 'manager/confirm_delete.html', {'object': module, 'cancel_path': reverse('manager:course_content', kwargs={'course_id': course_id})})

@staff_member_required
def lesson_create(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    if not course.modules.exists():
        messages.info(request, 'Create a module first. Lessons go inside a module.')
        return redirect('manager:module_create', course_id=course.id)
    if request.method == 'POST':
        form = LessonForm(request.POST, request.FILES)
        form.fields['module'].queryset = course.modules.all().order_by('order')
        if form.is_valid():
            form.save()
            messages.success(request, 'Lesson created.')
            return redirect('manager:course_content', course_id=course.id)
    else:
        # New lessons go to the end of the last module.
        module = course.modules.order_by('order').last()
        last = module.lessons.order_by('-order').first()
        form = LessonForm(initial={'module': module, 'order': last.order + 1 if last else 1})
        form.fields['module'].queryset = course.modules.all().order_by('order')
    return render(request, 'manager/lesson_form.html', {'form': form, 'course': course, 'title': 'Create Lesson'})

@staff_member_required
def lesson_update(request, pk):
    lesson = get_object_or_404(Lesson, pk=pk)
    course = lesson.module.course
    if request.method == 'POST':
        form = LessonForm(request.POST, request.FILES, instance=lesson)
        form.fields['module'].queryset = course.modules.all().order_by('order')
        if form.is_valid():
            form.save()
            messages.success(request, 'Lesson updated.')
            return redirect('manager:course_content', course_id=course.id)
    else:
        form = LessonForm(instance=lesson)
        form.fields['module'].queryset = course.modules.all().order_by('order')
    return render(request, 'manager/lesson_form.html', {'form': form, 'course': course, 'title': 'Edit Lesson'})

@staff_member_required
def lesson_delete(request, pk):
    lesson = get_object_or_404(Lesson, pk=pk)
    course_id = lesson.module.course_id
    if request.method == 'POST':
        lesson.delete()
        messages.success(request, 'Lesson deleted.')
        return redirect('manager:course_content', course_id=course_id)
    return render(request, 'manager/confirm_delete.html', {'object': lesson, 'cancel_path': reverse('manager:course_content', kwargs={'course_id': course_id})})

@staff_member_required
def resource_create(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    if request.method == 'POST':
        form = LessonResourceForm(request.POST, request.FILES)
        if form.is_valid():
            resource = form.save(commit=False)
            resource.lesson = lesson
            resource.save()
            messages.success(request, 'Resource added.')
            return redirect('manager:course_content', course_id=lesson.module.course_id)
    else:
        form = LessonResourceForm()
    return render(request, 'manager/resource_form.html', {'form': form, 'course': lesson.module.course, 'lesson': lesson, 'title': 'Add Resource'})

@staff_member_required
def resource_update(request, pk):
    resource = get_object_or_404(LessonResource, pk=pk)
    lesson = resource.lesson
    if request.method == 'POST':
        form = LessonResourceForm(request.POST, request.FILES, instance=resource)
        if form.is_valid():
            form.save()
            messages.success(request, 'Resource updated.')
            return redirect('manager:course_content', course_id=lesson.module.course_id)
    else:
        form = LessonResourceForm(instance=resource)
    return render(request, 'manager/resource_form.html', {'form': form, 'course': lesson.module.course, 'lesson': lesson, 'title': 'Edit Resource'})

@staff_member_required
def resource_delete(request, pk):
    resource = get_object_or_404(LessonResource, pk=pk)
    course_id = resource.lesson.module.course_id
    if request.method == 'POST':
        resource.delete()
        messages.success(request, 'Resource deleted.')
        return redirect('manager:course_content', course_id=course_id)
    return render(request, 'manager/confirm_delete.html', {'object': resource, 'cancel_path': reverse('manager:course_content', kwargs={'course_id': course_id})})

# ================= EVENTS MODULE =================

@staff_member_required
def event_list(request):
    events = Event.objects.all().order_by('-date')
    return render(request, 'manager/events_list.html', {'events': events})

@staff_member_required
def event_create(request):
    if request.method == 'POST':
        form = EventForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Event created successfully.')
            return redirect('manager:event_list')
    else:
        form = EventForm()
    return render(request, 'manager/event_form.html', {'form': form, 'title': 'Create Event'})

@staff_member_required
def event_update(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        form = EventForm(request.POST, request.FILES, instance=event)
        if form.is_valid():
            form.save()
            messages.success(request, 'Event updated successfully.')
            return redirect('manager:event_list')
    else:
        form = EventForm(instance=event)
    return render(request, 'manager/event_form.html', {'form': form, 'title': 'Edit Event', 'event': event})

@staff_member_required
def event_delete(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        event.delete()
        messages.success(request, 'Event deleted successfully.')
        return redirect('manager:event_list')
    return render(request, 'manager/confirm_delete.html', {'object': event, 'cancel_url': 'manager:event_list'})

# ================= LIVE CLASSES =================

@staff_member_required
def live_class_list(request):
    upcoming = LiveClass.current()
    past = LiveClass.objects.exclude(pk__in=[c.pk for c in upcoming]).select_related('course').order_by('-starts_at')
    return render(request, 'manager/live_classes_list.html', {
        'groups': [('Upcoming', upcoming), ('Past', past)],
    })

@staff_member_required
def live_class_create(request):
    form = LiveClassForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Live class scheduled.')
        return redirect('manager:live_class_list')
    return render(request, 'manager/live_class_form.html', {
        'form': form, 'title': 'Schedule Live Class', 'has_courses': Course.objects.exists(),
    })

@staff_member_required
def live_class_update(request, pk):
    live_class = get_object_or_404(LiveClass, pk=pk)
    form = LiveClassForm(request.POST or None, instance=live_class)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Live class updated.')
        return redirect('manager:live_class_list')
    return render(request, 'manager/live_class_form.html', {
        'form': form, 'title': 'Edit Live Class', 'has_courses': True,
    })

@staff_member_required
@require_POST
def live_class_complete(request, pk):
    """Marks a class as complete, which closes the Join button; undo=1 opens it again."""
    live_class = get_object_or_404(LiveClass, pk=pk)
    if request.POST.get('undo'):
        live_class.completed_at = None
        messages.success(request, f"'{live_class.title}' is no longer marked as complete.")
    elif live_class.can_complete:
        live_class.completed_at = timezone.now()
        messages.success(request, f"'{live_class.title}' marked as complete.")
    live_class.save(update_fields=['completed_at'])
    return redirect('manager:live_class_list')

@staff_member_required
def live_class_delete(request, pk):
    live_class = get_object_or_404(LiveClass, pk=pk)
    if request.method == 'POST':
        live_class.delete()
        messages.success(request, 'Live class deleted.')
        return redirect('manager:live_class_list')
    return render(request, 'manager/confirm_delete.html', {'object': live_class, 'cancel_url': 'manager:live_class_list'})

# ================= CONTACT MESSAGES =================

@staff_member_required
def contact_messages(request):
    if request.method == 'POST':
        msg_id = request.POST.get('msg_id')
        action = request.POST.get('action')
        if msg_id and action in ('read', 'unread', 'delete'):
            msg = get_object_or_404(ContactMessage, id=msg_id)
            if action == 'delete':
                msg.delete()
                messages.success(request, 'Message deleted.')
            else:
                msg.is_read = (action == 'read')
                msg.save(update_fields=['is_read'])
        return redirect('manager:contact_messages')

    filter_status = request.GET.get('status', 'all')
    qs = ContactMessage.objects.all()
    if filter_status == 'unread':
        qs = qs.filter(is_read=False)
    elif filter_status == 'read':
        qs = qs.filter(is_read=True)

    unread_count = ContactMessage.objects.filter(is_read=False).count()
    return render(request, 'manager/contact_messages.html', {
        'contact_messages': qs,
        'unread_count': unread_count,
        'filter_status': filter_status,
    })

# ================= PLACEHOLDERS =================

@staff_member_required
def student_list(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        student_id = request.POST.get('student_id')
        if action == 'toggle_status' and student_id:
            student = get_object_or_404(User, id=student_id, is_staff=False, is_superuser=False)
            student.is_active = not student.is_active
            student.save()
            AuditLog.objects.create(
                actor=request.user,
                action="BLOCK_USER" if not student.is_active else "UNBLOCK_USER",
                ip_address=request.META.get('REMOTE_ADDR'),
                details=f"Updated status of student @{student.username} to {'Blocked' if not student.is_active else 'Active'}."
            )
            messages.success(request, f"Status of @{student.username} updated successfully.")
            return redirect('manager:student_list')
        elif action == 'delete_student' and student_id:
            student = get_object_or_404(User, id=student_id, is_staff=False, is_superuser=False)
            username = student.username
            student.delete()
            AuditLog.objects.create(
                actor=request.user,
                action="DELETE_USER",
                ip_address=request.META.get('REMOTE_ADDR'),
                details=f"Permanently deleted student account @{username}."
            )
            messages.success(request, f"Student account @{username} has been permanently deleted.")
            return redirect('manager:student_list')
            
    students = User.objects.select_related('profile').prefetch_related('enrollments').order_by('-is_superuser', '-is_staff', '-date_joined')
    
    total_students = sum(1 for s in students if not s.is_staff and not s.is_superuser)
    active_students = sum(1 for s in students if not s.is_staff and not s.is_superuser and s.is_active)
    total_admins = sum(1 for s in students if s.is_staff or s.is_superuser)
    
    context = {
        'students': students,
        'total_students': total_students,
        'active_students': active_students,
        'total_admins': total_admins,
    }
    return render(request, 'manager/students_list.html', context)

@staff_member_required
def enrollment_list(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'toggle_active':
            enrollment_id = request.POST.get('enrollment_id')
            enrollment = get_object_or_404(Enrollment, id=enrollment_id)
            enrollment.is_active = not enrollment.is_active
            enrollment.save()
            messages.success(request, "Enrollment status toggled successfully.")
            return redirect('manager:enrollment_list')
            
        elif action == 'delete_enrollment':
            enrollment_id = request.POST.get('enrollment_id')
            enrollment = get_object_or_404(Enrollment, id=enrollment_id)
            enrollment.delete()
            messages.success(request, "Enrollment deleted successfully.")
            return redirect('manager:enrollment_list')
            
        elif action == 'create_enrollment':
            student_id = request.POST.get('student_id')
            course_id = request.POST.get('course_id')
            student = get_object_or_404(User, id=student_id)
            course = get_object_or_404(Course, id=course_id)
            
            enrollment, created = Enrollment.objects.get_or_create(user=student, course=course)
            if created:
                messages.success(request, f"Enrolled {student.username} in {course.title} successfully.")
            else:
                messages.info(request, f"{student.username} is already enrolled in {course.title}.")
            return redirect('manager:enrollment_list')

    enrollments = Enrollment.objects.all().select_related('user', 'course__category').order_by('-enrolled_at')
    courses = Course.objects.all().order_by('title')
    students = User.objects.filter(is_staff=False, is_superuser=False).order_by('username')
    
    context = {
        'enrollments': enrollments,
        'courses': courses,
        'students': students,
    }
    return render(request, 'manager/enrollment_list.html', context)

@staff_member_required
def payment_list(request):
    enrollments = Enrollment.objects.all().select_related('user', 'course__category').order_by('-enrolled_at')
    total_revenue = sum(e.course.current_price for e in enrollments if e.is_active)
    total_commissions = AffiliateRecord.objects.filter(payout_status='Paid').aggregate(Sum('commission_earned'))['commission_earned__sum'] or 0
    net_profit = total_revenue - total_commissions
    
    context = {
        'title': 'Payments Ledger',
        'enrollments': enrollments,
        'total_revenue': total_revenue,
        'total_commissions': total_commissions,
        'net_profit': net_profit,
    }
    return render(request, 'manager/payment_list.html', context)

@staff_member_required
def settings_view(request):
    setting, _ = SiteSetting.objects.get_or_create(id=1)
    form = SiteSettingForm(request.POST or None, instance=setting)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Global site settings updated successfully.")
        return redirect('manager:settings_view')
    
    context = {
        'title': 'System Settings',
        'setting': setting,
        'form': form,
    }
    return render(request, 'manager/settings.html', context)

@staff_member_required
def audit_trail(request):
    logs = AuditLog.objects.all().select_related('actor').order_by('-timestamp')[:100]
    return render(request, 'manager/audit_trail.html', {'logs': logs})

@staff_member_required
def ticket_list(request):
    if request.method == 'POST':
        form = SupportTicketForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "New support ticket created.")
        else:
            messages.error(request, "The ticket was not created. Choose a student and fill in every field.")
        return redirect('manager:ticket_list')

    tickets = SupportTicket.objects.all().select_related('user').order_by('-created_at')
    students = User.objects.filter(is_staff=False, is_superuser=False).order_by('username')
    return render(request, 'manager/ticket_list.html', {'tickets': tickets, 'students': students})

@staff_member_required
def ticket_status_update(request, ticket_id):
    if request.method == 'POST':
        ticket = get_object_or_404(SupportTicket, id=ticket_id)
        status = request.POST.get('status')
        if status in ['Open', 'In Progress', 'Resolved', 'Closed']:
            ticket.status = status
            if status in ['Resolved', 'Closed']:
                ticket.resolved_at = ticket.resolved_at or timezone.now()
            else:
                ticket.resolved_at = None
            ticket.save()
            messages.success(request, f"Ticket #{ticket.id} status updated to {status}.")
        return redirect('manager:ticket_list')
    return redirect('manager:ticket_list')

@staff_member_required
def chat_management(request):
    rooms = CourseChatRoom.objects.select_related('course').annotate(total_messages=Count('messages'))
    active_rooms = rooms.filter(is_archived=False).count()
    total_messages = ChatMessage.objects.filter(is_deleted=False).count()
    total_reports = ChatReport.objects.filter(resolved=False).count()
    context = {
        'rooms': rooms,
        'active_rooms': active_rooms,
        'total_messages': total_messages,
        'total_reports': total_reports,
    }
    return render(request, 'manager/chat_management.html', context)

@staff_member_required
def chat_room_management(request, room_id):
    room = get_object_or_404(CourseChatRoom, id=room_id)
    q = (request.GET.get('q') or '').strip()
    user_q = (request.GET.get('user') or '').strip()
    messages_qs = room.messages.select_related('user', 'reply_to').order_by('-created_at')
    if q:
        messages_qs = messages_qs.filter(content__icontains=q)
    if user_q:
        messages_qs = messages_qs.filter(user__username__icontains=user_q)
    participants = room.participants.select_related('user').order_by('-updated_at')[:200]
    logs = room.moderation_logs.select_related('actor', 'target_user', 'message').order_by('-created_at')[:100]
    return render(request, 'manager/chat_room_management.html', {
        'room': room,
        'chat_messages': messages_qs[:400],  # Not 'messages': that is Django's own
        'participants': participants,
        'logs': logs,
        'q': q,
        'user_q': user_q,
    })

def _log_mod_action(room, actor, action, target_user=None, message=None, details=''):
    ChatModerationLog.objects.create(
        room=room,
        actor=actor,
        action=action,
        target_user=target_user,
        message=message,
        details=details,
    )

def _broadcast_room_event(room_id, payload):
    layer = get_channel_layer()
    async_to_sync(layer.group_send)(f"course_chat_{room_id if isinstance(room_id, int) else room_id}", payload)

@staff_member_required
@require_POST
def chat_delete_message(request, message_id):
    msg = get_object_or_404(ChatMessage, id=message_id)
    msg.is_deleted = True
    msg.content = ''
    msg.attachment = None
    msg.save(update_fields=['is_deleted', 'content', 'attachment', 'updated_at'])
    _log_mod_action(msg.room, request.user, 'delete_message', target_user=msg.user, message=msg)
    _broadcast_room_event(msg.room.course_id, {"type": "message.deleted", "message_id": msg.id})
    messages.success(request, 'Message deleted.')
    return redirect('manager:chat_room_management', room_id=msg.room_id)

@staff_member_required
@require_POST
def chat_toggle_pin_message(request, message_id):
    msg = get_object_or_404(ChatMessage, id=message_id)
    msg.is_pinned = not msg.is_pinned
    msg.save(update_fields=['is_pinned', 'updated_at'])
    _log_mod_action(msg.room, request.user, 'toggle_pin', target_user=msg.user, message=msg, details=f'pinned={msg.is_pinned}')
    _broadcast_room_event(msg.room.course_id, {"type": "message.updated", "message": {
        "id": msg.id, "content": msg.content, "is_pinned": msg.is_pinned, "is_announcement": msg.is_announcement,
        "is_edited": msg.is_edited, "is_deleted": msg.is_deleted, "reply_to": msg.reply_to_id,
        "user_id": msg.user_id, "username": msg.user.username, "avatar": msg.user.profile.get_avatar_url() if hasattr(msg.user, "profile") else "",
        "created_at": msg.created_at.isoformat(), "updated_at": msg.updated_at.isoformat()
    }})
    return redirect('manager:chat_room_management', room_id=msg.room_id)

@staff_member_required
@require_POST
def chat_toggle_announcement(request, message_id):
    msg = get_object_or_404(ChatMessage, id=message_id)
    msg.is_announcement = not msg.is_announcement
    msg.save(update_fields=['is_announcement', 'updated_at'])
    _log_mod_action(msg.room, request.user, 'toggle_announcement', target_user=msg.user, message=msg, details=f'announcement={msg.is_announcement}')
    _broadcast_room_event(msg.room.course_id, {"type": "message.updated", "message": {
        "id": msg.id, "content": msg.content, "is_pinned": msg.is_pinned, "is_announcement": msg.is_announcement,
        "is_edited": msg.is_edited, "is_deleted": msg.is_deleted, "reply_to": msg.reply_to_id,
        "user_id": msg.user_id, "username": msg.user.username, "avatar": msg.user.profile.get_avatar_url() if hasattr(msg.user, "profile") else "",
        "created_at": msg.created_at.isoformat(), "updated_at": msg.updated_at.isoformat()
    }})
    return redirect('manager:chat_room_management', room_id=msg.room_id)

@staff_member_required
@require_POST
def chat_mute_user(request, state_id):
    st = get_object_or_404(ChatParticipantState, id=state_id)
    if st.muted_until and st.muted_until > timezone.now():
        st.muted_until = None
    else:
        st.muted_until = timezone.now() + datetime.timedelta(hours=12)
    st.save(update_fields=['muted_until', 'updated_at'])
    _log_mod_action(st.room, request.user, 'mute_toggle', target_user=st.user, details=str(st.muted_until))
    return redirect('manager:chat_room_management', room_id=st.room_id)

@staff_member_required
@require_POST
def chat_ban_user(request, state_id):
    st = get_object_or_404(ChatParticipantState, id=state_id)
    st.is_banned = not st.is_banned
    st.save(update_fields=['is_banned', 'updated_at'])
    _log_mod_action(st.room, request.user, 'ban_toggle', target_user=st.user, details=f'banned={st.is_banned}')
    return redirect('manager:chat_room_management', room_id=st.room_id)

@staff_member_required
@require_POST
def chat_toggle_lock(request, room_id):
    room = get_object_or_404(CourseChatRoom, id=room_id)
    room.is_locked = not room.is_locked
    room.save(update_fields=['is_locked'])
    _log_mod_action(room, request.user, 'room_lock_toggle', details=f'locked={room.is_locked}')
    return redirect('manager:chat_room_management', room_id=room.id)

@staff_member_required
@require_POST
def chat_toggle_readonly(request, room_id):
    room = get_object_or_404(CourseChatRoom, id=room_id)
    room.read_only = not room.read_only
    room.save(update_fields=['read_only'])
    _log_mod_action(room, request.user, 'room_readonly_toggle', details=f'read_only={room.read_only}')
    return redirect('manager:chat_room_management', room_id=room.id)

@staff_member_required
@require_POST
def chat_toggle_archive(request, room_id):
    room = get_object_or_404(CourseChatRoom, id=room_id)
    room.is_archived = not room.is_archived
    room.save(update_fields=['is_archived'])
    _log_mod_action(room, request.user, 'room_archive_toggle', details=f'archived={room.is_archived}')
    return redirect('manager:chat_management')

@staff_member_required
def chat_reports(request):
    reports = ChatReport.objects.select_related(
        'reporter', 'message__room__course', 'message__user'
    ).order_by('resolved', '-created_at')
    return render(request, 'manager/chat_reports.html', {'reports': reports})

@staff_member_required
@require_POST
def chat_report_resolve(request, report_id):
    """Closes a report once staff have dealt with it; a second click opens it again."""
    report = get_object_or_404(ChatReport, id=report_id)
    report.resolved = not report.resolved
    report.save(update_fields=['resolved'])
    messages.success(request, 'Report marked as resolved.' if report.resolved else 'Report opened again.')
    return redirect('manager:chat_reports')

# ================= SEARCH =================

@staff_member_required
def search(request):
    """The search box at the top of every page."""
    q = (request.GET.get('q') or '').strip()
    groups = []
    if q:
        courses = Course.objects.filter(Q(title__icontains=q) | Q(instructor__icontains=q)).order_by('title')[:20]
        people = User.objects.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q)
        ).order_by('username')[:20]
        events = Event.objects.filter(title__icontains=q).order_by('-date')[:20]
        groups = [
            ('Courses', [(c.title, c.instructor, reverse('manager:course_content', args=[c.id])) for c in courses]),
            ('Students', [
                (p.get_full_name() or p.username, f'@{p.username} {p.email}',
                 reverse('manager:student_list') + f'?q={quote(p.username)}') for p in people
            ]),
            ('Events', [(e.title, e.event_type, reverse('manager:event_update', args=[e.id])) for e in events]),
        ]
        groups = [group for group in groups if group[1]]
    return render(request, 'manager/search.html', {'q': q, 'groups': groups})
