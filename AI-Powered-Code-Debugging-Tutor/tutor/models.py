from django.conf import settings
from django.db import models


class CodeSubmission(models.Model):
    class Language(models.TextChoices):
        PYTHON = "python", "Python"
        JAVASCRIPT = "javascript", "JavaScript"
        JAVA = "java", "Java"
        CPP = "cpp", "C++"

    # Nullable only so records created before accounts existed can remain in the database.
    # New submissions are always assigned to the signed-in user by the view.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="code_submissions",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=120)
    language = models.CharField(max_length=20, choices=Language.choices)
    code = models.TextField()
    test_cases = models.TextField(blank=True, help_text="One test case per line, or any notes about the expected behavior.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class SubmissionTestCase(models.Model):
    submission = models.ForeignKey(
        CodeSubmission,
        on_delete=models.CASCADE,
        related_name="test_cases_list",
    )
    input_data = models.TextField(blank=True)
    expected_output = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Test case for {self.submission.title}"
