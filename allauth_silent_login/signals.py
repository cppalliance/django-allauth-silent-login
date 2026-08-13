import time

from . import conf


IDP_LOGIN_AT_SESSION_KEY = "allauth_silent_login_at"
RP_LOGGED_OUT_FLAG = "_allauth_silent_login_logged_out"


def on_user_logged_in(sender, request=None, user=None, **kwargs):
    """Identity provider side: remember the login timestamp in the session.
    The hint-cookie middleware mirrors it into the shared-domain cookie.
    Runs on every login (including re-login without an intermediate
    logout), so each login event mints a fresh hint value.
    """
    if not conf.hint_cookie_domain():
        return
    if request is None or not hasattr(request, "session"):
        return
    request.session[IDP_LOGIN_AT_SESSION_KEY] = str(int(time.time()))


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
