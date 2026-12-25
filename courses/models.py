from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import models
from django.templatetags.static import static
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator, URLValidator
from django.utils import timezone
from django.utils.crypto import get_random_string
from urllib.parse import parse_qs, urlparse
import logging
import re
import uuid
import os

from .notes import notes_html

User = get_user_model()
logger = logging.getLogger(__name__)

from django.utils.deconstruct import deconstructible

@deconstructible
class UniqueUploadPath:
    """Generates a secure UUID-based filename path to prevent path traversal & script-execution.
    Decorated with @deconstructible to allow Django migrations serialization."""
    def __init__(self, prefix):
        self.prefix = prefix

    def __call__(self, instance, filename):
        ext = os.path.splitext(filename)[1].lower()
        return os.path.join(self.prefix, f"{uuid.uuid4()}{ext}")


@deconstructible
class FileSizeValidator:
    """Enforces maximum file size limit in megabytes.
    Decorated with @deconstructible to allow Django migrations serialization."""
    def __init__(self, max_size_mb):
        self.max_size_mb = max_size_mb

    def __call__(self, file):
        if file.size > self.max_size_mb * 1024 * 1024:
            raise ValidationError(f"File size cannot exceed {self.max_size_mb}MB.")


# Safe extensions to mitigate script injection/execution (RCE)
SAFE_DOC_EXTENSIONS = [
    'pdf', 'zip', 'rar', 'doc', 'docx', 'xls', 'xlsx', 
    'ppt', 'pptx', 'txt', 'png', 'jpg', 'jpeg', 'webp', 'mp4', 'avi', 'mov'
]
IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'webp', 'gif']


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    def __str__(self):
        return self.name
        
    class Meta:
        verbose_name_plural = "Categories"

class Course(models.Model):
    DIFFICULTY_CHOICES = [
        ('Beginner', 'Beginner'),
        ('Intermediate', 'Intermediate'),
        ('Advanced', 'Advanced'),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='courses')
    instructor = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES)
    description = models.TextField()
    learning_outcomes = models.TextField(blank=True, help_text="Enter learning outcomes separated by new lines.")
    prerequisites = models.TextField(blank=True)
    thumbnail = models.ImageField(
        upload_to=UniqueUploadPath('course_thumbnails/'), 
        blank=True, 
        null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=IMAGE_EXTENSIONS),
            FileSizeValidator(5)
        ]
    )
    banner = models.ImageField(
        upload_to=UniqueUploadPath('course_banners/'), 
        blank=True, 
        null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=IMAGE_EXTENSIONS),
            FileSizeValidator(5)
        ]
    )
    is_featured = models.BooleanField(default=False)
    is_locked = models.BooleanField(default=False)
    is_free = models.BooleanField(default=False, help_text="Check this to make the course free. Users won't need to pay.")
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.title

    @property
    def current_price(self):
        """What a student pays today: nothing for a free course, else the discount price if there is one."""
        if self.is_free:
            return Decimal(0)
        return self.price if self.discount_price is None else self.discount_price

    @property
    def cover_url(self):
        """The uploaded thumbnail, our own art for this course, or the first hosted video's picture."""
        if self.thumbnail:
            return self.thumbnail.url
        art = f'images/courses/{self.slug}.webp'
        if finders.find(art):
            return static(art)
        lesson = Lesson.objects.filter(
            module__course=self, is_published=True
        ).exclude(hosted_video='').order_by('module__order', 'order', 'id').first()
        return lesson.hosted_poster_url if lesson else ''

    @property
    def total_lessons(self):
        return Lesson.objects.filter(module__course=self).count()

    @property
    def total_duration_hours(self):
        lessons = Lesson.objects.filter(module__course=self)
        total_mins = 0
        for l in lessons:
            try:
                parts = [int(p) for p in l.duration.split(':')]
                if len(parts) == 2:
                    total_mins += parts[0] + parts[1]/60.0
                elif len(parts) == 3:
                    total_mins += parts[0]*60 + parts[1] + parts[2]/60.0
            except:
                pass
        val = round(total_mins / 60.0, 1)
        return val if val > 0 else 0.0

    @property
    def total_resources(self):
        return LessonResource.objects.filter(lesson__module__course=self).count()


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='modules')
    title = models.CharField(max_length=200)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.course.title} - {self.title}"

