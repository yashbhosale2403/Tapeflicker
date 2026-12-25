"""
WSGI config for tapeflicker_proj project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tapeflicker_proj.settings')
os.environ.setdefault('DB_CONN_MAX_AGE', '300')  # Read in settings.py

application = get_wsgi_application()
