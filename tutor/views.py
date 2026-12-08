import logging

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .code_runner import run_submission
from .forms import (
    CodeSubmissionForm,
    StudentCreationForm,
    StudentLearningProfileForm,
    SubmissionFolderForm,
    SubmissionTestCaseFormSet,
)
from .models import (
    CodeSubmission,
    StudentLearningProfile,
    SubmissionFolder,
    SubmissionTestCase,
    TutorChatMessage,
)

logger = logging.getLogger(__name__)


def _submission_detail_context(request, submission, **extra):
    profile, _ = StudentLearningProfile.objects.get_or_create(user=request.user)
    messages = TutorChatMessage.objects.filter(user=request.user)
    if submission.folder_id:
        messages = messages.filter(folder_id=submission.folder_id)
    else:
        messages = messages.filter(submission=submission, folder__isnull=True)

    context = {
        "submission": submission,
        "profile_form": StudentLearningProfileForm(instance=profile),
        "chat_messages": messages.select_related("submission"),
    }
    context.update(extra)
    return context


def _current_run_results(submission):
    if (
        submission.last_run_fingerprint
        and submission.last_run_fingerprint
        == submission.current_execution_fingerprint()
    ):
        return submission.last_run_results or {}
    return {}


def _learning_history(request, current_submission):
    recent_messages = list(
        TutorChatMessage.objects.filter(user=request.user)
        .exclude(submission=current_submission)
        .select_related("submission")
        .order_by("-created_at")[:10]
    )
    recent_messages.reverse()

    recent_chats = [
        {
            "submission": message.submission.title[:100],
            "language": message.submission.get_language_display(),
            "speaker": message.get_role_display(),
            "message": message.content[:500],
        }
        for message in recent_messages
    ]

    recent_runs = []
    other_submissions = (
        CodeSubmission.objects.filter(
            user=request.user,
            last_run_at__isnull=False,
        )
        .exclude(pk=current_submission.pk)
        .order_by("-last_run_at")[:5]
    )
    for submission in other_submissions:
        run_data = _current_run_results(submission)
        if not run_data:
            continue
        recent_runs.append({
            "submission": submission.title[:100],
            "language": submission.get_language_display(),
            "results": [
                {
                    "status": result.get("status", "unknown"),
                    "output": str(result.get("output", ""))[:500],
                    "error": str(result.get("error", ""))[:500],
                }
                for result in run_data.get("results", [])[:5]
            ],
        })

    return {
        "recent_chats": recent_chats,
        "recent_run_summaries": recent_runs,
    }


def _run_chat_turn(request, submission, question, folder=None):
    from .agents import TutorWorkflowError, run_tutor_chat

    profile, _ = StudentLearningProfile.objects.get_or_create(user=request.user)
    if folder:
        conversation = TutorChatMessage.objects.filter(
            user=request.user,
            folder=folder,
        )
    else:
        conversation = TutorChatMessage.objects.filter(
            user=request.user,
            submission=submission,
            folder__isnull=True,
        )

    recent = list(conversation.order_by("-created_at")[:12])
    recent.reverse()
    conversation_history = [
        {"role": item.role, "content": item.content}
        for item in recent
    ]

    folder_submissions = []
    if folder:
        folder_submissions = list(
            folder.submissions.filter(user=request.user)
            .order_by("created_at")
            .values("title", "language")[:20]
        )

    state = {
        "folder_name": folder.name if folder else "Independent submission",
        "folder_submissions": folder_submissions,
        "submission_title": submission.title,
        "language": submission.get_language_display(),
        "code": submission.code,
        "test_cases": list(
            submission.test_cases_list.values("input_data", "expected_output")
        ),
        "run_results": _current_run_results(submission),
        "question": question,
        "learner_profile": {
            "experience_level": profile.get_experience_level_display(),
            "learning_goal": profile.learning_goal or "Not specified",
            "hint_style": profile.get_hint_style_display(),
        },
        "conversation_history": conversation_history,
        "learning_history": _learning_history(request, submission),
    }

    try:
        answer = run_tutor_chat(state).get("answer", "").strip()
    except TutorWorkflowError:
        raise
    except Exception as error:
        logger.exception("Tutor chat failed for submission %s", submission.pk)
        raise TutorWorkflowError(
            "The tutor could not reply. Check Ollama and the Django terminal."
        ) from error

    if not answer:
        raise TutorWorkflowError("The tutor returned an empty reply. Please try again.")

    TutorChatMessage.objects.create(
        user=request.user,
        submission=submission,
        folder=folder,
        role=TutorChatMessage.Role.STUDENT,
        content=question,
    )
    TutorChatMessage.objects.create(
        user=request.user,
        submission=submission,
        folder=folder,
        role=TutorChatMessage.Role.TUTOR,
        content=answer,
    )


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
    folders = (
        SubmissionFolder.objects.filter(user=request.user)
        .annotate(submission_count=Count("submissions"))
    )
    independent_submissions = CodeSubmission.objects.filter(
        user=request.user,
        folder__isnull=True,
    ).order_by("-created_at")
    return render(request, "tutor/submission_list.html", {
        "folders": folders,
        "submissions": independent_submissions,
    })