class Lesson(models.Model):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField(max_length=200)
    video_url = models.URLField(blank=True, help_text="Paste YouTube URL: watch, youtu.be, or embed.")
    hosted_video = models.CharField(
        max_length=200,
        blank=True,
        help_text="Instead of YouTube: an .mp4 inside the static folder, e.g. videos/courses/linux/01.mp4",
    )
    youtube_video_id = models.CharField(max_length=20, blank=True, editable=False)
    duration = models.CharField(max_length=20, help_text="e.g., '10:30'")
    order = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    notes = models.TextField(blank=True, help_text="Internal lesson notes or student-facing notes.")
    resource_file = models.FileField(
        upload_to=UniqueUploadPath('lesson_resources/'), 
        blank=True, 
        null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=SAFE_DOC_EXTENSIONS),
            FileSizeValidator(25)
        ]
    )
    is_preview = models.BooleanField(default=False, help_text="Preview lessons are visible without enrollment.")
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, null=True, blank=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return self.title

    def get_duration_in_minutes(self):
        try:
            parts = [int(p) for p in self.duration.split(':')]
            if len(parts) == 2:
                return parts[0] + parts[1]/60.0
            elif len(parts) == 3:
                return parts[0]*60 + parts[1] + parts[2]/60.0
        except:
            return 0
        return 0

    @property
    def notes_html(self):
        return notes_html(self.notes)

    @property
    def hosted_video_url(self):
        return static(self.hosted_video) if self.hosted_video else ""

    @property
    def hosted_poster_url(self):
        """The picture shown before play: a .jpg with the same name as the video."""
        poster = re.sub(r"\.mp4$", ".jpg", self.hosted_video)
        return static(poster) if poster and finders.find(poster) else ""

    @property
    def picture_url(self):
        """A small picture of this lesson: our own poster, or YouTube's thumbnail."""
        if self.hosted_video:
            return self.hosted_poster_url
        video_id = self.youtube_video_id or self.extract_youtube_id(self.video_url)
        return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg" if video_id else ""

    @property
    def embed_url(self):
        video_id = self.youtube_video_id
        if not video_id and self.video_url:
            video_id = self.extract_youtube_id(self.video_url)
        if video_id and re.match(r"^[a-zA-Z0-9_-]{11}$", video_id):
            return f"https://www.youtube-nocookie.com/embed/{video_id}"
        return ""

    @property
    def youtube_watch_url(self):
        video_id = self.youtube_video_id
        if not video_id and self.video_url:
            video_id = self.extract_youtube_id(self.video_url)
        if video_id and re.match(r"^[a-zA-Z0-9_-]{11}$", video_id):
            return f"https://www.youtube.com/watch?v={video_id}"
        return ""

    @staticmethod
    def extract_youtube_id(url):
        if not url:
            return ""
        raw = url.strip()

        # Direct ID support (11 chars) for admin convenience.
        if re.match(r"^[a-zA-Z0-9_-]{11}$", raw):
            return raw

        parsed = urlparse(raw)
        host = parsed.netloc.lower().replace("www.", "")
        path = parsed.path.strip("/")
        query = parse_qs(parsed.query)

        video_id = ""
        if host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
            if path == "watch":
                video_id = query.get("v", [""])[0]
            elif path.startswith("embed/"):
                video_id = path.split("/", 1)[1].split("/")[0]
            elif path.startswith("shorts/"):
                video_id = path.split("/", 1)[1].split("/")[0]
            elif path.startswith("live/"):
                video_id = path.split("/", 1)[1].split("/")[0]
        elif host == "youtu.be":
            video_id = path.split("/")[0]

        # Strip accidental query fragments that might survive edge cases.
        video_id = video_id.split("?")[0].split("&")[0].strip()
        if re.match(r"^[a-zA-Z0-9_-]{11}$", video_id):
            return video_id
        return ""

    def clean(self):
        super().clean()
        if self.hosted_video:
            if self.video_url:
                raise ValidationError({"hosted_video": "Use a YouTube URL or a hosted video, not both."})
            if not re.fullmatch(r"videos/(?:[\w-]+/)*[\w-]+\.mp4", self.hosted_video):
                raise ValidationError({"hosted_video": "Use a path like videos/courses/linux/01.mp4"})
            if not finders.find(self.hosted_video):
                raise ValidationError({"hosted_video": "There is no such file in the static folder."})
            self.youtube_video_id = ""
            return
        original_url = self.video_url or ""
        video_id = self.extract_youtube_id(self.video_url)
        if not video_id:
            logger.warning("Invalid YouTube URL for lesson '%s': %s", self.title, self.video_url)
            raise ValidationError({"video_url": "Invalid YouTube URL. Use watch, youtu.be, or embed URL."})
        if "shorts/" in original_url.lower():
            logger.info("Detected YouTube Shorts URL for lesson '%s'. Converting to standard embed video ID.", self.title)
        self.youtube_video_id = video_id
        # Normalize stored URL to a safe canonical watch format.
        self.video_url = f"https://www.youtube.com/watch?v={video_id}"

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class LessonResource(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='resources')
    title = models.CharField(max_length=200)
    file = models.FileField(
        upload_to=UniqueUploadPath('lesson_resources/'), 
        blank=True, 
        null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=SAFE_DOC_EXTENSIONS),
            FileSizeValidator(25)
        ]
    )
    external_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if not self.file and not self.external_url:
            raise ValidationError("Add a file or external URL for the resource.")

    def __str__(self):
        return f"{self.lesson.title} - {self.title}"

