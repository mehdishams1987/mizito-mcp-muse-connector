#!/usr/bin/env python3
"""Mizito letters (نامه‌ها / کارتابل) helpers: list, read, send, reply, manage.

Usage:
    python3 inbox.py list [--box inbox|outbox|archived] [--offset N] [--search "..."]
    python3 inbox.py thread --thread-id <id>
    python3 inbox.py send --to <uid,...> --subject "<subject>" --content "<text>"
        [--labels <id,...>] [--dry-run]
    python3 inbox.py reply --thread-id <id> --content "<text>"
        [--to <uid,...>] [--dry-run]
    python3 inbox.py manage --thread-id <id>
        --action archive|unarchive|bookmark|unbookmark|read|set-labels|link|delete
        [--labels <id,...>] [--conversations <id,...>] [--confirm "<subject>"]

Deleting a whole thread is irreversible and needs --confirm with the
letter's exact subject. Sending a letter is a visible action: do it only
for recipients, subject and text the user approved. Method shapes come
from the open-source Mizito MCP server's source (Erfouni/mizito-ai-connector,
mizito/letters.py); only the shapes were read, the server itself was never
installed or run.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, html_text, html_to_text, my_uid, sanitize


def _row(item):
    return {
        "_id": item.get("_id"), "thread": item.get("thread"),
        "subject": item.get("subject"), "from": item.get("from"),
        "send_date": item.get("send_date"), "unread": item.get("unread"),
        "count": item.get("count"),
        "short_content": html_to_text(item.get("short_content") or ""),
    }


def _thread_people(root):
    people = list(root.get("receivers") or [])
    rows = root.get("to") or []
    if isinstance(rows, dict):
        rows = [rows]
    for row in rows:
        user = row.get("user") if isinstance(row, dict) else row
        if user and user not in people:
            people.append(user)
    return people


def main():
    parser = argparse.ArgumentParser(description="Mizito letters helpers.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="List letters in a box.")
    p.add_argument("--box", default="inbox", choices=["inbox", "outbox", "archived"])
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--search", default=None)

    p = sub.add_parser("thread", help="Read a full letter thread.")
    p.add_argument("--thread-id", required=True)

    p = sub.add_parser("send", help="Send a new letter.")
    p.add_argument("--to", required=True, help="Comma-separated user ids.")
    p.add_argument("--subject", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--labels", default="")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("reply", help="Reply in a thread, or refer it to others.")
    p.add_argument("--thread-id", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--to", default=None, help="Comma-separated user ids (referral).")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("manage", help="Archive, bookmark, label, link or delete a thread.")
    p.add_argument("--thread-id", required=True)
    p.add_argument("--action", required=True,
                   choices=["archive", "unarchive", "bookmark", "unbookmark", "read",
                            "set-labels", "link", "delete"])
    p.add_argument("--labels", default="")
    p.add_argument("--conversations", default="")
    p.add_argument("--confirm", default=None,
                   help="For delete: the letter's exact subject.")

    args = parser.parse_args()
    try:
        if args.cmd == "list":
            if args.search:
                payload = {"mode": "search", "offset": args.offset,
                           "from": None, "to": None, "read_unread_status": 0,
                           "has_attach_status": 0, "search_str": args.search,
                           "labels": [], "dialog": None, "date_range": None,
                           "only_secretariat": False, "secretariat_letter_type": 0,
                           "secretariat_register_from": None,
                           "secretariat_register_to": None,
                           "secretariat_sec_num": None}
            else:
                payload = {"mode": args.box, "offset": args.offset}
                if args.box == "outbox":
                    payload["outbox_mode"] = "all"
            letters = api_call("inbox", "getInbox", payload) or []
            items = [_row(it) for it in letters if isinstance(it, dict)]
            print(json.dumps({"box": "search" if args.search else args.box,
                              "offset": args.offset, "count": len(items),
                              "letters": items}, ensure_ascii=False, indent=2))
            return

        if args.cmd == "thread":
            root = api_call("inbox", "getHistory", {"thread": args.thread_id}) or {}
            print(json.dumps(sanitize(root), ensure_ascii=False, indent=2))
            return

        if args.cmd == "send":
            payload = {"to": [u for u in args.to.split(",") if u],
                       "subject": args.subject, "content": html_text(args.content),
                       "attachments": [], "tasks_insert_to_chat_groups": [],
                       "labels": [l for l in args.labels.split(",") if l]}
            if args.dry_run:
                print(json.dumps({"dry_run": True, "payload": payload},
                                 ensure_ascii=False, indent=2))
                return
            result = api_call("inbox", "send", payload)
            print(json.dumps({"sent": True, "result": sanitize(result)},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "reply":
            root = api_call("inbox", "getHistory", {"thread": args.thread_id}) or {}
            if not isinstance(root, dict) or not root.get("_id"):
                fail(MizitoError("letter thread %s was not found." % args.thread_id))
            me = my_uid()
            last = ([root, *(root.get("messages") or [])])[-1]
            if args.to:
                recipients = [u for u in args.to.split(",") if u]
            else:
                people = {last.get("from"), *_thread_people(last)}
                recipients = sorted(p for p in people if p and p != me) or [me]
            payload = {"to": recipients, "subject": "", "content": html_text(args.content),
                       "attachments": [], "tasks_insert_to_chat_groups": [],
                       "labels": [], "reply_to": last.get("_id"),
                       "thread": args.thread_id}
            if args.dry_run:
                print(json.dumps({"dry_run": True, "payload": payload},
                                 ensure_ascii=False, indent=2))
                return
            result = api_call("inbox", "send", payload)
            print(json.dumps({"sent": True, "to": recipients,
                              "result": sanitize(result)},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "manage":
            where = {"thread": args.thread_id}
            if args.action in ("archive", "unarchive"):
                endpoint = "inbox.archive" if args.action == "archive" else "inbox.unArchive"
                api_call(endpoint, where)
            elif args.action in ("bookmark", "unbookmark"):
                api_call("inbox", "toggleBookmark",
                         {**where, "bookmarked": args.action == "bookmark"})
            elif args.action == "read":
                api_call("inbox", "seen", where)
            elif args.action == "set-labels":
                api_call("inbox", "changeMessageLabels",
                         {**where, "labels": [l for l in args.labels.split(",") if l]})
            elif args.action == "link":
                api_call("inbox", "changeMessageDialogs",
                         {**where, "dialogs": [d for d in args.conversations.split(",") if d]})
            elif args.action == "delete":
                root = api_call("inbox", "getHistory", where) or {}
                subject = (root.get("subject") or "").strip()
                if not args.confirm or args.confirm.strip() != subject:
                    fail(MizitoError(
                        "deleting a whole thread is irreversible: call again "
                        "with --confirm %r (the letter's exact subject)."
                        % subject))
                api_call("inbox", "deleteMessage",
                         {"mid": root.get("_id"), "isDeleteThread": True})
            print(json.dumps({"thread": args.thread_id, "action": args.action,
                              "done": True}, ensure_ascii=False, indent=2))
            return
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
