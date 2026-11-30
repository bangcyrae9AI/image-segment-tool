from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('WebAnalyzer', '0002_remove_imagemodel_result_image_and_more')]
    operations = [
        migrations.RemoveField(model_name='imagemodel', name='conf_threshold'),
        migrations.AddField(model_name='imagemodel', name='mask_blur', field=models.IntegerField(default=0)),
        migrations.AddField(model_name='imagemodel', name='mask_offset', field=models.IntegerField(default=0)),
        migrations.AddField(model_name='imagemodel', name='invert_output', field=models.BooleanField(default=False)),
    ]
