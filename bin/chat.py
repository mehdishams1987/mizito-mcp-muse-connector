#!/usr/bin/env python3
"""Mizito chat helpers: list conversations, read history, send messages.

Usage:
    python3 chat.py dialogs
    python3 chat.py history --dialog <id> [--offset N]
    python3 chat.py send --dialog <id> --text "<text>" [--reply-to <mid>] [--dry-run]
    python3 chat.py start --user <uid>
    python3 chat.py read --dialog <id>
    python3 chat.py message --dialog <id> --message-id <mid>
        --action edit|delete|delete-as-admin|pin|unpin|bookmark|unbookmark [--text "<text>"]
    python3 chat.py conversation --dialog <id>
        --action pin|unpin|mute|unmute|title|invite|remove|make-admin|remove-admin
        [--title "<title>"] [--user <uid>]

Text sends are verified by polling the history for the new message.
Attachments are not supported (upload is a separate step). Sending a
message is a visible action: do it only for a recipient and wording the
user approved. Method shapes come from the open-source Mizito MCP
server's source (Erfouni/mizito-ai-connector, mizito/chat.py, app.py);
only the shapes were read, the server itself was never installed or run.
"""

import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import (
    MizitoError, api_call, fail, html_text, html_to_text, my_uid, sanitize,
)


def _dialogs():
    payload = api_call("chat", "getDialogs", {})
    if isinstance(payload, dict):
        return payload.get("dialogs", [])
    return []


def _messages_count(dialog):
    view = api_call("chat", "getChatView", {"dialog": dialog})
    return (view or {}).get("messages_count") or 0


def _history(dialog, offset=0):
    payload = api_call("chat", "getHistory", {"dialog": dialog, "offset": offset})
    return payload if isinstance(payload, list) else []


def _plain(message):
    return {
        "_id": message.get("_id"),
        "from": message.get("from"),
        "date": message.get("date"),
        "msg_index": message.get("msg_index"),
        "text": html_to_text(message.get("message") or ""),
        "reply_to": message.get("reply_to"),
        "edited": message.get("edited"),
        "deleted": message.get("deleted"),
    }


