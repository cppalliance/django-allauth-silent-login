from django.apps import AppConfig
from django.contrib.auth.signals import user_logged_in, user_logged_out


class AllauthSilentLoginConfig(AppConfig):
    name = "allauth_silent_login"
    verbose_name = "Silent login for django-allauth"

    def ready(self):
        from . import signals

        # The receivers are no-ops unless the respective side of the
        # package is enabled through settings.
        user_logged_in.connect(
            signals.on_user_logged_in, dispatch_uid="allauth_silent_login.idp"
        )
        user_logged_out.connect(
            signals.on_user_logged_out, dispatch_uid="allauth_silent_login.rp"
        )
