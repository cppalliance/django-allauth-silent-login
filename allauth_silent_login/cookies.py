from django.http import HttpRequest, HttpResponse

from . import conf


def get_hint(request: HttpRequest):
    """The hint cookie, written by the identity provider on the shared
    parent domain, carrying the timestamp of the most recent login there.
    """
    return request.COOKIES.get(conf.hint_cookie_name())


def get_failure(request: HttpRequest):
    """The relying party's own record of which hint value the most recent
    (failed) silent attempt was made against.
    """
    return request.COOKIES.get(conf.failure_cookie_name())


def set_failure_cookie(request: HttpRequest, response: HttpResponse) -> None:
    """Record the current hint value as failed, so no further silent
    attempts are made until the identity provider mints a fresh hint.
    """
    hint = get_hint(request)
    if not hint:
        return
    response.set_cookie(
        conf.failure_cookie_name(),
        hint,
        max_age=conf.failure_cookie_max_age(),
        secure=request.is_secure(),
        httponly=True,
        samesite="Lax",
    )


def delete_failure_cookie(response: HttpResponse) -> None:
    """A successful login renders any recorded failure stale."""
    response.delete_cookie(conf.failure_cookie_name(), samesite="Lax")
