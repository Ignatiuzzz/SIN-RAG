from django.urls import path
from tributario import views

urlpatterns = [
    path("api/health/", views.health),
    path("api/session/", views.session),
    path("api/login/", views.sign_in),
    path("api/logout/", views.sign_out),
    path("api/query/", views.ask),
    path("api/transcribe/", views.transcribe),
    path("api/documents/", views.documents),
    path("api/documents/<int:doc>/", views.edit_document),
    path("api/documents/<int:doc>/versions/", views.add_version),
    path("api/versions/<int:pk>/", views.edit_version),
    path("api/versions/<int:pk>/process/", views.enqueue),
    path("api/supervision/", views.supervision),
]
