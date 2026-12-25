"""Where chat files are kept: never at a public address, only behind the check in views.attachment."""
import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils._os import safe_join

# Files sent before chat files became private. They stay where they are.
OLD_FOLDER = 'chat_attachments/'


def is_old(name):
    return name.replace('\\', '/').startswith(OLD_FOLDER)


class PrivateFileStorage(FileSystemStorage):
    """On this computer: a folder outside MEDIA_ROOT, which has no address on the site."""
    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def path(self, name):
        return safe_join(settings.MEDIA_ROOT if is_old(name) else self.location, name)


def chat_file_storage():
    if settings.STORAGES['default']['BACKEND'] == 'config.storage.CloudinaryMediaStorage':
        from config.storage import PrivateCloudinaryStorage
        return PrivateCloudinaryStorage()
    return PrivateFileStorage()
