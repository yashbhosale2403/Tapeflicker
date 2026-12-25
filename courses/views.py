from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db.models import Avg, Count, Prefetch, Q
from .models import Certificate, Course, CourseReview, Category, Lesson, Module, Enrollment, UserLessonProgress, LiveClass
import json

def course_list(request):
    category_slug = request.GET.get('category')
    open_courses = Course.objects.filter(is_locked=False)
    courses = open_courses.select_related('category').prefetch_related(
        Prefetch('modules', queryset=Module.objects.order_by('order', 'id')),
        Prefetch('modules__lessons', queryset=Lesson.objects.filter(is_published=True)),
    ).annotate(
        rating=Avg('reviews__rating', filter=Q(reviews__is_visible=True)),
    ).order_by('-created_at')
    if category_slug:
        courses = courses.filter(category__slug=category_slug)

    progress = {}
    if request.user.is_authenticated:
        progress = dict(Enrollment.objects.filter(user=request.user, is_active=True).values_list('course_id', 'progress'))
    for course in courses:
        lessons = [lesson for module in course.modules.all() for lesson in module.lessons.all()]
        minutes = round(sum(lesson.get_duration_in_minutes() for lesson in lessons))
        course.lesson_count = len(lessons)
        course.length = f'{minutes} min' if minutes < 90 else f'{minutes / 60:.0f} hours'
        course.my_progress = progress.get(course.id)  # None when not enrolled

    return render(request, 'courses/list.html', {
        'courses': courses,
        # A filter that leads to an empty page helps nobody
        'categories': Category.objects.filter(courses__in=open_courses).distinct().order_by('name'),
        'current_category': category_slug,
        'open_count': open_courses.count(),
    })

def _completed_lesson_ids(user):
    if not user.is_authenticated:
        return set()
    return set(UserLessonProgress.objects.filter(user=user, is_completed=True).values_list('lesson_id', flat=True))

def _add_module_progress(modules, completed_lesson_ids):
    """Gives each module a done_percent, counting its published lessons."""
    for module in modules:
        lessons = module.lessons.all()
        done = sum(lesson.id in completed_lesson_ids for lesson in lessons)
        module.done_percent = done * 100 // len(lessons) if lessons else 0

def _published_lessons(modules):
    """Every lesson of these modules in the order they are watched."""
    lessons = [(module.order, lesson.order, lesson.id, lesson) for module in modules for lesson in module.lessons.all()]
    return [row[-1] for row in sorted(lessons, key=lambda row: row[:3])]

def course_detail(request, course_id):
    course = get_object_or_404(Course.objects.select_related('category'), id=course_id, is_locked=False)
    modules = course.modules.all().prefetch_related(
        Prefetch('lessons', queryset=Lesson.objects.filter(is_published=True).order_by('order'))
    )
    
    # Check if user is already enrolled
    enrollments = []
    if request.user.is_authenticated:
        enrollments = list(Enrollment.objects.filter(user=request.user, course=course))
    is_enrolled = bool(enrollments)
    if is_enrolled:
        _add_module_progress(modules, _completed_lesson_ids(request.user))

    # Set by enroll_free_course; the welcome animation plays once
    just_enrolled = is_enrolled and request.session.get('just_enrolled') == course.id
    if just_enrolled:
        del request.session['just_enrolled']

    # Live classes and recordings are only for students with active access
    live_classes, class_recordings = [], []
    if any(enrollment.is_active for enrollment in enrollments):
        live_classes = LiveClass.for_students(course=course)
        class_recordings = course.live_classes.exclude(recording_url='').order_by('-starts_at')
        
    lessons = _published_lessons(modules)
    first_published_lesson = lessons[0] if lessons else None
    first_preview_lesson = next((lesson for lesson in lessons if lesson.is_preview), None)

    reviews = course.reviews.filter(is_visible=True)
    review_stats = reviews.aggregate(average=Avg('rating'), total=Count('id'))
    can_review = CourseReview.allowed(request.user, course)

    return render(request, 'courses/detail.html', {
        'reviews': reviews.select_related('user')[:50],
        'review_total': review_stats['total'],
        'review_average': review_stats['average'],
        'review_percent': round((review_stats['average'] or 0) * 20),
        'can_review': can_review,
        'my_review': course.reviews.filter(user=request.user).first() if can_review else None,
        'reviewer_name': CourseReview.public_name(request.user) if can_review else '',
        'course': course,
        'modules': modules,
        'is_enrolled': is_enrolled,
        'just_enrolled': just_enrolled,
        'live_classes': live_classes,
        'class_recordings': class_recordings,
        'locked_attempt': request.GET.get('locked') == '1',
        'first_published_lesson': first_published_lesson,
        'first_preview_lesson': first_preview_lesson,
    })

