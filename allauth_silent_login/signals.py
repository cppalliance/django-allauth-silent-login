import time

from . import conf


IDP_LOGIN_AT_SESSION_KEY = "allauth_silent_login_at"
RP_LOGGED_IN_FLAG = "_allauth_silent_login_logged_in"
RP_LOGGED_OUT_FLAG = "_allauth_silent_login_logged_out"


def now_stamp() -> str:
    """A hint value: the current time. Millisecond resolution, so that a
    logout immediately followed by a login cannot mint a hint identical to
    the previous one (which would wrongly match an old failure record).
    """
    return str(int(time.time() * 1000))


def on_user_logged_in(sender, request=None, user=None, **kwargs):
    """Identity provider side: remember the login timestamp in the session.
    The hint-cookie middleware mirrors it into the shared-domain cookie.
    Runs on every login (including re-login without an intermediate
    logout), so each login event mints a fresh hint value.

    Relying party side: flag the request, so that the middleware deletes
    the failure cookie -- a successful login makes any recorded failure
    stale, and keeping it would suppress a legitimate future silent login
    (e.g. after this session expires while the identity provider session
    is still alive).
    """
    if request is None:
        return
    if conf.hint_cookie_domain() and hasattr(request, "session"):
        request.session[IDP_LOGIN_AT_SESSION_KEY] = now_stamp()
    if conf.provider():
        setattr(request, RP_LOGGED_IN_FLAG, True)


def on_user_logged_out(sender, request=None, user=None, **kwargs):
    """Relying party side: flag the request, so that the middleware writes
    the failure cookie onto the logout response. Without this, the very
    next pageview would silently undo the logout.
    """
    if not conf.provider():
        return
    if request is None:
        return
    setattr(request, RP_LOGGED_OUT_FLAG, True)
