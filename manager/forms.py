from zoneinfo import ZoneInfo

from django import forms
from django.conf import settings
from django.utils import timezone
from django.utils.text import slugify
from courses.models import Course, Category, Module, Lesson, LessonResource, LiveClass
from core.models import Event, SiteSetting
from .models import SupportTicket

INPUT = 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'


def unique_slug(model, text, fallback):
    """A web address made from the name, numbered if another row already uses it."""
    base = slugify(text)[:44] or fallback
    slug, n = base, 2
    while model.objects.filter(slug=slug).exists():
        slug, n = f'{base}-{n}', n + 1
    return slug


class CourseForm(forms.ModelForm):
    new_category = forms.CharField(
        max_length=100, required=False,
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Or type a new category'}),
    )

    class Meta:
        model = Course
        fields = ['title', 'slug', 'category', 'instructor', 'price', 'discount_price', 'difficulty', 'description', 'learning_outcomes', 'prerequisites', 'thumbnail', 'banner', 'is_featured', 'is_locked', 'is_free']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'Course Title'}),
            'slug': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'course-slug'}),
            'instructor': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'category': forms.Select(attrs={'class': INPUT}),
            'price': forms.NumberInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'discount_price': forms.NumberInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'difficulty': forms.Select(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'description': forms.Textarea(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'rows': 4}),
            'learning_outcomes': forms.Textarea(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'rows': 3}),
            'prerequisites': forms.Textarea(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'rows': 2}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-mainaccent bg-mainpanel border-mainborder rounded focus:ring-mainaccent'}),
            'is_locked': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-mainaccent bg-mainpanel border-mainborder rounded focus:ring-mainaccent'}),
            'is_free': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-mainaccent bg-mainpanel border-mainborder rounded focus:ring-mainaccent'}),
            'thumbnail': forms.FileInput(attrs={'class': 'w-full text-sm text-mainmuted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-mainaccent file:text-black hover:file:bg-cyan-400'}),
            'banner': forms.FileInput(attrs={'class': 'w-full text-sm text-mainmuted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-mainaccent file:text-black hover:file:bg-cyan-400'})
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.order_by('name')
        self.fields['category'].empty_label = 'Uncategorized'
        self.fields['slug'].required = False
        self.fields['price'].required = False
        for name in ('price', 'discount_price'):
            self.fields[name].min_value = 0
            self.fields[name].widget.attrs['min'] = 0

    def clean(self):
        data = super().clean()
        price, discount = data.get('price'), data.get('discount_price')
        for name in ('price', 'discount_price'):
            if data.get(name) is not None and data[name] < 0:
                self.add_error(name, 'This cannot be less than 0.')
        if price is None and 'price' not in self.errors:
            if data.get('is_free'):
                data['price'] = 0
            else:
                self.add_error('price', 'Enter a price, or tick Free Course.')
        if price is not None and discount is not None and discount > price:
            self.add_error('discount_price', 'The discount price must not be more than the price.')
        if not data.get('slug') and 'slug' not in self.errors and data.get('title'):
            data['slug'] = self.instance.slug or unique_slug(Course, data['title'], 'course')
        return data

    def save(self, commit=True):
        name = ' '.join(self.cleaned_data.get('new_category', '').split())
        if name:
            category = Category.objects.filter(name__iexact=name).first()
            if category is None:
                category = Category.objects.create(name=name, slug=unique_slug(Category, name, 'category'))
            self.instance.category = category
        return super().save(commit)


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['title', 'event_type', 'instructor', 'description', 'highlights', 'requirements', 'date', 'registration_link', 'banner', 'is_active']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'event_type': forms.Select(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'description': forms.Textarea(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'rows': 4}),
            'instructor': forms.TextInput(attrs={'class': INPUT}),
            'highlights': forms.Textarea(attrs={'class': INPUT, 'rows': 3, 'placeholder': 'One per line'}),
            'requirements': forms.Textarea(attrs={'class': INPUT, 'rows': 3, 'placeholder': 'One per line'}),
            'date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': INPUT}, format='%Y-%m-%dT%H:%M'),
            'registration_link': forms.URLInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'banner': forms.FileInput(attrs={'class': 'w-full text-sm text-mainmuted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-mainaccent file:text-black hover:file:bg-cyan-400'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-mainaccent bg-mainpanel border-mainborder rounded focus:ring-mainaccent'}),
        }


class ModuleForm(forms.ModelForm):
    class Meta:
        model = Module
        fields = ['title', 'order']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'Module title'}),
            'order': forms.NumberInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'min': 0}),
        }


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ['module', 'title', 'video_url', 'hosted_video', 'duration', 'order', 'description', 'notes', 'resource_file', 'is_preview', 'is_published']
        widgets = {
            'module': forms.Select(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'}),
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'Lesson title'}),
            'video_url': forms.URLInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'https://www.youtube.com/watch?v=...'}),
            'hosted_video': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'videos/courses/linux/01.mp4'}),
            'duration': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'e.g. 12:30'}),
            'order': forms.NumberInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'min': 0}),
            'description': forms.Textarea(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'rows': 3}),
            'notes': forms.Textarea(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'rows': 3}),
            'resource_file': forms.FileInput(attrs={'class': 'w-full text-sm text-mainmuted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-mainaccent file:text-black hover:file:bg-cyan-400'}),
            'is_preview': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-mainaccent bg-mainpanel border-mainborder rounded focus:ring-mainaccent'}),
            'is_published': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-mainaccent bg-mainpanel border-mainborder rounded focus:ring-mainaccent'}),
        }


class LessonResourceForm(forms.ModelForm):
    class Meta:
        model = LessonResource
        fields = ['title', 'file', 'external_url']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'Resource title'}),
            'file': forms.FileInput(attrs={'class': 'w-full text-sm text-mainmuted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-mainaccent file:text-black hover:file:bg-cyan-400'}),
            'external_url': forms.URLInput(attrs={'class': 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition', 'placeholder': 'https://...'}),
        }


class LiveClassForm(forms.ModelForm):
    INPUT = 'w-full px-4 py-2 bg-mainpanel border border-mainborder rounded-lg text-white focus:outline-none focus:border-mainaccent transition'

    class Meta:
        model = LiveClass
        fields = ['course', 'title', 'starts_at', 'duration_minutes', 'meeting_url', 'description', 'recording_url', 'is_cancelled']
        widgets = {
            'starts_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'description': forms.Textarea(attrs={'rows': 3}),
            'meeting_url': forms.URLInput(attrs={'placeholder': 'https://meet.google.com/abc-defg-hij'}),
            'recording_url': forms.URLInput(attrs={'placeholder': 'https://www.youtube.com/watch?v=...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'w-4 h-4' if name == 'is_cancelled' else self.INPUT
        if self.instance.pk:
            self.initial['starts_at'] = self.instance.local_starts_at

    def clean_starts_at(self):
        # Django read the typed time in the site's time zone; it was meant as IST.
        typed = timezone.make_naive(self.cleaned_data['starts_at'])
        starts_at = timezone.make_aware(typed, ZoneInfo(settings.LIVE_CLASS_TIME_ZONE))
        if not self.instance.pk and starts_at < timezone.now():
            raise forms.ValidationError('This time has already passed.')
        return starts_at


class SupportTicketForm(forms.ModelForm):
    class Meta:
        model = SupportTicket
        fields = ['user', 'subject', 'category', 'priority']


class SiteSettingForm(forms.ModelForm):
    class Meta:
        model = SiteSetting
        fields = ['site_name', 'contact_email', 'maintenance_mode']
