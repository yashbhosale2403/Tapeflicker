from django.urls import path
from . import views

app_name = "chat"

urlpatterns = [
    path("", views.chat_hub, name="hub"),
    path("course/<int:course_id>/", views.course_chat_room, name="course_room"),
    path("course/<int:course_id>/new/", views.new_messages, name="new_messages"),
    path("course/<int:course_id>/send/", views.send_message, name="send_message"),
    path("course/<int:course_id>/<int:message_id>/<slug:action>/", views.change_message, name="change_message"),
    path("file/<int:message_id>/", views.attachment, name="attachment"),
    path("report/<int:message_id>/", views.report_message, name="report_message"),
]
