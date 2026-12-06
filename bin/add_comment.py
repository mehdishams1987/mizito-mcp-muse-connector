#!/usr/bin/env python3
"""Post a comment on a Mizito task (write helper).

Usage:
    python3 add_comment.py --task-id <task_id> --comment "<text>"
    python3 add_comment.py --task-id <task_id> --comment-file <path>

The Mizito internal API is POST /api/{module}/{method} with the task
access token in the body. The comment method name is probed in order
(addComment, createComment, setComment) and the post is verified by
re-reading the task comments afterwards. The token stays inside this
process and is never printed.

Built 2026-12-06 at the user's explicit request ("آره حتما این کار رو
بکن") so comments no longer need the slow browser route.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, resolve_task_token, sanitize

CANDIDATES = ["newComment", "addComment", "createComment"]


def latest_comments(token):
    payload = api_call("tasks", "getComments", {"token": token})
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("comments", "list", "items", "result", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


def main():
    parser = argparse.ArgumentParser(description="Post a comment on a Mizito task.")
    parser.add_argument("--task-id", required=True, help="Task _id from list_tasks.py.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--comment", help="Comment text.")
    group.add_argument("--comment-file", help="File holding the comment text.")
    parser.add_argument("--method", help="Force one method name instead of probing.")
    args = parser.parse_args()
    try:
        text = args.comment
        if args.comment_file:
            with open(args.comment_file, encoding="utf-8") as fh:
                text = fh.read()
        text = text.strip()
        if not text:
            fail(MizitoError("comment text is empty."))
        token = resolve_task_token(args.task_id)
        before = latest_comments(token)
        before_n = len(before)
        methods = [args.method] if args.method else CANDIDATES
        posted = None
        last_error = None
        for method in methods:
            try:
                result = api_call("tasks", method, {
                    "token": token, "comment": text,
                    "attachments": [], "mention": [], "reply_id": None,
                })
            except MizitoError as exc:
                last_error = str(exc)
                continue
            posted = {"method": method, "result": sanitize(result)}
            break
        if posted is None:
            fail(MizitoError(
                "no comment method worked; last error: %s" % (last_error or "unknown",)
            ))
        after = latest_comments(token)
        after_n = len(after)
        # getComments returns newest first.
        verified = (
            after_n == before_n + 1
            and (after[0].get("comment") or "").strip() == text
        ) if after else False
        print(json.dumps(
            {"posted": posted, "comments_before": before_n,
             "comments_after": after_n, "verified": verified},
            ensure_ascii=False, indent=2,
        ))
        if not verified:
            raise SystemExit(2)
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
