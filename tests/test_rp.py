"""Relying-party side: the silent-login trigger and the quiet failure."""

from urllib.parse import parse_qs, urlparse

from allauth.socialaccount.internal import statekit

from .conftest import FAILURE_COOKIE, HINT_COOKIE, HINT_VALUE


def get_page(client, path="/", **extra):
    extra.setdefault("HTTP_SEC_FETCH_DEST", "document")
    return client.get(path, **extra)


def assert_no_attempt(resp):
    assert resp.status_code == 200
    assert resp.content == b"home"


def start_silent_attempt(client, path="/"):
    """Trigger a silent attempt and return (authorize_url_parts, state_id)."""
    resp = get_page(client, path)
    assert resp.status_code == 302
    parts = urlparse(resp["location"])
    query = parse_qs(parts.query)
    return parts, query


def test_attempts_silent_login(client, db, hint):
    parts, query = start_silent_attempt(client)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == (
        "https://idp.acme.example/authorize"
    )
    assert query["prompt"] == ["none"]
    assert query["client_id"] == ["test-client-id"]
    # The stashed state is marked silent and remembers where the user was
    # heading.
    state_id = query["state"][0]
    state = client.session[statekit.STATES_SESSION_KEY][state_id][0]
    assert state["silent"] is True
    assert state["next"] == "/"


def test_no_hint_no_attempt(client, db):
    assert_no_attempt(get_page(client))


def test_failure_matching_hint_no_attempt(client, db, hint):
    client.cookies[FAILURE_COOKIE] = HINT_VALUE
    assert_no_attempt(get_page(client))


def test_fresh_hint_retries(client, db, hint):
    client.cookies[FAILURE_COOKIE] = "1600000000"  # older, differing failure
    resp = get_page(client)
    assert resp.status_code == 302


def test_authenticated_no_attempt(client, user, hint):
    client.force_login(user)
    assert_no_attempt(get_page(client))


def test_post_no_attempt(client, db, hint):
    resp = client.post("/", HTTP_SEC_FETCH_DEST="document")
    assert resp.status_code == 200


def test_non_document_fetch_no_attempt(client, db, hint):
    assert_no_attempt(client.get("/", HTTP_SEC_FETCH_DEST="image"))


def test_no_sec_fetch_falls_back_to_accept(client, db, hint):
    # No Sec-Fetch headers, but an HTML navigation by Accept: attempt.
    resp = client.get("/", HTTP_ACCEPT="text/html,application/xhtml+xml")
    assert resp.status_code == 302
    # Non-HTML Accept: no attempt.
    resp = client.get("/", HTTP_ACCEPT="application/json")
    assert resp.status_code == 200


def test_accounts_paths_excluded(client, db, hint):
    resp = client.get("/accounts/login/", HTTP_SEC_FETCH_DEST="document")
    # Renders the login page; no bounce to the identity provider.
    assert resp.status_code == 200


def test_quiet_failure_on_login_required(client, db, hint):
    _, query = start_silent_attempt(client, "/?tab=archive")
    state_id = query["state"][0]
    # The identity provider answers "no session" via the callback.
    resp = client.get(
        f"/accounts/oidc/acme/login/callback/?error=login_required&state={state_id}"
    )
    # Quiet failure: back to the original page, failure cookie written.
    assert resp.status_code == 302
    assert resp["location"] == "/?tab=archive"
    assert resp.cookies[FAILURE_COOKIE].value == HINT_VALUE
    # And no re-attempt on the next page view.
    client.cookies[FAILURE_COOKIE] = HINT_VALUE
    assert_no_attempt(get_page(client))


def test_interactive_error_page_still_visible(client, db, hint):
    """A non-silent (user-initiated) login that fails must still show the
    regular error page."""
    session = client.session
    states = {"stateid1": [{"process": "login", "next": "/"}, 1e12]}
    session[statekit.STATES_SESSION_KEY] = states
    session.save()
    resp = client.get(
        "/accounts/oidc/acme/login/callback/?error=login_required&state=stateid1"
    )
    # The visible authentication-error page is rendered (allauth < 65.4
    # serves it with status 200, newer versions with 401 -- either way, it
    # is a rendered page, not a quiet redirect).
    assert resp.status_code in (200, 401)
    assert "socialaccount/authentication_error.html" in [
        t.name for t in resp.templates
    ]


def test_interactive_login_has_no_prompt_none(client, db, hint):
    resp = client.post("/accounts/oidc/acme/login/")
    assert resp.status_code == 302
    query = parse_qs(urlparse(resp["location"]).query)
    assert "prompt" not in query
    state_id = query["state"][0]
    state = client.session[statekit.STATES_SESSION_KEY][state_id][0]
    assert not state.get("silent")


def test_login_clears_stale_failure_cookie(client, user, hint):
    """An interactive login makes a recorded failure stale; without
    clearing it, a later silent login (e.g. after this session expires)
    would be wrongly suppressed."""
    client.cookies[FAILURE_COOKIE] = HINT_VALUE
    resp = client.post(
        "/accounts/login/", {"login": "john", "password": "secret"}
    )
    assert resp.status_code == 302
    morsel = resp.cookies[FAILURE_COOKIE]
    assert morsel.value == ""
    assert morsel["max-age"] == 0


def test_rp_logout_writes_failure_cookie(client, user, hint):
    client.force_login(user)
    resp = client.post("/accounts/logout/")
    assert resp.status_code == 302
    assert resp.cookies[FAILURE_COOKIE].value == HINT_VALUE


def test_discovery_outage_fails_quietly(client, db, hint, openid_config):
    from unittest.mock import PropertyMock, patch

    from requests import RequestException

    from allauth.socialaccount.providers.openid_connect.views import (
        OpenIDConnectOAuth2Adapter,
    )

    with patch.object(
        OpenIDConnectOAuth2Adapter,
        "openid_config",
        new_callable=PropertyMock,
        side_effect=RequestException("IdP down"),
    ):
        resp = get_page(client)
    # The page is served normally, and the failure is recorded so the next
    # request does not retry.
    assert resp.status_code == 200
    assert resp.cookies[FAILURE_COOKIE].value == HINT_VALUE
