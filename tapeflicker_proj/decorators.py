from django.core.cache import cache
from django.http import JsonResponse
from functools import wraps
import logging

logger = logging.getLogger(__name__)

def client_ip(request):
    """The visitor's address.

    X-Forwarded-For isn't used, because visitors can put any address in it. Cloudflare
    stands in front of Render and always sets CF-Connecting-IP itself.
    """
    return request.META.get('HTTP_CF_CONNECTING_IP') or request.META.get('REMOTE_ADDR', '')

def count(cache_key, period):
    """Adds one to a counter that starts again `period` seconds after its first use."""
    if not cache.add(cache_key, 1, period):
        try:
            cache.incr(cache_key)
        except ValueError:  # It ran out in between
            cache.set(cache_key, 1, period)

def ratelimit(key_prefix, limit=5, period=60):
    """Lets each address use a view `limit` times in `period` seconds."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            ip = client_ip(request)
            cache_key = f"ratelimit:{key_prefix}:{ip}"
            if cache.get(cache_key, 0) >= limit:
                logger.warning(f"Rate limit exceeded for IP {ip} on view {view_func.__name__} (Prefix: {key_prefix})")
                return JsonResponse({
                    'status': 'error',
                    'message': f'Too many attempts. Please wait {period} seconds and try again.'
                }, status=429)
            count(cache_key, period)
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator
