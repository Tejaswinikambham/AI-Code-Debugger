from pathlib import Path
import re
import sys
import types
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .code_runner import RUNNER_COMMANDS, RUNNER_IMAGES, run_code_case, run_submission
from .models import CodeSubmission


User = get_user_model()


class StudentAccountAndSubmissionTests(TestCase):
    password = "DjangoTutor-Testing-482!"

    def make_submission(self, user, title="Two Sum"):
        return CodeSubmission.objects.create(
            user=user,
            title=title,
            language=CodeSubmission.Language.PYTHON,
            code="print('hello')",
            test_cases="input: 1; expected: 1",
        )

    def test_signup_creates_account_and_signs_student_in(self):
        response = self.client.post(
            reverse("signup"),
            {"username": "student_one", "email": "student@example.com", "password1": self.password, "password2": self.password},
        )

        self.assertRedirects(response, reverse("home"))
        self.assertTrue(User.objects.filter(username="student_one").exists())
        self.assertEqual(User.objects.get(username="student_one").email, "student@example.com")
        self.assertIn("_auth_user_id", self.client.session)

        home = self.client.get(reverse("home"))
        self.assertContains(home, "Hellooo student_one!")

    def test_login_and_post_logout(self):
        User.objects.create_user(username="student_one", password=self.password)
        response = self.client.post(
            reverse("login"),
            {"username": "student_one", "password": self.password},
        )
        self.assertRedirects(response, reverse("home"))
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_password_reset_email_link_updates_the_password(self):
        email = "student@example.com"
        User.objects.create_user(username="student_one", email=email, password=self.password)

        response = self.client.post(reverse("password_reset"), {"email": email})
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("reset your debugging tutor password", mail.outbox[0].subject.lower())

        match = re.search(r"/accounts/reset/([^/]+)/([^/\s]+)/", mail.outbox[0].body)
        self.assertIsNotNone(match)
        reset_path = reverse("password_reset_confirm", kwargs={"uidb64": match.group(1), "token": match.group(2)})
        confirmation = self.client.get(reset_path, follow=True)
        self.assertContains(confirmation, "Choose a new password")

        new_password = "Longer-New-Tutor-Password-349!"
        response = self.client.post(confirmation.request["PATH_INFO"], {
            "new_password1": new_password,
            "new_password2": new_password,
        })
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.assertTrue(User.objects.get(username="student_one").check_password(new_password))

    def test_private_routes_redirect_anonymous_visitors(self):
        submission = self.make_submission(User.objects.create_user("student_one", password=self.password))
        private_urls = [
            reverse("home"),
            reverse("submission_create"),
            reverse("submission_detail", args=[submission.pk]),
            reverse("submission_edit", args=[submission.pk]),
            reverse("submission_delete", args=[submission.pk]),
            reverse("submission_run", args=[submission.pk]),
        ]
        for url in private_urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, f"{reverse('login')}?next={url}")

    def test_submission_create_edit_and_delete(self):
        User.objects.create_user(username="student_one", password=self.password)
        self.client.login(username="student_one", password=self.password)

        response = self.client.post(reverse("submission_create"), {
            "title": "First problem",
            "language": "python",
            "code": "print(2 + 2)",
            "test_cases": "Additional learning note",
            "test_cases-TOTAL_FORMS": "1",
            "test_cases-INITIAL_FORMS": "0",
            "test_cases-MIN_NUM_FORMS": "0",
            "test_cases-MAX_NUM_FORMS": "10",
            "test_cases-0-input_data": "no input",
            "test_cases-0-expected_output": "4",
        })
        submission = CodeSubmission.objects.get(title="First problem")
        self.assertEqual(submission.user.username, "student_one")
        self.assertRedirects(response, reverse("submission_detail", args=[submission.pk]))
        test_case = submission.test_cases_list.get()

        response = self.client.get(reverse("submission_detail", args=[submission.pk]))
        self.assertContains(response, "print(2 + 2)")
        self.assertContains(response, "Additional learning note")
        self.assertContains(response, "no input")
        self.assertContains(response, "Expected output")

        response = self.client.post(reverse("submission_edit", args=[submission.pk]), {
            "title": "Updated problem",
            "language": "javascript",
            "code": "console.log(4)",
            "test_cases": "expected: 4",
            "test_cases-TOTAL_FORMS": "1",
            "test_cases-INITIAL_FORMS": "1",
            "test_cases-MIN_NUM_FORMS": "0",
            "test_cases-MAX_NUM_FORMS": "10",
            "test_cases-0-id": str(test_case.pk),
            "test_cases-0-input_data": "changed input",
            "test_cases-0-expected_output": "4",
        })
        self.assertRedirects(response, reverse("submission_detail", args=[submission.pk]))
        submission.refresh_from_db()
        self.assertEqual(submission.title, "Updated problem")
        self.assertEqual(submission.language, "javascript")
        test_case.refresh_from_db()
        self.assertEqual(test_case.input_data, "changed input")

        confirm = self.client.get(reverse("submission_delete", args=[submission.pk]))
        self.assertContains(confirm, "Delete permanently")
        response = self.client.post(reverse("submission_delete", args=[submission.pk]))
        self.assertRedirects(response, reverse("home"))
        self.assertFalse(CodeSubmission.objects.filter(pk=submission.pk).exists())

    def test_students_cannot_view_edit_or_delete_another_students_submission(self):
        first = User.objects.create_user(username="first_student", password=self.password)
        second = User.objects.create_user(username="second_student", password=self.password)
        submission = self.make_submission(first, "Private to first student")
        self.client.login(username="second_student", password=self.password)

        urls = [
            reverse("submission_detail", args=[submission.pk]),
            reverse("submission_edit", args=[submission.pk]),
            reverse("submission_delete", args=[submission.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

        history = self.client.get(reverse("home"))
        self.assertNotContains(history, "Private to first student")

        self.client.post(reverse("submission_delete", args=[submission.pk]))
        self.assertTrue(CodeSubmission.objects.filter(pk=submission.pk, user=first).exists())
        run_response = self.client.post(reverse("submission_run", args=[submission.pk]))
        self.assertEqual(run_response.status_code, 404)

    @patch("tutor.views.run_submission")
    def test_run_action_executes_python_cases_and_shows_results(self, run_submission):
        user = User.objects.create_user(username="student_one", password=self.password)
        submission = self.make_submission(user, "Runnable Python")
        test_case = submission.test_cases_list.create(input_data="2 3", expected_output="5")
        self.client.login(username="student_one", password=self.password)
        run_submission.return_value = {
            "results": [{"case_number": 1, "status": "passed", "output": "5\n", "expected_output": "5"}],
            "infrastructure_error": "",
        }

        response = self.client.post(reverse("submission_run", args=[submission.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Run results")
        self.assertContains(response, "Passed")
        self.assertContains(response, "5")
        run_submission.assert_called_once_with(submission.language, submission.code, [{"input_data": test_case.input_data, "expected_output": test_case.expected_output}])

    @patch("tutor.views.run_submission")
    def test_all_requested_languages_are_sent_to_the_runner(self, run_submission):
        user = User.objects.create_user(username="student_one", password=self.password)
        self.client.login(username="student_one", password=self.password)
        run_submission.return_value = {"results": [], "infrastructure_error": ""}
        for language in ("python", "c", "cpp", "java"):
            with self.subTest(language=language):
                submission = self.make_submission(user, f"{language} sample")
                submission.language = language
                submission.save()
                response = self.client.post(reverse("submission_run", args=[submission.pk]))
                self.assertEqual(response.status_code, 200)
                run_submission.assert_called_with(language, submission.code, [])

    @patch("tutor.code_runner.run_code_case")
    def test_runner_compares_each_case_output(self, run_code_case):
        run_code_case.side_effect = [
            {"status": "completed", "output": "5\n", "error": "", "exit_code": 0},
            {"status": "completed", "output": "wrong\n", "error": "", "exit_code": 0},
        ]

        result = run_submission("python", "print('placeholder')", [
            {"input_data": "2 3", "expected_output": "5"},
            {"input_data": "1 1", "expected_output": "2"},
        ])

        self.assertEqual([case["status"] for case in result["results"]], ["passed", "failed"])
        self.assertEqual(run_code_case.call_count, 2)

    def test_python_runner_uses_restricted_container_and_passes_code_as_data(self):
        docker_module = types.ModuleType("docker")
        errors_module = types.ModuleType("docker.errors")

        class DockerException(Exception):
            pass

        class APIError(DockerException):
            pass

        class ImageNotFound(APIError):
            pass

        errors_module.DockerException = DockerException
        errors_module.APIError = APIError
        errors_module.ImageNotFound = ImageNotFound
        docker_module.errors = errors_module
        docker_module.types = types.SimpleNamespace(LogConfig=MagicMock(return_value="bounded-log-config"))
        container = MagicMock()
        container.wait.return_value = {"StatusCode": 0}
        container.logs.side_effect = [b"hello\n", b""]
        client = MagicMock()
        client.containers.create.return_value = container
        docker_module.from_env = MagicMock(return_value=client)

        with patch.dict(sys.modules, {"docker": docker_module, "docker.errors": errors_module}):
            result = run_code_case("python", "print(input())", "hello")

        options = client.containers.create.call_args.kwargs
        self.assertEqual(result["status"], "completed")
        self.assertEqual(options["environment"]["TUTOR_SOURCE"], "print(input())")
        self.assertTrue(options["network_disabled"])
        self.assertTrue(options["read_only"])
        self.assertEqual(options["user"], "65534:65534")
        self.assertEqual(options["cap_drop"], ["ALL"])
        self.assertEqual(options["pids_limit"], 32)
        container.put_archive.assert_not_called()

    def test_supported_languages_have_a_container_image_and_fixed_command(self):
        self.assertEqual(set(RUNNER_IMAGES), {"python", "c", "cpp", "java"})
        self.assertEqual(set(RUNNER_COMMANDS), set(RUNNER_IMAGES))

    def test_home_renders_theme_assets_navigation_and_greeting(self):
        User.objects.create_user(username="student_one", password=self.password)
        self.client.login(username="student_one", password=self.password)
        response = self.client.get(reverse("home"))

        self.assertContains(response, 'id="theme-toggle"')
        self.assertContains(response, "tutor/theme.js")
        self.assertContains(response, "tutor/theme.css")
        self.assertContains(response, "Hellooo student_one!")
        page = response.content.decode()
        header = page.split("</header>", maxsplit=1)[0]
        self.assertNotIn("New submission", header)
        self.assertContains(response, "New submission")
        self.assertNotContains(response, "student_one</span>")

    def test_theme_assets_exist_and_include_dark_theme_rules(self):
        static_dir = Path(settings.BASE_DIR) / "static" / "tutor"
        theme_js = (static_dir / "theme.js").read_text(encoding="utf-8")
        theme_css = (static_dir / "theme.css").read_text(encoding="utf-8")

        self.assertIn('addEventListener("click"', theme_js)
        self.assertIn("localStorage.setItem", theme_js)
        self.assertIn('body[data-theme="dark"]', theme_css)
        self.assertIn(".logout-button", theme_css)

    def test_structured_test_case_requires_both_input_and_expected_output(self):
        User.objects.create_user(username="student_one", password=self.password)
        self.client.login(username="student_one", password=self.password)
        response = self.client.post(reverse("submission_create"), {
            "title": "Incomplete test",
            "language": "python",
            "code": "print('x')",
            "test_cases-TOTAL_FORMS": "1",
            "test_cases-INITIAL_FORMS": "0",
            "test_cases-MIN_NUM_FORMS": "0",
            "test_cases-MAX_NUM_FORMS": "10",
            "test_cases-0-input_data": "some input",
            "test_cases-0-expected_output": "",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CodeSubmission.objects.filter(title="Incomplete test").exists())
        self.assertContains(response, "Add an expected output for each test case that has input.")

    def test_structured_case_can_use_empty_input(self):
        User.objects.create_user(username="student_one", password=self.password)
        self.client.login(username="student_one", password=self.password)
        response = self.client.post(reverse("submission_create"), {
            "title": "No input program",
            "language": "python",
            "code": "print(42)",
            "test_cases-TOTAL_FORMS": "1",
            "test_cases-INITIAL_FORMS": "0",
            "test_cases-MIN_NUM_FORMS": "0",
            "test_cases-MAX_NUM_FORMS": "10",
            "test_cases-0-input_data": "",
            "test_cases-0-expected_output": "42",
        })
        submission = CodeSubmission.objects.get(title="No input program")
        self.assertRedirects(response, reverse("submission_detail", args=[submission.pk]))
        self.assertEqual(submission.test_cases_list.get().input_data, "")