@login_required(login_url='accounts:login')
@require_POST
def review_course(request, course_id):
    """Saves the student's review of a course they finished; sending again changes it."""
    course = get_object_or_404(Course, id=course_id)
    page = reverse('courses:detail', args=[course.id])
    if not CourseReview.allowed(request.user, course):
        return redirect(page)
    rating = request.POST.get('rating')
    if rating not in ('1', '2', '3', '4', '5'):
        return redirect(f'{page}?review=1')
    CourseReview.objects.update_or_create(user=request.user, course=course, defaults={
        'rating': int(rating),
        'text': request.POST.get('text', '').strip()[:1000],
    })
    if request.POST.get('came_from') == 'certificate':
        certificate = Certificate.objects.filter(user=request.user, course=course).first()
        if certificate:
            return redirect('dashboard:certificate', number=certificate.number)
    return redirect(f'{page}?tab=reviews')

def enroll_free_course(request, course_id):
    """Enroll, then show the course page again. Visitors sign in first and are enrolled on return."""
    if request.method == 'POST' and not request.user.is_authenticated:
        get_object_or_404(Course, id=course_id, is_free=True, is_locked=False)
        request.session['pending_enroll'] = course_id
        return redirect_to_login(request.path, reverse('accounts:login'))

    # A plain link must not enroll anyone: a GET only finishes what the visitor's own POST started.
    if request.user.is_authenticated:
        pending = request.session.pop('pending_enroll', None) == course_id
        if request.method == 'POST' or pending:
            course = get_object_or_404(Course, id=course_id, is_free=True, is_locked=False)
            _, created = Enrollment.objects.get_or_create(user=request.user, course=course)
            if created:
                request.session['just_enrolled'] = course_id
                # Free lessons may have been finished before enrolling
                _update_enrollment_progress(request.user, course)
    return redirect('courses:detail', course_id=course_id)

@login_required(login_url='accounts:login')
def join_live_class(request, class_id):
    """Send an allowed student to the meeting. Pages never contain the link itself."""
    live_class = get_object_or_404(LiveClass.objects.select_related('course'), id=class_id)
    if not request.user.is_staff and not Enrollment.objects.filter(
        user=request.user, course=live_class.course, is_active=True
    ).exists():
        return redirect(f"{reverse('courses:detail', args=[live_class.course_id])}?locked=1")
    if live_class.can_join:
        return redirect(live_class.meeting_url)
    if live_class.is_cancelled:
        messages.error(request, f"'{live_class.title}' has been cancelled.")
    elif live_class.is_over:
        messages.error(request, f"'{live_class.title}' has ended.")
    else:
        messages.error(request, f"'{live_class.title}' opens 10 minutes before it starts.")
    return redirect('dashboard:home')

def lesson_player(request, lesson_id):
    lesson = get_object_or_404(Lesson.objects.select_related('module__course'), id=lesson_id, is_published=True)
    course = lesson.module.course
    
    # Verify enrollment
    enrollment = None
    if request.user.is_authenticated:
        enrollment = Enrollment.objects.filter(user=request.user, course=course, is_active=True).first()
    
    # Verify access permission: enrolled OR lesson is a preview
    if not (lesson.is_preview or enrollment):
        return redirect(f"{reverse('courses:detail', args=[course.id])}?locked=1")
    
    # Update last accessed
    if enrollment:
        enrollment.last_accessed_lesson = lesson
        enrollment.last_accessed_at = timezone.now()
        enrollment.save()
        
    # Get all lessons for sidebar
    modules = course.modules.all().prefetch_related(
        Prefetch('lessons', queryset=Lesson.objects.filter(is_published=True).order_by('order'))
    )
    
    # Get completed lessons for this user
    completed_lesson_ids = _completed_lesson_ids(request.user)
    _add_module_progress(modules, completed_lesson_ids)
    if request.user.is_authenticated:
        user_progress = UserLessonProgress.objects.filter(user=request.user, lesson=lesson).first()
    else:
        user_progress = None

    all_lessons = _published_lessons(modules)
    current_index = next((idx for idx, item in enumerate(all_lessons) if item.id == lesson.id), None)
    next_lesson = all_lessons[current_index + 1] if current_index is not None and current_index + 1 < len(all_lessons) else None
    prev_lesson = all_lessons[current_index - 1] if current_index not in (None, 0) else None

    total_lessons = len(all_lessons)
    completed_count = len([x for x in all_lessons if x.id in completed_lesson_ids])
    progress_percent = int((completed_count / total_lessons) * 100) if total_lessons else 0

    return render(request, 'courses/lesson_player.html', {
        'lesson': lesson,
        'course': course,
        'modules': modules,
        'completed_lesson_ids': completed_lesson_ids,
        'enrollment': enrollment
        ,'user_progress': user_progress,
        'next_lesson': next_lesson,
        'prev_lesson': prev_lesson,
        'total_lessons': total_lessons,
        'completed_count': completed_count,
        'progress_percent': progress_percent,
    })