def main():
    parser = argparse.ArgumentParser(description="Mizito chat helpers.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("dialogs", help="List conversations.")

    p = sub.add_parser("history", help="Read a conversation's messages.")
    p.add_argument("--dialog", required=True)
    p.add_argument("--offset", type=int, default=0)

    p = sub.add_parser("send", help="Send a text message.")
    p.add_argument("--dialog", required=True)
    p.add_argument("--text", required=True)
    p.add_argument("--reply-to", default=None)
    p.add_argument("--dry-run", action="store_true",
                   help="Print the exact payload instead of sending.")

    p = sub.add_parser("start", help="Get or create a private conversation.")
    p.add_argument("--user", required=True)

    p = sub.add_parser("read", help="Mark a conversation as read.")
    p.add_argument("--dialog", required=True)

    p = sub.add_parser("message", help="Edit, delete, pin or bookmark a message.")
    p.add_argument("--dialog", required=True)
    p.add_argument("--message-id", required=True)
    p.add_argument("--action", required=True,
                   choices=["edit", "delete", "delete-as-admin", "pin", "unpin",
                            "bookmark", "unbookmark"])
    p.add_argument("--text", default=None)

    p = sub.add_parser("conversation", help="Pin, mute, rename a group, manage members.")
    p.add_argument("--dialog", required=True)
    p.add_argument("--action", required=True,
                   choices=["pin", "unpin", "mute", "unmute", "title", "invite",
                            "remove", "make-admin", "remove-admin"])
    p.add_argument("--title", default=None)
    p.add_argument("--user", default=None)

    args = parser.parse_args()
    try:
        if args.cmd == "dialogs":
            rows = []
            for d in _dialogs():
                rows.append({
                    "_id": d.get("_id"), "title": d.get("title"),
                    "is_group": d.get("is_group"),
                    "peer_user": d.get("peer_user"),
                    "unread_count": d.get("unread_count"),
                    "messages_count": d.get("messages_count"),
                    "last_message_date": d.get("last_message_date"),
                })
            print(json.dumps({"count": len(rows), "dialogs": rows},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "history":
            messages = [_plain(m) for m in _history(args.dialog, args.offset)]
            print(json.dumps({"dialog": args.dialog, "count": len(messages),
                              "messages": messages}, ensure_ascii=False, indent=2))
            return

        if args.cmd == "send":
            me = my_uid()
            before = _messages_count(args.dialog)
            local_id = random.randint(1, 10 ** 9)
            random_id = random.randint(1, 10 ** 15)
            payload = {
                "_": "message", "_id": local_id, "local": local_id,
                "dialog": args.dialog, "out": True,
                "message": html_text(args.text), "media": None,
                "from": me, "date": int(time.time() * 1000),
                "reply_to": args.reply_to, "mention": [], "seen_count": 1,
                "randomId": random_id, "pending": True,
            }
            if args.dry_run:
                print(json.dumps({"dry_run": True, "payload": payload},
                                 ensure_ascii=False, indent=2))
                return
            api_call("chat", "send", payload)
            sent = None
            for _ in range(3):
                newest = sorted(_history(args.dialog, 0),
                                key=lambda x: x.get("msg_index") or 0, reverse=True)
                for m in newest:
                    if m.get("from") != me or (m.get("msg_index") or 0) <= before:
                        continue
                    if html_to_text(m.get("message")) == args.text:
                        sent = m
                        break
                if sent:
                    break
                time.sleep(0.7)
            print(json.dumps({"sent": True, "dialog": args.dialog,
                              "verified": sent is not None,
                              "message": _plain(sent) if sent else None},
                             ensure_ascii=False, indent=2))
            if not sent:
                raise SystemExit(2)
            return

        if args.cmd == "start":
            for d in _dialogs():
                if d.get("peer_user") == args.user and not d.get("is_group"):
                    print(json.dumps({"conversation_id": d.get("_id"),
                                      "title": d.get("title"), "created": False},
                                     ensure_ascii=False, indent=2))
                    return
            dialog = api_call("chat", "createDialog", {"user": args.user})
            print(json.dumps({"conversation_id": (dialog or {}).get("_id"),
                              "created": True}, ensure_ascii=False, indent=2))
            return

        if args.cmd == "read":
            count = _messages_count(args.dialog)
            api_call("chat", "seen", {"dialog": args.dialog, "seen_count": count})
            print(json.dumps({"dialog": args.dialog, "seen_count": count,
                              "marked_read": True}, ensure_ascii=False, indent=2))
            return

        if args.cmd == "message":
            dialog = {"dialog": args.dialog}
            if args.action == "edit":
                if not args.text:
                    fail(MizitoError("edit needs --text."))
                details = api_call("chat", "getStatusDetails",
                                   {**dialog, "mid": args.message_id}) or {}
                if details and not details.get("can_update"):
                    fail(MizitoError(
                        "Mizito only lets you edit your own message before "
                        "the other side has seen it."))
                api_call("chat", "updateSentMessage",
                         {**dialog, "mid": args.message_id,
                          "newMessage": html_text(args.text)})
            elif args.action in ("delete", "delete-as-admin"):
                endpoint = ("chat.removeSentMessage" if args.action == "delete"
                            else "chat.removeSentMessageAdmin")
                api_call(endpoint, {**dialog, "mid": args.message_id})
            elif args.action in ("pin", "unpin"):
                endpoint = ("chat.addPinMessage" if args.action == "pin"
                            else "chat.removePinMessage")
                api_call(endpoint, {**dialog, "message": args.message_id})
            elif args.action in ("bookmark", "unbookmark"):
                api_call("chat", "toggleBookmark",
                         {**dialog, "mid": args.message_id,
                          "bookmarked": args.action == "bookmark"})
            print(json.dumps({"dialog": args.dialog, "message_id": args.message_id,
                              "action": args.action, "done": True},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "conversation":
            dialog = {"dialog": args.dialog}
            if args.action in ("pin", "unpin"):
                api_call("chat", "pinDialog" if args.action == "pin" else "unpinDialog",
                         dialog)
            elif args.action in ("mute", "unmute"):
                api_call("chat", "saveSettings",
                         {**dialog, "mute": args.action == "mute"})
            elif args.action == "title":
                if not args.title:
                    fail(MizitoError("title needs --title."))
                api_call("chat", "updateTitle", {**dialog, "title": args.title})
            elif args.action == "invite":
                if not args.user:
                    fail(MizitoError("invite needs --user."))
                api_call("chat", "inviteUser", {**dialog, "user": args.user})
            elif args.action == "remove":
                if not args.user:
                    fail(MizitoError("remove needs --user."))
                api_call("chat", "deleteUser", {**dialog, "user": args.user})
            elif args.action in ("make-admin", "remove-admin"):
                if not args.user:
                    fail(MizitoError("make-admin/remove-admin needs --user."))
                api_call("chat", "setAdmin",
                         {**dialog, "user": args.user,
                          "isAdmin": args.action == "make-admin"})
            print(json.dumps({"dialog": args.dialog, "action": args.action,
                              "done": True}, ensure_ascii=False, indent=2))
            return
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
