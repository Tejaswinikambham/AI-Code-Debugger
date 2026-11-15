from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CodeSubmissionForm, StudentCreationForm, SubmissionTestCaseFormSet
from .models import CodeSubmission


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = StudentCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def submission_list(request):
    submissions = CodeSubmission.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "tutor/submission_list.html", {"submissions": submissions})


@login_required
def submission_create(request):
    if request.method == "POST":
        form = CodeSubmissionForm(request.POST)
        test_case_formset = SubmissionTestCaseFormSet(request.POST, prefix="test_cases")
        if form.is_valid() and test_case_formset.is_valid():
            submission = form.save(commit=False)
            submission.user = request.user
            submission.save()
            test_case_formset.instance = submission
            test_case_formset.save()
            return redirect("submission_detail", pk=submission.pk)
    else:
        form = CodeSubmissionForm()
        test_case_formset = SubmissionTestCaseFormSet(prefix="test_cases")
    return render(request, "tutor/submission_form.html", {"form": form, "test_case_formset": test_case_formset})


@login_required
def submission_detail(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    return render(request, "tutor/submission_detail.html", {"submission": submission})


@login_required
def submission_edit(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    if request.method == "POST":
        form = CodeSubmissionForm(request.POST, instance=submission)
        test_case_formset = SubmissionTestCaseFormSet(
            request.POST, instance=submission, prefix="test_cases"
        )
        if form.is_valid() and test_case_formset.is_valid():
            form.save()
            test_case_formset.save()
            return redirect("submission_detail", pk=submission.pk)
    else:
        form = CodeSubmissionForm(instance=submission)
        test_case_formset = SubmissionTestCaseFormSet(instance=submission, prefix="test_cases")
    return render(request, "tutor/submission_edit.html", {
        "form": form,
        "submission": submission,
        "test_case_formset": test_case_formset,
    })


@login_required
def submission_delete(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    if request.method == "POST":
        submission.delete()
        return redirect("home")
    return render(request, "tutor/submission_confirm_delete.html", {"submission": submission})
