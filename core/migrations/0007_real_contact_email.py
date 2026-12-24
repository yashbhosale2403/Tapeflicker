from django.db import migrations, models

OLD = 'support@tapeflicker.com'
NEW = 'tapeflicker8411@gmail.com'


def use_real_address(apps, schema_editor):
    """The contact page now shows this setting; the old default was never a real inbox."""
    apps.get_model('core', 'SiteSetting').objects.filter(contact_email=OLD).update(contact_email=NEW)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_contactmessage'),
    ]

    operations = [
        migrations.AlterField(
            model_name='sitesetting',
            name='contact_email',
            field=models.EmailField(default=NEW, max_length=254),
        ),
        migrations.RunPython(use_real_address, migrations.RunPython.noop),
    ]
