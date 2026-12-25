from django.conf import settings
from django.shortcuts import render

# The only outside places pages may load things from. Something new, such as another
# script or video site, has to be added here or browsers will refuse it.
CONTENT_SECURITY_POLICY = {
    "default-src": "'self'",
    # 'unsafe-inline' is needed by the onclick="" and <script> parts inside the pages
    "script-src": (
        "'self' 'unsafe-inline' https://www.gstatic.com/firebasejs/ https://apis.google.com"
        " https://www.google.com/recaptcha/ https://www.gstatic.com/recaptcha/"
        " https://www.youtube.com/iframe_api https://www.youtube.com/s/player/"
        " https://cdn.jsdelivr.net/npm/chart.js@4.6.4/"
    ),
    "style-src": "'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src": "'self' data: https://fonts.gstatic.com",
    "img-src": "'self' data: blob: https:",
    "media-src": "'self' blob: https://res.cloudinary.com",
    "frame-src": (
        "'self' https://www.youtube.com https://www.youtube-nocookie.com"
        " https://tapeflicker-10701.firebaseapp.com https://accounts.google.com https://www.google.com/recaptcha/"
    ),
    "connect-src": "'self' https://*.googleapis.com https://www.gstatic.com/firebasejs/ https://www.google.com/recaptcha/",
    "object-src": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}


def content_security_policy(path):
    rules = dict(CONTENT_SECURITY_POLICY)
    if path == '/':
        rules["script-src"] += " 'unsafe-eval'"  # static/js/support.js builds the home page with it
    return "; ".join(f"{name} {places}" for name, places in rules.items())


class ContentSecurityPolicyMiddleware:
    """Adds the headers that tell browsers what a page may load and do."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = content_security_policy(request.path)
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        # In DEBUG / HTTP development mode, explicitly set HSTS max-age=0 to clear any cached HTTPS redirects in Chrome
        if getattr(settings, 'DEBUG', True) or not request.is_secure():
            response["Strict-Transport-Security"] = "max-age=0; includeSubDomains"
            
        return response

class MaintenanceModeMiddleware:
    """Shows visitors a holding page while Maintenance Mode is on in the Main Dashboard's settings."""
    # Staff must still be able to sign in and switch it off.
    ALWAYS_OPEN = ('/accounts/', '/admin/', '/main/', settings.STATIC_URL, settings.MEDIA_URL)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(self.ALWAYS_OPEN) and not request.user.is_staff:
            from core.models import SiteSetting
            setting = SiteSetting.objects.filter(pk=1).first()
            if setting and setting.maintenance_mode:
                response = render(request, 'maintenance.html', {'setting': setting}, status=503)
                response['Retry-After'] = '3600'
                return response
        return self.get_response(request)
