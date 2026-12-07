import logging
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils import timezone

from .code_runner import run_submission
from .forms import (
    CodeSubmissionForm,
    StudentCreationForm,
    StudentLearningProfileForm,
    SubmissionTestCaseFormSet,
)
from .models import CodeSubmission, StudentLearningProfile, TutorChatMessage

logger = logging.getLogger(__name__)
def _submission_detail_context(request, submission, **extra):
    """Build the shared context used on the submission detail page."""
    profile, _ = StudentLearningProfile.objects.get_or_create(user=request.user)

    context = {
        "submission": submission,
        "profile_form": StudentLearningProfileForm(instance=profile),
        "chat_messages": TutorChatMessage.objects.filter(
            user=request.user,
            submission=submission,
        ),
    }
    context.update(extra)
    return context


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
    submissions = CodeSubmission.objects.filter(
        user=request.user
    ).order_by("-created_at")

    return render(
        request,
        "tutor/submission_list.html",
        {"submissions": submissions},
    )


@login_required
def submission_create(request):
    if request.method == "POST":
        form = CodeSubmissionForm(request.POST)
        test_case_formset = SubmissionTestCaseFormSet(
            request.POST,
            prefix="test_cases",
        )

        if form.is_valid() and test_case_formset.is_valid():
            submission = form.save(commit=False)
            submission.user = request.user
            submission.save()

            test_case_formset.instance = submission
            test_case_formset.save()

            return redirect("submission_detail", pk=submission.pk)
    else:
        form = CodeSubmissionForm()
        test_case_formset = SubmissionTestCaseFormSet(
            prefix="test_cases",
        )

    return render(
        request,
        "tutor/submission_form.html",
        {
            "form": form,
            "test_case_formset": test_case_formset,
        },
    )


@login_required
def submission_detail(request, pk):
    submission = get_object_or_404(
        CodeSubmission,
        pk=pk,
        user=request.user,
    )

    return render(
        request,
        "tutor/submission_detail.html",
        _submission_detail_context(request, submission),
    )


@login_required
def submission_edit(request, pk):
    submission = get_object_or_404(
        CodeSubmission,
        pk=pk,
        user=request.user,
    )

    if request.method == "POST":
        form = CodeSubmissionForm(request.POST, instance=submission)
        test_case_formset = SubmissionTestCaseFormSet(
            request.POST,
            instance=submission,
            prefix="test_cases",
        )

        if form.is_valid() and test_case_formset.is_valid():
            form.save()
            test_case_formset.save()
            return redirect("submission_detail", pk=submission.pk)
    else:
        form = CodeSubmissionForm(instance=submission)
        test_case_formset = SubmissionTestCaseFormSet(
            instance=submission,
            prefix="test_cases",
        )

    return render(
        request,
        "tutor/submission_edit.html",
        {
            "form": form,
            "submission": submission,
            "test_case_formset": test_case_formset,
        },
    )


@login_required
def submission_delete(request, pk):
    submission = get_object_or_404(
        CodeSubmission,
        pk=pk,
        user=request.user,
    )

    if request.method == "POST":
        submission.delete()
        return redirect("home")

    return render(
        request,
        "tutor/submission_confirm_delete.html",
        {"submission": submission},
    )


@login_required
@require_POST
def submission_run(request, pk):
    submission = get_object_or_404(
        CodeSubmission,
        pk=pk,
        user=request.user,
    )

    test_cases = list(
        submission.test_cases_list.values(
            "input_data",
            "expected_output",
        )
    )
    run_results = run_submission(
        submission.language,
        submission.code,
        test_cases,
    )
    submission.last_run_results = run_results
    submission.last_run_fingerprint = submission.current_execution_fingerprint()
    submission.last_run_at = timezone.now()
    submission.save(update_fields=[
        "last_run_results",
        "last_run_fingerprint",
        "last_run_at",
    ])

    context = _submission_detail_context(
        request,
        submission,
        run_results=run_results.get("results", []),
        run_error=run_results.get("infrastructure_error", ""),
    )

    return render(request, "tutor/submission_detail.html", context)


