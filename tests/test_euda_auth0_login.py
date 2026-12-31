"""Self-check: Auth0 login only sends the password to VW's own login host.

Run inside the HA container (needs aiohttp + bs4): python3 tests/test_euda_auth0_login.py
"""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "custom_components/volkswagen_connect/eu_data_act.py"
_spec = importlib.util.spec_from_file_location("eu_data_act", _SRC)
eu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eu)

GOOD = f"https://{eu.AUTH0_HOST}/u/login?state=s"
FORM = '<form action="{}"><input name="state" value="s"><input name="username"><input name="password"></form>'


class _Response:
    def __init__(self, url: str, body: str = "", status: int = 200) -> None:
        self.url, self._body, self.status = url, body, status

    async def text(self) -> str:
        return self._body

    async def read(self) -> bytes:
        return self._body.encode()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> None:
        return None


class _Session:
    def __init__(self, login_url: str, action: str) -> None:
        self.login_url, self.action, self.posts = login_url, action, []

    def get(self, url, **kwargs):
        if "/services/redirect/authentication" in url:
            body = f'<a href="https://{eu.AUTH0_HOST}/authorize?client_id=x">'
            return _Response(url, body)
        if "/authorize" in url:
            return _Response(self.login_url, FORM.format(self.action))
        return _Response(url, "[]")

    def post(self, url, data=None, **kwargs):
        self.posts.append((url, data))
        return _Response(f"{eu.BASE_URL}/de/de/user.html")


def _run(login_url: str, action: str):
    client = eu.EuDataActClient.__new__(eu.EuDataActClient)
    session = _Session(login_url, action)
    client._session, client._email, client._password = session, "a@example.com", "pw"
    client._country, client._brand, client._logged_in = "de", eu.DEFAULT_BRAND, False
    error = None
    try:
        asyncio.run(client._login_flow_auth0())
    except eu.EuDataActError as err:
        error = err
    return session.posts, error, client._logged_in


posts, error, ok = _run(GOOD, "/u/login?state=s")
assert error is None and ok and len(posts) == 1, (posts, error)
assert posts[0][0] == GOOD and posts[0][1]["password"] == "pw"

for login_url, action in (
    (f"https://{eu.AUTH0_HOST}.example.com/u/login", "/u/login"),  # look-alike host
    (GOOD, "https://evil.example.com/login"),  # foreign form target
    (GOOD, f"https://{eu.AUTH0_HOST}.example.com/login"),
    (GOOD, f"http://{eu.AUTH0_HOST}/u/login"),  # no TLS
):
    posts, error, ok = _run(login_url, action)
    assert not posts and error is not None and not ok, (login_url, action, posts)

print("ok")
