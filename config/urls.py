from django.contrib.auth import views as auth_views
from django.contrib import admin
from django.urls import path

from tutor import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/signup/", views.signup, name="signup"),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/password-reset/", auth_views.PasswordResetView.as_view(
        template_name="registration/password_reset_form.html",
        email_template_name="registration/password_reset_email.html",
        subject_template_name="registration/password_reset_subject.txt",
    ), name="password_reset"),
    path("accounts/password-reset/done/", auth_views.PasswordResetDoneView.as_view(
        template_name="registration/password_reset_done.html",
    ), name="password_reset_done"),
    path("accounts/reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/password_reset_confirm.html",
    ), name="password_reset_confirm"),
    path("accounts/reset/done/", auth_views.PasswordResetCompleteView.as_view(
        template_name="registration/password_reset_complete.html",
    ), name="password_reset_complete"),
    path("", views.submission_list, name="home"),
    path("folders/new/", views.folder_create, name="folder_create"),
    path("folders/<int:pk>/problems/", views.folder_problems, name="folder_problems"),
    path("folders/<int:pk>/", views.folder_detail, name="folder_detail"),
    path("folders/<int:pk>/chat/", views.folder_chat, name="folder_chat"),
    path("folders/<int:pk>/delete/", views.folder_delete, name="folder_delete"),
    path("submit/", views.submission_create, name="submission_create"),
    path("submissions/<int:pk>/", views.submission_detail, name="submission_detail"),
    path("submissions/<int:pk>/edit/", views.submission_edit, name="submission_edit"),
    path("submissions/<int:pk>/delete/", views.submission_delete, name="submission_delete"),
    path("submissions/<int:pk>/run/", views.submission_run, name="submission_run"),
    path("submissions/<int:pk>/chat/", views.submission_chat, name="submission_chat"),
    path("submissions/<int:pk>/tutor/profile/", views.submission_profile_save, name="submission_profile_save"),
]
