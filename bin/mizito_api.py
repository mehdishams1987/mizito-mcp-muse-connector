"""Shared transport for the Mizito custom connector (read and write).

Uses only the Python standard library. The credential lives in the
registered connection ``custom.mizito`` and is applied as an ``hsurr:``
surrogate in the ``x-token`` header. Nothing here ever prints, logs or
returns a session token or a task access token.
"""

from __future__ import annotations

import html as _html
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

try:
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import add_surrogate_to_request, read_json_response
    _MUSE_CREDENTIALS = True
except Exception:
    # Standalone use (outside Muse): the token comes from MIZITO_TOKEN.
    _MUSE_CREDENTIALS = False


def _apply_auth(request):
    """Attach the Mizito session token.

    Inside Muse the token comes from the registered ``custom.mizito``
    connection (applied as a surrogate, never visible here). Standalone,
    it comes from the ``MIZITO_TOKEN`` environment variable — copy it with
    ``copy(localStorage.token)`` in the office.mizito.ir browser console.
    """
    if _MUSE_CREDENTIALS:
        add_surrogate_to_request(request, CREDENTIAL, allowed_hosts=ALLOWED_HOSTS)
        return
    token = os.environ.get("MIZITO_TOKEN", "").strip()
    if not token:
        raise MizitoError(
            "no Mizito token: set the MIZITO_TOKEN environment variable "
            "(copy(localStorage.token) in the office.mizito.ir browser console)."
        )
    request.add_header("x-token", token)


def _read_json(response):
    if _MUSE_CREDENTIALS:
        return read_json_response(response)
    body = response.read()
    try:
        return json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise MizitoError("provider response was not valid JSON") from exc

API_BASE = "https://app.mizito.ir"
CDN_BASE = "https://cdn1.mizito.ir"
CREDENTIAL = "custom.mizito"
ALLOWED_HOSTS = ["app.mizito.ir", "cdn1.mizito.ir"]
API_TIMEOUT = 30
DOWNLOAD_TIMEOUT = 60

_JWT_RE = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")


class MizitoError(RuntimeError):
    """An error talking to Mizito, with the HTTP status when known."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise MizitoError("redirect refused, verify the endpoint")


def _looks_like_jwt(value):
    return isinstance(value, str) and bool(_JWT_RE.match(value))


def sanitize(value):
    """Drop credential material from a response before it is printed.

    A task access token is a JWT that embeds the session token in plain
    base64, so every ``access_token`` key is removed. A ``content`` value
    is removed only when it looks like a JWT, because letters also carry
    a ``content`` field that holds their HTML text.
    """
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == "access_token":
                continue
            if key == "content" and _looks_like_jwt(item):
                continue
            out[key] = sanitize(item)
        return out
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value


def api_call(module, method, params=None, timeout=API_TIMEOUT):
    """POST one Mizito internal API call and return its JSON body."""
    url = f"{API_BASE}/api/{module}/{method}"
    body = json.dumps(params or {}).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST")
    request.add_header("Content-Type", "application/json")
    _apply_auth(request)
    try:
        with urllib.request.build_opener(NoRedirect()).open(
            request, timeout=timeout
        ) as response:
            return _read_json(response)
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace").strip()
        except Exception:
            detail = ""
        if exc.code == 401:
            raise MizitoError(
                "Mizito answered 401, the session token is expired or "
                "invalid. Fetch a fresh token from the Mizito browser "
                "console and reconnect.",
                status=401,
            ) from exc
        raise MizitoError(
            "Mizito answered HTTP %d%s"
            % (exc.code, (": " + detail[:500]) if detail else ""),
            status=exc.code,
        ) from exc
    except urllib.error.URLError as exc:
        raise MizitoError("could not reach Mizito: %s" % (exc.reason,)) from exc


def extract_list(payload):
    """Pull the task list out of a tasks response, whatever its wrapper."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("tasks", "list", "items", "result", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


def resolve_task_token(task_id):
    """Find a task by _id and return its internal access token.

    The token stays inside this process. It is never printed, logged or
    returned to the caller.
    """
    scopes = [
        {"inbox": True, "sort_type": "default", "filter": None, "from": 0},
        {"outbox": True, "sort_type": "default", "filter": None, "from": 0},
        {"done_timeline": True, "filter": {}, "from": 0},
    ]
    for params in scopes:
        try:
            payload = api_call("tasks", "upcoming", params)
        except MizitoError:
            continue
        for item in extract_list(payload):
            if not isinstance(item, dict):
                continue
            if item.get("_id") == task_id or item.get("id") == task_id:
                token = item.get("access_token")
                if token:
                    return token
    # A task assigned to someone else is not in my inbox/outbox: scan the
    # projects I can see (the project list carries each task's token).
    try:
        projects = api_call("projects", "getList", {})
        project_ids = []
        if isinstance(projects, dict):
            for key in ("projects", "list", "items", "result", "data"):
                if isinstance(projects.get(key), list):
                    project_ids = [p.get("_id") for p in projects[key]
                                   if isinstance(p, dict) and p.get("_id")]
                    break
        elif isinstance(projects, list):
            project_ids = [p.get("_id") for p in projects
                           if isinstance(p, dict) and p.get("_id")]
    except MizitoError:
        project_ids = []
    for project_id in project_ids:
        try:
            payload = api_call("tasks", "upcoming",
                               {"project_id": project_id, "all": True,
                                "sort_type": "default", "filter": None, "from": 0})
        except MizitoError:
            continue
        for item in extract_list(payload):
            if not isinstance(item, dict):
                continue
            if item.get("_id") == task_id or item.get("id") == task_id:
                token = item.get("access_token")
                if token:
                    return token
    raise MizitoError(
        "task %s was not found in your tasks, followed tasks, completed "
        "tasks or visible projects. It may belong to a project you cannot "
        "see." % (task_id,)
    )


