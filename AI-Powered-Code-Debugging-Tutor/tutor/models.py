from django.conf import settings
from django.db import models
import hashlib
import json

class CodeSubmission(models.Model):
    class Language(models.TextChoices):
        PYTHON = "python", "Python"
        C = "c", "C"
        CPP = "cpp", "C++"
        JAVA = "java", "Java"
        JAVASCRIPT = "javascript", "JavaScript"

    # Nullable only so records created before accounts existed can remain in the database.
    # New submissions are always assigned to the signed-in user by the view.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="code_submissions",
        null=True,
        blank=True,
    )
    last_run_results = models.JSONField(default=dict, blank=True)
    last_run_fingerprint = models.CharField(max_length=64, blank=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    title = models.CharField(max_length=120)
    language = models.CharField(max_length=20, choices=Language.choices)
    code = models.TextField()
    test_cases = models.TextField(blank=True, help_text="One test case per line, or any notes about the expected behavior.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def current_execution_fingerprint(self):
        cases = list(
            self.test_cases_list.order_by("id").values(
                "input_data",
                "expected_output",
            )
        )
        data = {
            "language": self.language,
            "code": self.code,
            "test_cases": cases,
        }
        encoded = json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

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


class StudentLearningProfile(models.Model):
    class ExperienceLevel(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    class HintStyle(models.TextChoices):
        QUESTIONS = "questions", "Ask me questions first"
        SMALL_STEPS = "small_steps", "Give me small steps"
        CONCISE = "concise", "Keep hints concise"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learning_profile",
    )
    learning_goal = models.CharField(max_length=300, blank=True)
    experience_level = models.CharField(
        max_length=20,
        choices=ExperienceLevel.choices,
        default=ExperienceLevel.BEGINNER,
    )
    hint_style = models.CharField(
        max_length=20,
        choices=HintStyle.choices,
        default=HintStyle.QUESTIONS,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Learning profile for {self.user.username}"


class TutorInteraction(models.Model):
    class Feedback(models.TextChoices):
        HELPFUL = "helpful", "Helpful"
        SIMPLER = "simpler", "Make the next hint simpler"
        STILL_STUCK = "still_stuck", "I am still stuck"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tutor_interactions",
    )
    submission = models.ForeignKey(
        CodeSubmission,
        on_delete=models.CASCADE,
        related_name="tutor_interactions",
    )
    code_fingerprint = models.CharField(max_length=64)
    parser_notes = models.TextField(blank=True)
    run_results = models.JSONField(default=list, blank=True)
    tutor_hint = models.TextField()
    feedback = models.CharField(
        max_length=20,
        choices=Feedback.choices,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Tutor interaction for {self.submission.title} ({self.user.username})"

class TutorChatMessage(models.Model):
    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        TUTOR = "tutor", "Tutor"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tutor_chat_messages",
    )
    submission = models.ForeignKey(
        CodeSubmission,
        on_delete=models.CASCADE,
        related_name="chat_messages",
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.get_role_display()} message for {self.submission.title}"