@login_required
@require_POST
def submission_profile_save(request, pk):
    submission = get_object_or_404(
        CodeSubmission,
        pk=pk,
        user=request.user,
    )
    profile, _ = StudentLearningProfile.objects.get_or_create(
        user=request.user,
    )
    profile_form = StudentLearningProfileForm(
        request.POST,
        instance=profile,
    )

    if profile_form.is_valid():
        profile_form.save()
        return redirect("submission_detail", pk=submission.pk)

    context = _submission_detail_context(
        request,
        submission,
        profile_form=profile_form,
    )

    return render(request, "tutor/submission_detail.html", context)


@login_required
@require_POST
def submission_chat(request, pk):
    submission = get_object_or_404(
        CodeSubmission,
        pk=pk,
        user=request.user,
    )
    question = request.POST.get("message", "").strip()
    profile, _ = StudentLearningProfile.objects.get_or_create(
        user=request.user,
    )

    if not question:
        context = _submission_detail_context(
            request,
            submission,
            chat_error="Type a message before sending.",
        )
        return render(request, "tutor/submission_detail.html", context)

    if len(question) > 4000:
        context = _submission_detail_context(
            request,
            submission,
            chat_error="Keep each message under 4,000 characters.",
        )
        return render(request, "tutor/submission_detail.html", context)

    # Give Ollama the most recent messages so it can follow the conversation.
    history = list(
        TutorChatMessage.objects.filter(
            user=request.user,
            submission=submission,
        ).order_by("-created_at")[:12]
    )
    history.reverse()
    # Use recent conversations from this student's other submissions as context.
    recent_other_messages = list(
        TutorChatMessage.objects.filter(user=request.user)
        .exclude(submission=submission)
        .select_related("submission")
        .order_by("-created_at")[:10]
    )
    recent_other_messages.reverse()

    prior_chat_context = [
        {
            "submission": item.submission.title[:100],
            "language": item.submission.get_language_display(),
            "speaker": item.get_role_display(),
            "message": item.content[:500],
        }
        for item in recent_other_messages
    ]

    # Include only previous run results that still match their saved code and tests.
    prior_run_context = []
    prior_submissions = (
        CodeSubmission.objects.filter(
            user=request.user,
            last_run_at__isnull=False,
        )
        .exclude(pk=submission.pk)
        .order_by("-last_run_at")[:5]
    )

    for previous in prior_submissions:
        if previous.last_run_fingerprint != previous.current_execution_fingerprint():
            continue

        run_data = previous.last_run_results or {}
        prior_run_context.append({
            "submission": previous.title[:100],
            "language": previous.get_language_display(),
            "results": [
                {
                    "status": result.get("status", "unknown"),
                    "output": str(result.get("output", ""))[:500],
                    "error": str(result.get("error", ""))[:500],
                }
                for result in run_data.get("results", [])[:5]
            ],
        })

    learning_history = {
        "recent_chats": prior_chat_context,
        "recent_run_summaries": prior_run_context,
    }

    try:
        from .chat_service import generate_tutor_reply

        reply = generate_tutor_reply(
            submission=submission,
            profile=profile,
            history=history,
            question=question,
        )

        TutorChatMessage.objects.create(
            user=request.user,
            submission=submission,
            role=TutorChatMessage.Role.STUDENT,
            content=question,
        )
        TutorChatMessage.objects.create(
            user=request.user,
            submission=submission,
            role=TutorChatMessage.Role.TUTOR,
            content=reply,
        )

        return redirect("submission_detail", pk=submission.pk)

    except Exception:
        logger.exception(
            "Tutor chat failed for submission %s",
            submission.pk,
        )

        context = _submission_detail_context(
            request,
            submission,
            chat_error=(
                "The tutor could not reply. Check that Ollama is running "
                "and the selected model is installed."
            ),
        )
        return render(request, "tutor/submission_detail.html", context)