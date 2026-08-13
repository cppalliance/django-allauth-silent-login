from unittest.mock import PropertyMock, patch

import pytest


OPENID_CONFIG = {
    "authorization_endpoint": "https://idp.acme.example/authorize",
    "token_endpoint": "https://idp.acme.example/token",  # nosec
    "userinfo_endpoint": "https://idp.acme.example/userinfo",
}

HINT_COOKIE = "sso_login_hint"
FAILURE_COOKIE = "sso_login_attempted"
HINT_VALUE = "1700000000"


@pytest.fixture(autouse=True)
def openid_config():
    """Serve the identity provider's discovery document from a canned dict,
    so no network I/O happens in tests."""
    from allauth.socialaccount.providers.openid_connect.views import (
        OpenIDConnectOAuth2Adapter,
    )

    with patch.object(
        OpenIDConnectOAuth2Adapter,
        "openid_config",
        new_callable=PropertyMock,
        return_value=OPENID_CONFIG,
    ):
        yield OPENID_CONFIG


@pytest.fixture
def hint(client):
    client.cookies[HINT_COOKIE] = HINT_VALUE
    return HINT_VALUE


@pytest.fixture
def user(db, django_user_model):
    return django_user_model.objects.create_user(username="john", password="secret")  # nosec
