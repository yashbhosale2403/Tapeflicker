import json

from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.utils.html import strip_tags
from courses.models import Course, Category
from .models import Event, Testimonial, HeroSection, Stat, AboutPage, ContactMessage

def _course_cards():
    """The courses on the site right now, as the home page's cards need them."""
    courses = Course.objects.filter(is_locked=False).select_related('category').prefetch_related('modules__lessons').order_by('-is_featured', '-id')[:8]
    cards = []
    for course in courses:
        modules = sorted(course.modules.all(), key=lambda m: (m.order, m.id))
        lessons = [l for m in modules for l in m.lessons.all() if l.is_published]
        minutes = round(sum(l.get_duration_in_minutes() for l in lessons))
        time = f'{minutes} min' if minutes < 90 else f'{minutes / 60:.0f} hours'
        length = f"{len(lessons)} lesson{'' if len(lessons) == 1 else 's'}"
        price = course.discount_price if course.discount_price is not None else course.price
        free = course.is_free or not price
        track = course.category.name if course.category else 'Course'
        cards.append({
            'title': course.title,
            'track': track,
            'meta': f'{track} · {course.difficulty}',
            'blurb': ' '.join(strip_tags(course.description).split()),
            'length': f'{length} · {time}' if minutes else length,
            'price': 'Free' if free else f'₹{price:,.0f}',
            'cta': 'Start free →' if free else 'View course →',
            'url': reverse('courses:detail', args=[course.id]),
            'cover': course.cover_url,
            'modules': [{'num': f'{i:02d}', 'title': m.title} for i, m in enumerate(modules, 1)],
        })
    return cards


def _script_json(value):
    """JSON that is safe to print inside a <script> tag."""
    return json.dumps(value).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


def home(request):
    featured_courses = Course.objects.filter(is_featured=True, is_locked=False)[:3]
    categories = Category.objects.all()
    upcoming_events = Event.objects.filter(is_active=True).order_by('date')[:3]
    testimonials = Testimonial.objects.all()
    hero = HeroSection.objects.filter(is_active=True).first()
    stats = Stat.objects.all()
    
    # Query active enrollments for terminal showcase if logged in
    user_enrollments_list = []
    if request.user.is_authenticated:
        enrollments = request.user.enrollments.filter(is_active=True).select_related('course')[:3]
        for e in enrollments:
            user_enrollments_list.append({
                'title': e.course.title,
                'progress': e.progress
            })
            
    context = {
        'course_cards_json': _script_json(_course_cards()),
        'featured_courses': featured_courses,
        'categories': categories,
        'upcoming_events': upcoming_events,
        'testimonials': testimonials,
        'hero': hero,
        'stats': stats,
        'user_enrollments': user_enrollments_list,
    }
    return render(request, 'core/home.html', context)

def about(request):
    about_content = AboutPage.objects.filter(is_active=True).first()
    return render(request, 'core/about.html', {'about': about_content})

from tapeflicker_proj.decorators import ratelimit

@ratelimit('contact', limit=3, period=60)
def contact(request):
    if request.method == 'POST':
        from django.http import JsonResponse
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()

        if name and email and subject and message:
            ContactMessage.objects.create(
                name=name,
                email=email,
                subject=subject,
                message=message
            )
            return JsonResponse({'success': True})
        return JsonResponse({'success': False, 'error': 'All fields are required.'}, status=400)
    return render(request, 'core/contact.html')

def event_list(request):
    event_type = request.GET.get('type', 'all')
    events = Event.objects.filter(is_active=True).order_by('date')
    
    if event_type and event_type != 'all':
        events = events.filter(event_type=event_type)
        
    return render(request, 'core/event_list.html', {'events': events})

def event_detail(request, id):
    event = get_object_or_404(Event, id=id, is_active=True)
    return render(request, 'core/event_detail.html', {'event': event})
