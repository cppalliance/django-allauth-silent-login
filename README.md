# django-allauth-silent-login

[![CI](https://github.com/cppalliance/django-allauth-silent-login/actions/workflows/ci.yml/badge.svg)](https://github.com/cppalliance/django-allauth-silent-login/actions/workflows/ci.yml)

Zero-click login across a family of related websites, built on top of
[django-allauth](https://docs.allauth.org/). When a user signs in on the
primary site (the OpenID Connect identity provider, "IdP"), and then visits
any of the secondary sites (relying parties, "RPs"), they are signed in
there automatically -- no clicks, no visible round trip on failure.

It works by combining two standard mechanisms:

- **OIDC silent authentication** (`prompt=none`): the RP redirects the
  anonymous visitor to the IdP's authorization endpoint asking it *not* to
  show any UI. If the IdP has a session, the login completes invisibly; if
  not, the IdP reports `login_required` and the visitor is sent straight
  back to the page they asked for.
- **A hint cookie on the shared parent domain** (e.g. `.example.org`): the
  IdP records the timestamp of the user's most recent login in a cookie
  visible to all sites in the family. RPs only ever attempt a silent login
  when that hint is present, and record failures against the hint's value,
  so each fresh login on the IdP allows at most one silent attempt per RP.

Consequences of the design:

- Anonymous visitors without an IdP session are never redirected. Bots and
  crawlers never carry the hint cookie, so they never trigger attempts.
- Logging out of the IdP clears the hint, which stops all further silent
  attempts family-wide. Logging out of an RP records a failure cookie, so
  the very next pageview does not silently sign the user back in.
- Everything is plain HTTP redirects: no JavaScript, no iframes, no
  third-party cookies. The sites must share a parent domain for the hint
  cookie; cross-domain RPs are out of scope.

No changes to django-allauth are needed; the package composes allauth's
public extension points (the provider redirect API and the
`on_authentication_error` adapter hook).

## Requirements

- Django >= 4.2
- django-allauth >= 65.0, with the RP already set up as an OpenID Connect
  client of the IdP (i.e. interactive "Sign in via ..." already works).
- All participating sites share a parent domain (e.g. `example.org` and
  `lists.example.org`).
- HTTPS in production (the cookies are set with `Secure` on HTTPS).

**Important:** silent login can only be zero-click if the RP completes
social logins without any user interaction. In practice that means the RP
should be configured for fully automatic signup for accounts coming from
the IdP, e.g.:

```python
SOCIALACCOUNT_AUTO_SIGNUP = True                # default
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True       # match existing users by verified email
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
ACCOUNT_EMAIL_VERIFICATION = "none"             # the IdP already verified it
```

If the RP would need to show a signup form (e.g. the IdP does not supply
an email address), a first-time visitor's silent attempt would land on
that form, which is not silent. Configure the RP so this cannot happen.

## Installation -- identity provider (the primary site)

```bash
pip install django-allauth-silent-login
```

```python
# settings.py
INSTALLED_APPS += ["allauth_silent_login"]

MIDDLEWARE += ["allauth_silent_login.idp.middleware.LoginHintCookieMiddleware"]
# Must come somewhere after
# "django.contrib.auth.middleware.AuthenticationMiddleware"; appending to
# the end of the list is fine.

SILENT_LOGIN_HINT_COOKIE_DOMAIN = ".example.org"
```

That is all. On every login (any method: password, Google, GitHub, ...)
the site writes a `sso_login_hint` cookie on `.example.org` containing the
login timestamp; on logout (or session expiry) the cookie is cleared.

## Installation -- relying party (a secondary site)

```bash
pip install django-allauth-silent-login
```

```python
# settings.py
INSTALLED_APPS += ["allauth_silent_login"]

MIDDLEWARE += ["allauth_silent_login.rp.middleware.SilentLoginMiddleware"]
# Must come somewhere after
# "django.contrib.auth.middleware.AuthenticationMiddleware"; appending to
# the end of the list is fine.

SOCIALACCOUNT_ADAPTER = "allauth_silent_login.rp.adapter.SilentLoginSocialAccountAdapter"

# The allauth provider to silently sign in with. For an OpenID Connect
# provider this is the `provider_id` from SOCIALACCOUNT_PROVIDERS.
SILENT_LOGIN_PROVIDER = "example"
```

If your project already uses a custom `SOCIALACCOUNT_ADAPTER`, keep the
line above and point `SILENT_LOGIN_ADAPTER_BASE` at your class; it will be
extended rather than replaced:

```python
SILENT_LOGIN_ADAPTER_BASE = "myproject.adapters.MySocialAccountAdapter"
```

## Deployment on Mailman 3 (Postorius / HyperKitty)

No forking of Mailman, Postorius, HyperKitty or django-mailman3 is
required; everything is done in the Django settings file of the web front
end (commonly `/etc/mailman3/settings.py`, or
`/etc/mailman3/mailman-web.py` on some distributions -- whichever file
defines `INSTALLED_APPS` for mailman-web).

1. Install the package into the same virtualenv (or system environment)
   that runs mailman-web:

   ```bash
   /opt/mailman/venv/bin/pip install django-allauth-silent-login
   ```

2. Append to the settings file (this example matches a deployment where
   the IdP is `example.org`, the lists run on `lists.example.org`, and the
   OIDC client is configured with `provider_id = "example"`):

   ```python
   INSTALLED_APPS += ["allauth_silent_login"]
   MIDDLEWARE += ("allauth_silent_login.rp.middleware.SilentLoginMiddleware",)
   SOCIALACCOUNT_ADAPTER = "allauth_silent_login.rp.adapter.SilentLoginSocialAccountAdapter"
   SILENT_LOGIN_PROVIDER = "example"
   ```

   Note that mailman's stock settings define `MIDDLEWARE` as a tuple, so
   append with a tuple as shown (or convert to a list first). The stock
   ordering already has `AuthenticationMiddleware` in the middle, so
   appending at the end is correct.

3. Restart the mailman-web service (e.g. `systemctl restart
   mailman3-web`).

No template changes are needed: the middleware acts before any page
renders, and failures are invisible. The existing interactive "Sign in"
button keeps working exactly as before.

## Settings reference

| Setting | Side | Default | Meaning |
|---|---|---|---|
| `SILENT_LOGIN_HINT_COOKIE_DOMAIN` | IdP | `None` (disabled) | Domain to write the hint cookie on, e.g. `".example.org"`. |
| `SILENT_LOGIN_PROVIDER` | RP | `None` (disabled) | allauth provider ID to attempt silent login with. |
| `SILENT_LOGIN_ADAPTER_BASE` | RP | allauth's default adapter | Import path of the adapter class to extend. |
| `SILENT_LOGIN_EXCLUDE_PATHS` | RP | `["/accounts/"]` | Path prefixes on which no attempt is made. `STATIC_URL`/`MEDIA_URL` are always excluded. |
| `SILENT_LOGIN_HINT_COOKIE_NAME` | both | `"sso_login_hint"` | Must match across the sites. |
| `SILENT_LOGIN_FAILURE_COOKIE_NAME` | RP | `"sso_login_attempted"` | The RP's last-failure cookie. |
| `SILENT_LOGIN_HINT_COOKIE_MAX_AGE` | IdP | `SESSION_COOKIE_AGE` | Lifetime of the hint cookie. |
| `SILENT_LOGIN_FAILURE_COOKIE_MAX_AGE` | RP | 30 days | Lifetime of the failure cookie. |

## How a request flows

On the RP, the middleware considers a silent attempt only for requests
that are all of the following: `GET`; a top-level page navigation
(`Sec-Fetch-Dest: document`, or an HTML `Accept` header for clients that
do not send `Sec-Fetch-*`); not under an excluded path; from an anonymous
user; carrying a hint cookie whose value differs from the failure cookie.

When all conditions hold, the middleware starts allauth's regular provider
login flow programmatically -- same state handling, PKCE and callback as a
button click -- with two differences: the authorization request carries
`prompt=none`, and the stashed state is marked `silent` with the original
URL as the `next` target.

- **IdP has a session:** the callback completes the login and redirects
  back to the original URL. Total cost: two redirects, once per login.
- **IdP has no session:** the IdP redirects back with
  `error=login_required`. The adapter recognizes the silent state,
  redirects to the original URL, and records the hint value in the
  failure cookie so no further attempts are made until the user logs in
  at the IdP again (which mints a fresh hint value).
- **IdP unreachable / misconfigured:** the page is served as if nothing
  happened, and the failure cookie is written likewise.

Interactive logins (the user clicking "Sign in") are completely
unaffected: they do not carry the silent marker, never use `prompt=none`,
and still show the normal error page on failure.

## Logout semantics

- Logout at the **IdP** deletes the hint cookie (the logout response is
  anonymous, and the middleware clears the cookie on any anonymous
  response). Existing RP sessions are not terminated -- same as today --
  but no *new* silent logins happen anywhere.
- Logout at an **RP** writes the failure cookie with the current hint
  value, so the user stays logged out there until they log in at the IdP
  again (or click the RP's sign-in button).
- Any successful login at an **RP** deletes its failure cookie: a
  success renders the recorded failure stale, and keeping it would
  wrongly suppress a future silent login (e.g. after the RP session
  expires while the IdP session is still alive).

## Limitations

- All sites must share a registrable parent domain; this package does
  nothing for RPs on unrelated domains.
- The IdP's discovery document is fetched when an attempt starts (exactly
  as for an interactive login). If the IdP is down, the visitor still gets
  their page; the attempt is skipped quietly.
- allauth's login state has a 10-minute TTL; a silent round trip takes
  seconds, so this only matters if the IdP stalls mid-redirect, in which
  case the visitor may see allauth's error page once.
- IdP-initiated single logout (terminating RP sessions when the user logs
  out of the IdP) is not part of this package.
- If the RP serves anonymous traffic through a full-page cache or CDN,
  cached pages bypass Django entirely, so silent login simply does not
  trigger on cache hits. The redirect responses themselves carry
  ``Set-Cookie`` and ``Vary: Cookie`` (via Django's session middleware)
  and will not be cached by a well-behaved cache.

## Running the tests

```bash
pip install -e ".[tests]"
python -m pytest
```
