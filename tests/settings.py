SECRET_KEY = "test-only"  # nosec
DEBUG = False
ALLOWED_HOSTS = ["testserver"]
SITE_ID = 1
USE_TZ = True
STATIC_URL = "/static/"
LOGIN_REDIRECT_URL = "/"
ROOT_URLCONF = "tests.urls"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.sites",
    "django.contrib.messages",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.openid_connect",
    "allauth_silent_login",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    # The relying-party middleware; the identity-provider middleware is
    # exercised through direct instantiation in tests/test_idp.py.
    "allauth_silent_login.rp.middleware.SilentLoginMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# --- The relying-party half of allauth_silent_login ---
SILENT_LOGIN_PROVIDER = "acme"
SOCIALACCOUNT_ADAPTER = "allauth_silent_login.rp.adapter.SilentLoginSocialAccountAdapter"

SOCIALACCOUNT_PROVIDERS = {
    "openid_connect": {
        "APPS": [
            {
                "provider_id": "acme",
                "name": "Acme",
                "client_id": "test-client-id",
                "secret": "test-secret",  # nosec
                "settings": {
                    "server_url": "https://idp.acme.example/.well-known/openid-configuration",
                },
            }
        ],
    }
}
