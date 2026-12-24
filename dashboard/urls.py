from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_home, name='home'),
    path('settings/', views.settings_view, name='settings'),
    path('certificates/', views.certificates_view, name='certificates'),
    path('certificates/<str:number>/', views.certificate_view, name='certificate'),
    path('analytics/', views.empty_state_view, {'title': 'Analytics'}, name='analytics'),
    path('unenroll/<int:enrollment_id>/', views.delete_enrollment, name='delete_enrollment'),
]
