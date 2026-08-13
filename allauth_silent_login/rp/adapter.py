"""Relying party side: fail quietly.

When a silent attempt comes back from the identity provider with an error
(``login_required``, ``interaction_required``, ``consent_required``),
allauth's callback view would normally render the visible
"Third-Party Login Failure" page. For attempts marked as silent, this
adapter intercepts that, sends the visitor back to the page they were
originally requesting, and records the failure cookie.

Point ``SOCIALACCOUNT_ADAPTER`` at
``allauth_silent_login.rp.adapter.SilentLoginSocialAccountAdapter``. If
your project already uses a custom adapter, set
``SILENT_LOGIN_ADAPTER_BASE`` to its import path and it will be extended
instead of allauth's default.
"""

from django.http import HttpResponseRedirect
from django.utils.module_loading import import_string

from allauth.core.exceptions import ImmediateHttpResponse

from .. import conf, cookies


class SilentLoginAdapterMixin:
    def on_authentication_error(
        self, request, provider, error=None, exception=None, extra_context=None
    ):
        super().on_authentication_error(
            request,
            provider,
            error=error,
            exception=exception,
            extra_context=extra_context,
        )
        state = (extra_context or {}).get("state") or {}
        if not state.get("silent"):
            return
        next_url = state.get("next") or "/"
        from allauth.account.adapter import get_adapter as get_account_adapter

        if not get_account_adapter(request).is_safe_url(next_url):
            next_url = "/"
        response = HttpResponseRedirect(next_url)
        cookies.set_failure_cookie(request, response)
        raise ImmediateHttpResponse(response)


def _build_adapter_class():
    base = import_string(conf.adapter_base())
    return type(
        "SilentLoginSocialAccountAdapter",
        (SilentLoginAdapterMixin, base),
        {"__module__": __name__},
    )


def __getattr__(name):
    # PEP 562: build the adapter class lazily, against whatever base class
    # is configured, the first time it is imported.
    if name == "SilentLoginSocialAccountAdapter":
        cls = _build_adapter_class()
        globals()[name] = cls
        return cls
    raise AttributeError(name)
