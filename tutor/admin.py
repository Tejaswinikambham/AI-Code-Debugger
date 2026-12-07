from django.contrib import admin

from .models import CodeSubmission


@admin.register(CodeSubmission)
class CodeSubmissionAdmin(admin.ModelAdmin):
    list_display = ("title", "language", "user", "created_at")
    list_filter = ("language", "created_at")
    search_fields = ("title", "code")
