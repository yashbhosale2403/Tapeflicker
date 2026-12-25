from django import forms
from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm

from . import limits

# Register your models here.


class LimitedAdminLoginForm(AdminAuthenticationForm):
    """The admin sign-in, with the same limit on wrong passwords as the site's own."""
    def clean(self):
        username = self.cleaned_data.get('username') or ''
        if limits.is_blocked(self.request, username):
            raise forms.ValidationError(limits.MESSAGE)
        try:
            data = super().clean()
        except forms.ValidationError:
            limits.record_failure(self.request, username)
            raise
        limits.forget_failures(self.request, username)
        return data


admin.site.login_form = LimitedAdminLoginForm
