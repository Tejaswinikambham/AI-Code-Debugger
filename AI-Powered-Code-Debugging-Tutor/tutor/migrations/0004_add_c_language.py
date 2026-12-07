from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tutor", "0003_submissiontestcase")]

    operations = [
        migrations.AlterField(
            model_name="codesubmission",
            name="language",
            field=models.CharField(
                choices=[
                    ("python", "Python"),
                    ("c", "C"),
                    ("cpp", "C++"),
                    ("java", "Java"),
                    ("javascript", "JavaScript"),
                ],
                max_length=20,
            ),
        ),
    ]
