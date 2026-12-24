from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from tapeflicker_proj.decorators import ratelimit
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
import json
import firebase_admin
from firebase_admin import auth
from django.contrib.auth.models import User
from .models import UserProfile
import os

# Ensure Firebase is initialized
import config.firebase

def _next_url(request):
    """Where to go after signing in: ?next= if it is a page on this site, else the dashboard."""
    url = request.GET.get('next', '')
    if url_has_allowed_host_and_scheme(url, {request.get_host()}, require_https=request.is_secure()):
        return url
    return reverse('dashboard:home')

@ensure_csrf_cookie
@ratelimit('login', limit=5, period=60)
def login_view(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            username = data.get('username')
            password = data.get('password')
            
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                return JsonResponse({'status': 'success'})
            else:
                return JsonResponse({'status': 'error', 'message': 'Invalid username or password'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

    if request.user.is_authenticated:
        return redirect(_next_url(request))
    return render(request, 'accounts/login.html', {'next_url': _next_url(request)})

@ensure_csrf_cookie
def signup_view(request):
    if request.user.is_authenticated:
        return redirect(_next_url(request))
    return render(request, 'accounts/signup.html', {'next_url': _next_url(request)})

def logout_view(request):
    logout(request)
    return redirect('core:home')

@ratelimit('login', limit=5, period=60)
def verify_firebase_token(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            id_token = data.get('idToken')
            
            if not id_token:
                return JsonResponse({'status': 'error', 'message': 'No token provided'}, status=400)
            
            # Verify token with Firebase Admin
            decoded_token = auth.verify_id_token(id_token)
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
                user = User.objects.filter(email__iexact=email).first() if email else None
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
            
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=401)
            
    return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)
