"""Relying party side: trigger silent login attempts.

For anonymous, top-level GET page navigations carrying a hint cookie whose
value differs from the recorded last failure, redirect to the identity
provider's authorization endpoint with ``prompt=none`` (via allauth's
regular provider login flow, so PKCE, state handling and the callback all
work exactly as for an interactive login).

Enable by setting ``SILENT_LOGIN_PROVIDER`` and adding this middleware
after ``AuthenticationMiddleware``.
"""

import logging

from django.core.exceptions import MiddlewareNotUsed

from .. import conf, cookies
from ..signals import RP_LOGGED_IN_FLAG, RP_LOGGED_OUT_FLAG


logger = logging.getLogger(__name__)

ATTEMPT_FAILED_FLAG = "_allauth_silent_login_attempt_failed"

REDIRECT_STATUSES = (301, 302, 303, 307, 308)


class SilentLoginMiddleware:
    def __init__(self, get_response):
        if not conf.provider():
            raise MiddlewareNotUsed()
        self.get_response = get_response

    def __call__(self, request):
        response = None
        if self._should_attempt(request):
            response = self._attempt(request)
        if response is None:
            response = self.get_response(request)
        if getattr(request, RP_LOGGED_OUT_FLAG, False) or getattr(
            request, ATTEMPT_FAILED_FLAG, False
        ):
            cookies.set_failure_cookie(request, response)
        elif getattr(request, RP_LOGGED_IN_FLAG, False) and cookies.get_failure(
            request
        ):
            cookies.delete_failure_cookie(response)
        return response

    def _should_attempt(self, request) -> bool:
        if request.method != "GET":
            return False
        # Only top-level page navigations. Real browsers advertise this
        # through Sec-Fetch-Dest; for clients that do not send the header,
        # fall back to requiring an HTML Accept header. Plain crawlers and
        # non-navigation requests (XHR, images, feeds) are excluded either
        # way.
        dest = request.headers.get("Sec-Fetch-Dest")
        if dest is not None:
            if dest != "document":
                return False
        elif "text/html" not in request.headers.get("Accept", ""):
            return False
        path = request.path
        if any(path.startswith(prefix) for prefix in conf.exclude_paths()):
            return False
        try:
            if request.user.is_authenticated:
                return False
        except AttributeError:
            # No authentication middleware; do not interfere.
            return False
        hint = cookies.get_hint(request)
        if not hint:
            return False
        if cookies.get_failure(request) == hint:
            return False
        return True

    def _attempt(self, request):
        from allauth.socialaccount.adapter import get_adapter
        from allauth.socialaccount.providers.base.constants import AuthProcess

        try:
            provider = get_adapter().get_provider(request, conf.provider())
            response = provider.redirect(
                request,
                AuthProcess.LOGIN,
                next_url=request.get_full_path(),
                auth_params={"prompt": "none"},
                silent=True,
            )
        except Exception:
            # E.g. the provider is misconfigured, or the identity
            # provider's discovery document cannot be fetched. Serve the
            # page as-is and record a failure so we do not retry on every
            # request.
            logger.warning("Silent login attempt could not start", exc_info=True)
            setattr(request, ATTEMPT_FAILED_FLAG, True)
            return None
        if response.status_code not in REDIRECT_STATUSES:
            # provider.redirect() rendered an error page; a silent attempt
            # must never surface one. Serve the original page instead.
            logger.warning(
                "Silent login redirect failed (status %s)", response.status_code
            )
            setattr(request, ATTEMPT_FAILED_FLAG, True)
            return None
        return response