def find_attachment(node, file_id):
    """Search a response tree for an attachment with this file_id.

    Returns the attachment object, or None. The match is a dict whose
    file_id, _id or id equals the requested id.
    """
    if isinstance(node, dict):
        if node.get("file_id") == file_id:
            return node
        if node.get("_id") == file_id or node.get("id") == file_id:
            return node
        for item in node.values():
            found = find_attachment(item, file_id)
            if found is not None:
                return found
    elif isinstance(node, list):
        for item in node:
            found = find_attachment(item, file_id)
            if found is not None:
                return found
    return None


def resolve_file_content(file_id, source):
    """Resolve a file_id to its download content value using its source.

    The source is task:<task_id>, conversation:<dialog>:<message_id> or
    letter:<thread_id>. The content value stays inside this process.
    """
    if not source:
        raise MizitoError(
            "read_file needs a --source so it can find the file, for "
            "example --source task:<task_id>."
        )
    if source.startswith("task:"):
        task_id = source.split(":", 1)[1]
        token = resolve_task_token(task_id)
        task = api_call("tasks", "get", {"token": token})
        attachment = find_attachment(task, file_id)
    elif source.startswith("conversation:"):
        parts = source.split(":")
        if len(parts) != 3:
            raise MizitoError(
                "a conversation source looks like "
                "conversation:<dialog_id>:<message_id>."
            )
        history = api_call("chat", "getHistory", {"dialog": parts[1], "offset": 0})
        attachment = find_attachment(history, file_id)
    elif source.startswith("letter:"):
        thread = source.split(":", 1)[1]
        thread_data = api_call("inbox", "getHistory", {"thread": thread})
        attachment = find_attachment(thread_data, file_id)
    else:
        raise MizitoError(
            "unknown --source %r, use task:, conversation: or letter:." % (source,)
        )
    if attachment is None:
        raise MizitoError(
            "file %s was not found in %s." % (file_id, source)
        )
    content = attachment.get("content")
    if not content:
        raise MizitoError(
            "file %s has no download content in %s." % (file_id, source)
        )
    name = (
        attachment.get("file_name")
        or attachment.get("name")
        or attachment.get("title")
        or file_id
    )
    return content, name


def download_file_bytes(content):
    """Turn a file content value into raw bytes via the Mizito CDN."""
    link = api_call("content", "getDownloadLink", {"content": content})
    token = None
    if isinstance(link, str):
        token = link
    elif isinstance(link, dict):
        for key in ("token", "dl", "url", "link", "download_token", "download"):
            value = link.get(key)
            if isinstance(value, str) and value:
                token = value.rsplit("/", 1)[-1]
                break
    if not token:
        raise MizitoError("content.getDownloadLink returned no download token.")
    url = "%s/cdn/dl/%s" % (CDN_BASE, token)
    request = urllib.request.Request(url, method="GET")
    _apply_auth(request)
    try:
        with urllib.request.build_opener(NoRedirect()).open(
            request, timeout=DOWNLOAD_TIMEOUT
        ) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise MizitoError(
            "file download answered HTTP %d." % (exc.code,), status=exc.code
        ) from exc
    except urllib.error.URLError as exc:
        raise MizitoError("could not reach the file CDN: %s" % (exc.reason,)) from exc


def html_text(text):
    """Mizito message/letter/comment bodies are HTML; keep the text literal."""
    return _html.escape(text or "").replace("\n", "<br>")


def html_to_text(value):
    """Best-effort HTML back to plain text for comparing sent messages."""
    if not value:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return _html.unescape(text)


def my_uid():
    """The logged-in user's workspace id (cached per process)."""
    if not hasattr(my_uid, "_cached"):
        me = api_call("workspace", "userId", {})
        my_uid._cached = me.get("uid")
        if not my_uid._cached:
            raise MizitoError("workspace.userId returned no uid.")
    return my_uid._cached


def fail(error):
    """Print an error as JSON on stderr and exit non-zero."""
    payload = {"error": str(error)}
    status = getattr(error, "status", None)
    if status is not None:
        payload["status"] = status
    print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
    raise SystemExit(1)
