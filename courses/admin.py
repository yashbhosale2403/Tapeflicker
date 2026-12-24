from django.contrib import admin
from .models import Certificate, Category, Course, CourseReview, Module, Lesson, LessonResource, Enrollment, UserLessonProgress, CourseAccess, LiveClass

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('title', 'instructor', 'price', 'is_free', 'difficulty')
    list_filter = ('category', 'difficulty', 'is_free')
    search_fields = ('title', 'instructor')
    prepopulated_fields = {'slug': ('title',)}
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'slug', 'category', 'instructor', 'difficulty')
        }),
        ('Pricing & Access (FREE COURSE BUTTON)', {
            'fields': ('price', 'discount_price', 'is_free', 'is_locked'),
            'description': 'Check "Is free" to allow users to enroll directly without paying.'
        }),
        ('Details & Media', {
            'fields': ('description', 'learning_outcomes', 'prerequisites', 'thumbnail', 'banner', 'is_featured')
        }),
    )

@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'order')
    list_filter = ('course',)
    ordering = ('course', 'order')

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ('title', 'module', 'duration', 'order', 'is_preview', 'is_published')
    list_filter = ('module__course', 'is_preview', 'is_published')
    ordering = ('module__course', 'module', 'order')
    search_fields = ('title', 'module__title', 'module__course__title', 'youtube_video_id')
    fields = (
        'module',
        'title',
        'video_url',
        'hosted_video',
        'duration',
        'order',
        'description',
        'notes',
        'resource_file',
        'is_preview',
        'is_published',
    )

@admin.register(LessonResource)
class LessonResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'lesson', 'created_at')
    search_fields = ('title', 'lesson__title', 'lesson__module__course__title')
    list_filter = ('lesson__module__course',)

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('user', 'course', 'progress', 'is_active', 'enrolled_at')
    list_filter = ('is_active', 'course')
    search_fields = ('user__username', 'user__email', 'course__title')

@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ('number', 'user', 'course', 'issued_at')
    list_filter = ('course',)
    search_fields = ('number', 'user__username', 'user__email', 'user__first_name', 'user__last_name')
    readonly_fields = ('number',)

@admin.register(CourseReview)
class CourseReviewAdmin(admin.ModelAdmin):
    list_display = ('course', 'user', 'rating', 'text', 'is_visible', 'created_at')
    list_editable = ('is_visible',)
    list_filter = ('is_visible', 'rating', 'course')
    search_fields = ('text', 'user__username', 'user__email', 'course__title')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(LiveClass)
class LiveClassAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'starts_at', 'duration_minutes', 'is_cancelled')
    list_filter = ('course', 'is_cancelled')
    search_fields = ('title', 'course__title')

@admin.register(UserLessonProgress)
class UserLessonProgressAdmin(admin.ModelAdmin):
    list_display = ('user', 'lesson', 'is_completed', 'watched_seconds', 'last_watched', 'completed_at')
    list_filter = ('is_completed', 'lesson__module__course')
    search_fields = ('user__username', 'lesson__title')

@admin.register(CourseAccess)
class CourseAccessAdmin(admin.ModelAdmin):
    list_display = ('email', 'course', 'granted_at')
    search_fields = ('email', 'course__title')
