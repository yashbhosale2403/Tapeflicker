from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.http import JsonResponse
from django.db.models import Q
from django.views.decorators.csrf import ensure_csrf_cookie
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
import json
import logging
import firebase_admin
from firebase_admin import auth
from django.contrib.auth.models import User
from . import limits
from .models import UserProfile

# Ensure Firebase is initialized
import config.firebase

logger = logging.getLogger(__name__)

def _next_url(request):
    """Where to go after signing in: ?next= if it is a page on this site, else the dashboard."""
    url = request.GET.get('next', '')
    if url_has_allowed_host_and_scheme(url, {request.get_host()}, require_https=request.is_secure()):
        return url
    return reverse('dashboard:home')

def _posted_texts(request, *names):
    """The named texts from a JSON request. Anything missing or odd comes back as ''."""
    try:
        data = json.loads(request.body)
    except ValueError:
        data = None
    values = [data.get(name) if isinstance(data, dict) else None for name in names]
    return [value if isinstance(value, str) else '' for value in values]

def _error(message, status):
    return JsonResponse({'status': 'error', 'message': message}, status=status)

@ensure_csrf_cookie
def login_view(request):
    if request.method == 'POST':
        username, password = _posted_texts(request, 'username', 'password')
        if not username or not password:
            return _error('Please enter your username and password.', 400)
        if limits.is_blocked(request, username):
            return _error(limits.MESSAGE, 429)
        user = authenticate(request, username=username, password=password)
        if user is None:
            limits.record_failure(request, username)
            return _error('Invalid username or password', 400)
        limits.forget_failures(request, username)
        login(request, user)
        return JsonResponse({'status': 'success'})

    if request.user.is_authenticated:
        return redirect(_next_url(request))
    return render(request, 'accounts/login.html', {'next_url': _next_url(request)})

@ensure_csrf_cookie
def signup_view(request):
    if request.user.is_authenticated:
        return redirect(_next_url(request))
    return render(request, 'accounts/signup.html', {'next_url': _next_url(request)})

def logout_view(request):
    # Only a button on this site signs out, so a link on another site can't
    if request.method == 'POST' or not request.user.is_authenticated:
        logout(request)
        return redirect('core:home')
    return render(request, 'accounts/logout.html')

def verify_firebase_token(request):
    if request.method == 'POST':
        id_token, = _posted_texts(request, 'idToken')
        if not id_token:
            return _error('No token provided', 400)
        if limits.is_blocked(request):
            return _error(limits.MESSAGE, 429)
        try:
            # Verify token with Firebase Admin
            decoded_token = auth.verify_id_token(id_token)
        except auth.InvalidIdTokenError:
            limits.record_failure(request)
            return _error('Your sign-in has expired. Please try again.', 401)
        except Exception:
            logger.exception('Could not check a sign-in with Firebase')
            return _error('Something went wrong on our side. Please try again.', 503)

        try:
            uid = decoded_token['uid']
            email = decoded_token.get('email', '')
            name = decoded_token.get('name', email.split('@')[0])
            picture = decoded_token.get('picture', '')

            # Create or get user
            try:
                user_profile = UserProfile.objects.get(firebase_uid=uid)
                user = user_profile.user
            except UserProfile.DoesNotExist:
                # User doesn't exist, create Django user
                first_name = name.split(' ')[0] if ' ' in name else name
                last_name = name.split(' ', 1)[1] if ' ' in name else ''
                import random
                if not picture:
                    picture = f"/static/images/avatars/avatar_{random.randint(1, 15)}.png"

                # Firebase is the identity provider. Create or reuse a Django
                # account before attaching the required one-to-one profile.
                same_email = User.objects.filter(email__iexact=email) if email else User.objects.none()
                # Owning the email is never enough to become staff
                if same_email.filter(Q(is_staff=True) | Q(is_superuser=True)).exists():
                    return _error('This account can only sign in with its username and password.', 403)
                user = same_email.first()
                if user is not None:
                    # Anyone can register any address with Firebase, so only a
                    # verified email proves ownership of an existing account.
                    if decoded_token.get('email_verified') is not True:
                        return JsonResponse({
                            'status': 'error',
                            'message': 'An account with this email already exists. Sign in with its username and password instead.',
                        }, status=403)
                    if hasattr(user, 'profile'):
                        return JsonResponse({
                            'status': 'error',
                            'message': 'This email is already linked to a different sign-in. Please contact support.',
                        }, status=409)
                if user is None:
                    base_username = (email.split("@")[0] if email else f"firebase_{uid}")[:150]
                    username = base_username or f"firebase_{uid}"
                    suffix = 1
                    while User.objects.filter(username=username).exists():
                        suffix_text = f"_{suffix}"
                        username = f"{base_username[:150-len(suffix_text)]}{suffix_text}"
                        suffix += 1
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        first_name=first_name,
                        last_name=last_name,
                    )
                user_profile = UserProfile.objects.create(
                    user=user, firebase_uid=uid, avatar_url=picture
                )
            
            # Update streak and last active date
            from datetime import date, timedelta
            today = date.today()
            if user_profile.last_active_date != today:
                if user_profile.last_active_date == today - timedelta(days=1):
                    user_profile.current_streak += 1
                else:
                    user_profile.current_streak = 1
                user_profile.last_active_date = today
                user_profile.save()

            # Log the user in to Django session
            login(request, user)
            
            return JsonResponse({'status': 'success'})
            
        except Exception:
            logger.exception('Could not finish a sign-in')
            return _error('Something went wrong on our side. Please try again.', 500)

    return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)
