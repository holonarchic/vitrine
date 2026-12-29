"""One HTTP call, with failures split by whether the post might have gone out."""

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request


class Refused(Exception):
    """Nothing was published. Safe to fix and try again."""


class Uncertain(Exception):
    """The request may have gone through. Someone has to look before a retry."""


def request(method, url, *, headers=None, data=None, form=None, publishes=False):
    """Return the decoded JSON reply. Set `publishes` on the call that makes a post public."""
    headers = {"User-Agent": "vitrine", "Accept": "application/json", **(headers or {})}
    body = None
    if data is not None:
        body, headers["Content-Type"] = json.dumps(data).encode(), "application/json"
    elif form is not None:
        body = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    where = f"{method} {urllib.parse.urlsplit(url).netloc}"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, body, headers, method=method), timeout=30
        ) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as e:
        detail = f"{where} answered {e.code}: {e.read(300).decode('utf-8', 'replace')}"
        if publishes and e.code >= 500:
            raise Uncertain(detail) from e
        raise Refused(detail) from e
    except (OSError, http.client.HTTPException) as e:
        raise (Uncertain if publishes else Refused)(f"{where} failed: {e}") from e
    try:
        return json.loads(raw) if raw else {}
    except ValueError as e:
        raise (Uncertain if publishes else Refused)(f"{where} sent a reply that isn't JSON") from e