@login_required
def folder_problems(request, pk):
    folder = get_object_or_404(SubmissionFolder, pk=pk, user=request.user)
    submissions = folder.submissions.filter(user=request.user).order_by("-created_at")
    return render(request, "tutor/folder_problems.html", {
        "folder": folder,
        "submissions": submissions,
    })


@login_required
def submission_create(request):
    initial = {}
    folder_id = request.GET.get("folder")
    if folder_id:
        folder = get_object_or_404(
            SubmissionFolder,
            pk=folder_id,
            user=request.user,
        )
        initial["folder"] = folder

    if request.method == "POST":
        form = CodeSubmissionForm(request.POST, user=request.user)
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
        form = CodeSubmissionForm(user=request.user, initial=initial)
        test_case_formset = SubmissionTestCaseFormSet(prefix="test_cases")

    return render(request, "tutor/submission_form.html", {
        "form": form,
        "test_case_formset": test_case_formset,
    })


@login_required
def submission_detail(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    context = _submission_detail_context(request, submission)
    context["run_results"] = _current_run_results(submission).get("results", [])
    return render(request, "tutor/submission_detail.html", context)


@login_required
def submission_edit(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    if request.method == "POST":
        form = CodeSubmissionForm(request.POST, instance=submission, user=request.user)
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
        form = CodeSubmissionForm(instance=submission, user=request.user)
        test_case_formset = SubmissionTestCaseFormSet(
            instance=submission,
            prefix="test_cases",
        )
    return render(request, "tutor/submission_edit.html", {
        "form": form,
        "submission": submission,
        "test_case_formset": test_case_formset,
    })


@login_required
def submission_delete(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    if request.method == "POST":
        if submission.folder_id:
            TutorChatMessage.objects.filter(
                user=request.user,
                folder_id=submission.folder_id,
                submission=submission,
            ).update(submission=None)
        else:
            TutorChatMessage.objects.filter(
                user=request.user,
                submission=submission,
                folder__isnull=True,
            ).delete()
        submission.delete()
        return redirect("home")
    return render(request, "tutor/submission_confirm_delete.html", {
        "submission": submission,
    })


@login_required
@require_POST
def submission_run(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    test_cases = list(
        submission.test_cases_list.values("input_data", "expected_output")
    )
    run_results = run_submission(submission.language, submission.code, test_cases)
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
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    profile, _ = StudentLearningProfile.objects.get_or_create(user=request.user)
    form = StudentLearningProfileForm(request.POST, instance=profile)
    if form.is_valid():
        form.save()
        return redirect("submission_detail", pk=submission.pk)
    return render(request, "tutor/submission_detail.html", _submission_detail_context(
        request,
        submission,
        profile_form=form,
    ))


def _valid_chat_question(request):
    question = request.POST.get("message", "").strip()
    if not question:
        return None, "Type a message before sending."
    if len(question) > 4000:
        return None, "Keep each message under 4,000 characters."
    return question, ""


@login_required
@require_POST
def submission_chat(request, pk):
    submission = get_object_or_404(CodeSubmission, pk=pk, user=request.user)
    if submission.folder_id:
        return redirect("folder_detail", pk=submission.folder_id)

    question, error = _valid_chat_question(request)
    if error:
        return render(request, "tutor/submission_detail.html", _submission_detail_context(
            request, submission, chat_error=error,
        ))

    try:
        _run_chat_turn(request, submission, question)
        return redirect("submission_detail", pk=submission.pk)
    except Exception as error:
        logger.exception("Independent tutor chat failed")
        return render(request, "tutor/submission_detail.html", _submission_detail_context(
            request,
            submission,
            chat_error=str(error),
        ))


@login_required
def folder_create(request):
    if request.method == "POST":
        form = SubmissionFolderForm(request.POST)
        if form.is_valid():
            folder = form.save(commit=False)
            folder.user = request.user
            folder.save()
            return redirect("folder_detail", pk=folder.pk)
    else:
        form = SubmissionFolderForm()
    return render(request, "tutor/folder_form.html", {"form": form})


@login_required
def folder_detail(request, pk):
    folder = get_object_or_404(SubmissionFolder, pk=pk, user=request.user)
    submissions = folder.submissions.filter(user=request.user).order_by("created_at")
    selected_id = request.GET.get("submission")
    selected_submission = submissions.filter(pk=selected_id).first() if selected_id else None
    if selected_submission is None:
        selected_submission = submissions.first()

    profile, _ = StudentLearningProfile.objects.get_or_create(user=request.user)
    chat_messages = TutorChatMessage.objects.filter(
        user=request.user,
        folder=folder,
    ).select_related("submission")

    return render(request, "tutor/folder_detail.html", {
        "folder": folder,
        "submissions": submissions,
        "selected_submission": selected_submission,
        "chat_messages": chat_messages,
        "profile_form": StudentLearningProfileForm(instance=profile),
        "run_results": (
            _current_run_results(selected_submission).get("results", [])
            if selected_submission else []
        ),
    })


@login_required
@require_POST
def folder_chat(request, pk):
    folder = get_object_or_404(SubmissionFolder, pk=pk, user=request.user)
    submissions = folder.submissions.filter(user=request.user)
    submission = get_object_or_404(
        submissions,
        pk=request.POST.get("submission_id"),
    )
    question, error = _valid_chat_question(request)
    if error:
        return redirect("folder_detail", pk=folder.pk)

    try:
        _run_chat_turn(request, submission, question, folder=folder)
    except Exception:
        logger.exception("Folder tutor chat failed for folder %s", folder.pk)
        return render(request, "tutor/folder_detail.html", {
            "folder": folder,
            "submissions": submissions.order_by("created_at"),
            "selected_submission": submission,
            "chat_messages": TutorChatMessage.objects.filter(
                user=request.user, folder=folder
            ).select_related("submission"),
            "profile_form": StudentLearningProfileForm(
                instance=StudentLearningProfile.objects.get(user=request.user)
            ),
            "run_results": _current_run_results(submission).get("results", []),
            "chat_error": "The tutor could not reply. Check Ollama and the Django terminal.",
        })

    return redirect("folder_detail", pk=folder.pk)


@login_required
@require_POST
def folder_delete(request, pk):
    folder = get_object_or_404(SubmissionFolder, pk=pk, user=request.user)
    folder.delete()  # Submissions become independent because their FK uses SET_NULL.
    return redirect("home")