class Enrollment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='enrollments')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    enrolled_at = models.DateTimeField(auto_now_add=True)
    progress = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    
    last_accessed_lesson = models.ForeignKey(Lesson, on_delete=models.SET_NULL, null=True, blank=True)
    last_accessed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'course')

    def __str__(self):
        return f"{self.user.username} enrolled in {self.course.title}"

def new_certificate_number():
    # No 0/O or 1/I/L, so a number can be read out or typed without mistakes
    return 'TF-' + get_random_string(8, 'ABCDEFGHJKMNPQRSTUVWXYZ23456789')


class Certificate(models.Model):
    """Given once per student and course. It stays valid if lessons are added later or they unenroll."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='certificates')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='certificates')
    number = models.CharField(max_length=20, unique=True, default=new_certificate_number, editable=False)
    issued_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('user', 'course')
        ordering = ['-issued_at']

    def __str__(self):
        return f"{self.number}: {self.user.username}, {self.course.title}"

    @classmethod
    def issue(cls, user, course):
        """Returns (certificate, created), dated when the last lesson was finished."""
        finished = UserLessonProgress.objects.filter(
            user=user, lesson__module__course=course, is_completed=True
        ).aggregate(models.Max('completed_at'))['completed_at__max']
        return cls.objects.get_or_create(
            user=user, course=course, defaults={'issued_at': finished or timezone.now()}
        )

    @property
    def data_id(self):
        return f'cert-{self.pk}'

    @property
    def data(self):
        """Everything static/js/certificate.js needs to draw it. The tape shows the lessons they finished."""
        lessons = Lesson.objects.filter(
            module__course=self.course, is_published=True
        ).order_by('module__order', 'order', 'id')
        finished = lessons.filter(user_progresses__user=self.user, user_progresses__is_completed=True)
        date = timezone.localtime(self.issued_at, ZoneInfo(settings.LIVE_CLASS_TIME_ZONE))
        return {
            'name': self.user.get_full_name() or self.user.username,
            'course': self.course.title,
            'date': f'{date.day} {date:%B %Y}',
            'number': self.number,
            'cover': self.course.cover_url,
            'lessons': [{'title': l.title, 'picture': l.picture_url} for l in (finished or lessons)],
        }


class CourseReview(models.Model):
    """One per student and course, written after finishing it. Staff can hide one in the admin."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='course_reviews')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(max_length=1000, blank=True)
    is_visible = models.BooleanField(default=True, help_text="Untick to hide this review from the course page.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'course')
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.rating}/5 from {self.user.username}, {self.course.title}"

    @staticmethod
    def allowed(user, course):
        """Only people who finished the course, also if lessons were added later."""
        return user.is_authenticated and (
            Certificate.objects.filter(user=user, course=course).exists()
            or Enrollment.objects.filter(user=user, course=course, progress=100).exists()
        )

    @staticmethod
    def public_name(user):
        """First name and last initial. A username can be an email address, so only its first part is shown."""
        if user.first_name:
            return f'{user.first_name} {user.last_name[:1]}.' if user.last_name else user.first_name
        return user.username.split('@')[0]

    @property
    def author(self):
        return self.public_name(self.user)

    @property
    def percent(self):
        return self.rating * 20