def _can_access_lesson(user, lesson):
    if lesson.is_preview:
        return True
    if not user.is_authenticated:
        return False
    return Enrollment.objects.filter(user=user, course=lesson.module.course, is_active=True).exists()

def _update_enrollment_progress(user, course):
    enrollment = Enrollment.objects.filter(user=user, course=course, is_active=True).first()
    if not enrollment:
        return None
    total_lessons = Lesson.objects.filter(module__course=course, is_published=True).count()
    completed_lessons = UserLessonProgress.objects.filter(
        user=user,
        lesson__module__course=course,
        lesson__is_published=True,
        is_completed=True,
    ).count()
    enrollment.progress = int((completed_lessons / total_lessons) * 100) if total_lessons else 0
    enrollment.save(update_fields=['progress'])
    return enrollment

def _new_certificate_url(request, enrollment):
    """The page of a certificate earned by this very request, else ''."""
    if not enrollment or enrollment.progress < 100:
        return ''
    certificate, created = Certificate.issue(request.user, enrollment.course)
    if not created:
        return ''
    request.session['new_certificate'] = certificate.number
    return reverse('dashboard:certificate', args=[certificate.number])

@login_required(login_url='accounts:login')
@require_POST
def mark_lesson_complete(request, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
    if not _can_access_lesson(request.user, lesson):
        return JsonResponse({'status': 'forbidden'}, status=403)

    progress, _ = UserLessonProgress.objects.get_or_create(
        user=request.user,
        lesson=lesson,
    )
    progress.is_completed = True
    if not progress.completed_at:
        progress.completed_at = timezone.now()
    progress.last_watched = timezone.now()
    progress.save(update_fields=['is_completed', 'completed_at', 'last_watched'])

    enrollment = _update_enrollment_progress(request.user, lesson.module.course)
    return JsonResponse({
        'status': 'success',
        'progress': enrollment.progress if enrollment else 0,
        'certificate_url': _new_certificate_url(request, enrollment),
    })

@login_required(login_url='accounts:login')
@require_POST
def track_lesson_progress(request, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
    if not _can_access_lesson(request.user, lesson):
        return JsonResponse({'status': 'forbidden'}, status=403)

    try:
        payload = json.loads(request.body or '{}')
        watched_seconds = min(max(0, int(payload.get('watched_seconds', 0))), 24 * 60 * 60)
    except (ValueError, TypeError, AttributeError, OverflowError):
        return JsonResponse({'status': 'error', 'message': 'That progress could not be read.'}, status=400)
    mark_completed = bool(payload.get('completed', False))

    progress, _ = UserLessonProgress.objects.get_or_create(user=request.user, lesson=lesson)
    if watched_seconds > progress.watched_seconds:
        progress.watched_seconds = watched_seconds
    progress.last_watched = timezone.now()
    if mark_completed:
        progress.is_completed = True
        if not progress.completed_at:
            progress.completed_at = timezone.now()
    progress.save(update_fields=['watched_seconds', 'last_watched', 'is_completed', 'completed_at'])

    enrollment = Enrollment.objects.filter(user=request.user, course=lesson.module.course, is_active=True).first()
    if enrollment:
        enrollment.last_accessed_lesson = lesson
        enrollment.last_accessed_at = timezone.now()
        enrollment.save(update_fields=['last_accessed_lesson', 'last_accessed_at'])
    enrollment = _update_enrollment_progress(request.user, lesson.module.course)

    return JsonResponse({
        'status': 'success',
        'progress': enrollment.progress if enrollment else 0,
        'watched_seconds': progress.watched_seconds,
        'completed': progress.is_completed,
        'certificate_url': _new_certificate_url(request, enrollment),
    })
