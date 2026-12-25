"""Slows down password guessing. Only failed sign-ins count, never opening the page."""
import hashlib
import logging

from django.core.cache import cache

from tapeflicker_proj.decorators import client_ip, count

logger = logging.getLogger(__name__)

PERIOD = 15 * 60
PER_USERNAME = 10
PER_ADDRESS = 50  # A whole class can share one Wi-Fi address
MESSAGE = 'Too many failed sign-ins. Please wait 15 minutes and try again.'


def _keys(request, username):
    keys = {f'signin:address:{client_ip(request)}': PER_ADDRESS}
    if username:
        name = hashlib.sha256(username.strip().lower().encode()).hexdigest()
        keys[f'signin:username:{name}'] = PER_USERNAME
    return keys


def is_blocked(request, username=''):
    blocked = any(cache.get(key, 0) >= limit for key, limit in _keys(request, username).items())
    if blocked:
        logger.warning('Sign-in refused after too many failures from %s', client_ip(request))
    return blocked


def record_failure(request, username=''):
    for key in _keys(request, username):
        count(key, PERIOD)


def forget_failures(request, username):
    """After a right password. The address keeps its count, or a guesser could reset it with their own account."""
    for key in _keys(request, username):
        if key.startswith('signin:username:'):
            cache.delete(key)
