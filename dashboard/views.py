import secrets

from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import Http404
from courses.models import Certificate, CourseReview, Enrollment, LiveClass, UserLessonProgress

AVATAR_CHOICES = {f"/static/images/avatars/avatar_{n}.png" for n in range(1, 16)}

@login_required(login_url='accounts:login')
def dashboard_home(request):
    enrollments = Enrollment.objects.filter(user=request.user, is_active=True).select_related('course__category', 'last_accessed_lesson')
    
    # Compute Stats
    completed = [enrollment for enrollment in enrollments if enrollment.progress == 100]
    in_progress_courses = [enrollment for enrollment in enrollments if enrollment.progress < 100]
    
    # Continue Learning (Last accessed active course)
    continue_learning = enrollments.order_by('-last_accessed_at').first()
    
    live_classes = LiveClass.for_students(
        course__enrollments__user=request.user, course__enrollments__is_active=True
    )

    # Typed in to confirm unenrolling, so it can't happen by a slip or from another site
    unenroll_code = request.session.get('unenroll_code')
    if not unenroll_code:
        unenroll_code = request.session['unenroll_code'] = str(secrets.randbelow(900000) + 100000)

    return render(request, 'dashboard/index.html', {
        'unenroll_code': unenroll_code,
        'live_classes': live_classes[:6],
        'enrollments': enrollments,
        'in_progress_courses': in_progress_courses,
        'completed_courses_list': completed,
        'completed_courses': len(completed),
        'reviewed_course_ids': set(CourseReview.objects.filter(user=request.user).values_list('course_id', flat=True)),
        'continue_learning': continue_learning,
    })

@login_required(login_url='accounts:login')
def certificates_view(request):
    # Courses finished before certificates were recorded
    for enrollment in Enrollment.objects.filter(
        user=request.user, is_active=True, progress=100
    ).exclude(course__certificates__user=request.user).select_related('course'):
        Certificate.issue(request.user, enrollment.course)
    return render(request, 'dashboard/certificates.html', {
        'certificates': Certificate.objects.filter(user=request.user).select_related('course', 'user'),
        'title': 'Certificates'
    })

@login_required(login_url='accounts:login')
def certificate_view(request, number):
    certificate = get_object_or_404(Certificate.objects.select_related('course', 'user'), number=number.upper())
    if certificate.user != request.user and not request.user.is_staff:
        raise Http404
    celebrate = request.session.get('new_certificate') == certificate.number
    if celebrate:
        del request.session['new_certificate']
    return render(request, 'dashboard/certificate.html', {
        'certificate': certificate,
        'celebrate': celebrate,
        'my_review': CourseReview.objects.filter(user=request.user, course=certificate.course).first(),
        'reviewer_name': CourseReview.public_name(request.user),
    })

@login_required(login_url='accounts:login')
def settings_view(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        avatar_url = request.POST.get('avatar_url')
        
        user = request.user
        if first_name: user.first_name = first_name[:150]
        if last_name: user.last_name = last_name[:150]
        user.save()
        
        # Accounts made from the command line have no profile, so no avatar to change.
        profile = getattr(user, 'profile', None)
        # Only gallery avatars can be chosen; anything else keeps the current one.
        if profile and avatar_url in AVATAR_CHOICES:
            profile.avatar_url = avatar_url
            profile.save()
        
        return redirect('dashboard:settings')
        
    return render(request, 'dashboard/settings.html')

@login_required(login_url='accounts:login')
def empty_state_view(request, title):
    return render(request, 'dashboard/empty_state.html', {'title': title})

@login_required(login_url='accounts:login')
def delete_enrollment(request, enrollment_id):
    if request.method == 'POST':
        # One staff switched off isn't theirs to remove, or they could simply enrol again
        enrollment = get_object_or_404(Enrollment, id=enrollment_id, user=request.user, is_active=True)
        code = request.session.get('unenroll_code')
        if not code or request.POST.get('code', '').strip() != code:
            messages.error(request, "That confirmation code didn't match, so nothing was changed. Please try again.")
            return redirect('dashboard:home')
        del request.session['unenroll_code']

        course_title = enrollment.course.title
        UserLessonProgress.objects.filter(user=request.user, lesson__module__course=enrollment.course).delete()
        enrollment.delete()
        
        messages.success(request, f"You have unenrolled from '{course_title}'.")
    return redirect('dashboard:home')

