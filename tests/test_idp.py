"""Identity-provider side: the hint cookie lifecycle."""

from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.exceptions import MiddlewareNotUsed
from django.http import HttpResponse

import pytest

from allauth_silent_login.idp.middleware import LoginHintCookieMiddleware
from allauth_silent_login.signals import (
    IDP_LOGIN_AT_SESSION_KEY,
    on_user_logged_in,
)

from .conftest import HINT_COOKIE


DOMAIN = ".acme.example"


@pytest.fixture
def idp_settings(settings):
    settings.SILENT_LOGIN_HINT_COOKIE_DOMAIN = DOMAIN
    return settings


def make_request(rf, user=None, cookies=None):
    request = rf.get("/")
    SessionMiddleware(lambda r: None).process_request(request)
    request.user = user if user is not None else AnonymousUser()
    if cookies:
        request.COOKIES.update(cookies)
    return request


def run_middleware(request):
    middleware = LoginHintCookieMiddleware(lambda r: HttpResponse("ok"))
    return middleware(request)


def test_disabled_without_domain(rf):
    with pytest.raises(MiddlewareNotUsed):
        LoginHintCookieMiddleware(lambda r: HttpResponse("ok"))


def test_sets_hint_for_authenticated_user(idp_settings, rf, user):
    request = make_request(rf, user=user)
    on_user_logged_in(sender=None, request=request, user=user)
    response = run_middleware(request)
    morsel = response.cookies[HINT_COOKIE]
    assert morsel.value == request.session[IDP_LOGIN_AT_SESSION_KEY]
    assert morsel["domain"] == DOMAIN
    assert morsel["httponly"]
    assert morsel["samesite"] == "Lax"


def test_hint_stable_within_session(idp_settings, rf, user):
    request = make_request(rf, user=user)
    on_user_logged_in(sender=None, request=request, user=user)
    value = run_middleware(request).cookies[HINT_COOKIE].value
    # A later request in the same session with the cookie already correct:
    # nothing is rewritten.
    request2 = make_request(rf, user=user, cookies={HINT_COOKIE: value})
    request2.session[IDP_LOGIN_AT_SESSION_KEY] = value
    response2 = run_middleware(request2)
    assert HINT_COOKIE not in response2.cookies


def test_relogin_updates_timestamp(idp_settings, rf, user):
    request = make_request(rf, user=user)
    request.session[IDP_LOGIN_AT_SESSION_KEY] = "1600000000"
    on_user_logged_in(sender=None, request=request, user=user)
    assert request.session[IDP_LOGIN_AT_SESSION_KEY] != "1600000000"


def test_backfills_timestamp_for_preexisting_session(idp_settings, rf, user):
    # Authenticated session that predates the package: no signal ever ran.
    request = make_request(rf, user=user)
    response = run_middleware(request)
    assert response.cookies[HINT_COOKIE].value == (
        request.session[IDP_LOGIN_AT_SESSION_KEY]
    )


def test_clears_hint_for_anonymous(idp_settings, rf, db):
    request = make_request(rf, cookies={HINT_COOKIE: "1700000000"})
    response = run_middleware(request)
    morsel = response.cookies[HINT_COOKIE]
    # Deletion: empty value, immediate expiry, matching domain.
    assert morsel.value == ""
    assert morsel["max-age"] == 0
    assert morsel["domain"] == DOMAIN


def test_anonymous_without_cookie_untouched(idp_settings, rf, db):
    request = make_request(rf)
    response = run_middleware(request)
    assert HINT_COOKIE not in response.cookies


def test_signal_noop_when_disabled(rf, user, settings):
    assert not hasattr(settings, "SILENT_LOGIN_HINT_COOKIE_DOMAIN")
    request = make_request(rf, user=user)
    on_user_logged_in(sender=None, request=request, user=user)
    assert IDP_LOGIN_AT_SESSION_KEY not in request.session
