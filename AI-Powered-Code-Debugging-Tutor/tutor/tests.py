from pathlib import Path
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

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
        self.assertContains(response, "provide both input and expected output")
