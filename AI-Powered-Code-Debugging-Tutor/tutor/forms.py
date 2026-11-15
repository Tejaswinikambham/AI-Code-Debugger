from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.forms import BaseInlineFormSet, inlineformset_factory

from .models import CodeSubmission, SubmissionTestCase


class StudentCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email


class CodeSubmissionForm(forms.ModelForm):
    class Meta:
        model = CodeSubmission
        fields = ["title", "language", "code", "test_cases"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "For example: Two Sum"}),
            "code": forms.Textarea(attrs={"rows": 16, "spellcheck": "false", "placeholder": "Paste or write your code here…"}),
            "test_cases": forms.Textarea(attrs={"rows": 5, "placeholder": "Example: input: [2, 7], target: 9 → expected: [0, 1]"}),
        }
        help_texts = {"test_cases": "Optional notes that do not fit into the structured input and output fields."}

    def clean_code(self):
        code = self.cleaned_data["code"]
        if not code.strip():
            raise forms.ValidationError("Add some code before saving your submission.")
        if len(code) > 50_000:
            raise forms.ValidationError("Code must be 50,000 characters or fewer.")
        return code


class BaseSubmissionTestCaseFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        for form in self.forms:
            if not hasattr(form, "cleaned_data") or form.cleaned_data.get("DELETE"):
                continue
            input_data = form.cleaned_data.get("input_data", "").strip()
            expected_output = form.cleaned_data.get("expected_output", "").strip()
            if bool(input_data) != bool(expected_output):
                raise ValidationError("For each test case, provide both input and expected output.")


SubmissionTestCaseFormSet = inlineformset_factory(
    CodeSubmission,
    SubmissionTestCase,
    fields=("input_data", "expected_output"),
    widgets={
        "input_data": forms.Textarea(attrs={"rows": 2, "placeholder": "Input passed to your program"}),
        "expected_output": forms.Textarea(attrs={"rows": 2, "placeholder": "Output you expect"}),
    },
    formset=BaseSubmissionTestCaseFormSet,
    extra=1,
    can_delete=True,
    max_num=10,
    validate_max=True,
)
