"""Identity provider side: maintain the hint cookie on the shared parent
domain.

The cookie value is the timestamp of the most recent login on this site
(recorded in the session by the ``user_logged_in`` receiver). The cookie is
kept in sync on every response:

- authenticated user: ensure the cookie equals the session's login
  timestamp;
- anonymous user: delete the cookie, if present. This covers explicit
  logout (the logout response itself is anonymous) as well as server-side
  session expiry, and means relying parties stop attempting silent logins
  as soon as there is no session here to find.

Enable by setting ``SILENT_LOGIN_HINT_COOKIE_DOMAIN`` and adding this
middleware after ``AuthenticationMiddleware``.
"""

import time

from django.core.exceptions import MiddlewareNotUsed

from .. import conf
from ..signals import IDP_LOGIN_AT_SESSION_KEY


class LoginHintCookieMiddleware:
    def __init__(self, get_response):
        if not conf.hint_cookie_domain():
            raise MiddlewareNotUsed()
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            authenticated = request.user.is_authenticated
            session = request.session
        except AttributeError:
            # Session/authentication middleware not in effect.
            return response
        name = conf.hint_cookie_name()
        domain = conf.hint_cookie_domain()
        if authenticated:
            login_at = session.get(IDP_LOGIN_AT_SESSION_KEY)
            if login_at is None:
                # Session predates this package; treat "now" as the login
                # timestamp.
                login_at = str(int(time.time()))
                session[IDP_LOGIN_AT_SESSION_KEY] = login_at
            if request.COOKIES.get(name) != login_at:
                response.set_cookie(
                    name,
                    login_at,
                    max_age=conf.hint_cookie_max_age(),
                    domain=domain,
                    secure=request.is_secure(),
                    httponly=True,
                    samesite="Lax",
                )
        elif name in request.COOKIES:
            response.delete_cookie(name, domain=domain, samesite="Lax")
        return response
