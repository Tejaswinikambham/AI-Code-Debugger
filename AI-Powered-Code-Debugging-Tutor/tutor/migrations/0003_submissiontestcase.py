from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tutor", "0002_codesubmission_user")]

    operations = [
        migrations.CreateModel(
            name="SubmissionTestCase",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("input_data", models.TextField(blank=True)),
                ("expected_output", models.TextField(blank=True)),
                ("submission", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="test_cases_list", to="tutor.codesubmission")),
            ],
            options={"ordering": ["id"]},
        ),
    ]
