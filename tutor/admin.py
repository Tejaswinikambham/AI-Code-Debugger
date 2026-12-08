from django.contrib import admin

from .models import CodeSubmission, SubmissionFolder, TutorChatMessage


@admin.register(CodeSubmission)
class CodeSubmissionAdmin(admin.ModelAdmin):
    list_display = ("title", "language", "user", "folder", "created_at")
    list_filter = ("language", "created_at")
    search_fields = ("title", "code")


@admin.register(SubmissionFolder)
class SubmissionFolderAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "created_at")
    search_fields = ("name", "description", "user__username")


@admin.register(TutorChatMessage)
class TutorChatMessageAdmin(admin.ModelAdmin):
    list_display = ("role", "user", "submission", "folder", "created_at")
    list_filter = ("role", "created_at")
    search_fields = ("content", "user__username", "submission__title", "folder__name")
