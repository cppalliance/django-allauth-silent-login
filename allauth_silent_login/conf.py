"""Settings access, all read lazily so that test overrides work.

Identity provider (primary site) settings:

``SILENT_LOGIN_HINT_COOKIE_DOMAIN``
    The domain to write the hint cookie on, e.g. ``".example.org"``.
    Setting it enables the identity-provider half of this package; leaving
    it unset disables it.

Relying party (secondary site) settings:

``SILENT_LOGIN_PROVIDER``
    The allauth provider ID to attempt silent logins with, e.g. ``"wg21"``
    for an OpenID Connect provider configured with that ``provider_id``.
    Setting it enables the relying-party half of this package; leaving it
    unset disables it.

``SILENT_LOGIN_ADAPTER_BASE`` (default:
``"allauth.socialaccount.adapter.DefaultSocialAccountAdapter"``)
    The adapter class that ``SilentLoginSocialAccountAdapter`` extends. Use
    this if your project already has a custom ``SOCIALACCOUNT_ADAPTER``.

``SILENT_LOGIN_EXCLUDE_PATHS`` (default: ``["/accounts/"]``)
    URL path prefixes on which silent login is never attempted. The
    ``STATIC_URL`` and ``MEDIA_URL`` prefixes are always excluded.

Shared settings (must match across the sites):

``SILENT_LOGIN_HINT_COOKIE_NAME`` (default: ``"sso_login_hint"``)
``SILENT_LOGIN_FAILURE_COOKIE_NAME`` (default: ``"sso_login_attempted"``)
``SILENT_LOGIN_HINT_COOKIE_MAX_AGE`` (default: ``SESSION_COOKIE_AGE``)
``SILENT_LOGIN_FAILURE_COOKIE_MAX_AGE`` (default: 30 days)
"""

from django.conf import settings


def hint_cookie_domain():
    return getattr(settings, "SILENT_LOGIN_HINT_COOKIE_DOMAIN", None)


def hint_cookie_name():
    return getattr(settings, "SILENT_LOGIN_HINT_COOKIE_NAME", "sso_login_hint")


def hint_cookie_max_age():
    max_age = getattr(settings, "SILENT_LOGIN_HINT_COOKIE_MAX_AGE", None)
    if max_age is None:
        max_age = settings.SESSION_COOKIE_AGE
    return max_age


def provider():
    return getattr(settings, "SILENT_LOGIN_PROVIDER", None)


def failure_cookie_name():
    return getattr(
        settings, "SILENT_LOGIN_FAILURE_COOKIE_NAME", "sso_login_attempted"
    )


def failure_cookie_max_age():
    return getattr(settings, "SILENT_LOGIN_FAILURE_COOKIE_MAX_AGE", 30 * 86400)


def adapter_base():
    return getattr(
        settings,
        "SILENT_LOGIN_ADAPTER_BASE",
        "allauth.socialaccount.adapter.DefaultSocialAccountAdapter",
    )


def exclude_paths():
    paths = list(getattr(settings, "SILENT_LOGIN_EXCLUDE_PATHS", ["/accounts/"]))
    for url_setting in ("STATIC_URL", "MEDIA_URL"):
        url = getattr(settings, url_setting, None)
        # Note: Django rewrites an unset (empty) MEDIA_URL to the script
        # prefix "/", which must not be treated as an exclusion.
        if url and url != "/" and url.startswith("/"):
            paths.append(url)
    return paths