class LiveClass(models.Model):
    """A scheduled Google Meet or Zoom class for the students of one course."""
    JOIN_OPENS_BEFORE = timedelta(minutes=10)
    JOIN_CLOSES_AFTER = timedelta(minutes=30)  # Classes often run over
    MAX_DURATION_MINUTES = 480

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='live_classes')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveIntegerField(
        default=60, validators=[MinValueValidator(5), MaxValueValidator(MAX_DURATION_MINUTES)]
    )
    meeting_url = models.URLField(max_length=500, validators=[URLValidator(schemes=['https'])])
    recording_url = models.URLField(max_length=500, blank=True, validators=[URLValidator(schemes=['https'])])
    is_cancelled = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True, help_text="Set when staff mark the class as complete.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['starts_at']
        verbose_name_plural = 'Live classes'

    def __str__(self):
        return self.title

    @classmethod
    def current(cls, **filters):
        """Classes that have not finished yet, soonest first."""
        longest = timedelta(minutes=cls.MAX_DURATION_MINUTES) + cls.JOIN_CLOSES_AFTER
        classes = cls.objects.filter(
            starts_at__gt=timezone.now() - longest, **filters
        ).select_related('course')
        return [c for c in classes if not c.is_over]

    @classmethod
    def for_students(cls, **filters):
        """Current classes, then those completed in the last day, so students see that a class is done."""
        done = cls.objects.filter(
            completed_at__gt=timezone.now() - timedelta(days=1), is_cancelled=False, **filters
        ).select_related('course').order_by('-completed_at')
        return cls.current(**filters) + list(done)

    @property
    def local_starts_at(self):
        # Naive on purpose: templates convert aware times back to TIME_ZONE.
        return timezone.make_naive(self.starts_at, ZoneInfo(settings.LIVE_CLASS_TIME_ZONE))

    @property
    def join_opens_at(self):
        return self.starts_at - self.JOIN_OPENS_BEFORE

    @property
    def join_closes_at(self):
        return self.starts_at + timedelta(minutes=self.duration_minutes) + self.JOIN_CLOSES_AFTER

    @property
    def is_over(self):
        return self.completed_at is not None or timezone.now() >= self.join_closes_at

    @property
    def can_complete(self):
        """Not before the meeting opens, so a class still to come can't be completed by accident."""
        return not self.is_cancelled and self.completed_at is None and self.join_opens_at <= timezone.now()

    @property
    def can_join(self):
        return not self.is_cancelled and not self.is_over and self.join_opens_at <= timezone.now()

    @property
    def seconds_until_join(self):
        return max(0, int((self.join_opens_at - timezone.now()).total_seconds()))


class UserLessonProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='lesson_progresses')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='user_progresses')
    is_completed = models.BooleanField(default=False)
    watched_seconds = models.PositiveIntegerField(default=0)
    last_watched = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'lesson')

    def __str__(self):
        return f"{self.user.username} - {self.lesson.title} - {self.is_completed}"

class CourseAccess(models.Model):
    email = models.EmailField()
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('email', 'course')

    def __str__(self):
        return f"{self.email} -> {self.course.title}"
