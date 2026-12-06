#!/usr/bin/env python3
"""Mizito notes (یادداشت‌ها) helpers: list, create, update, manage.

Usage:
    python3 notes.py list [--archived]
    python3 notes.py create --title "<title>" [--text "<text>"] [--color white|red|orange|yellow|grey|blue|cyan|green]
        [--checklist "a,b"] [--labels <id,...>]
    python3 notes.py update --note-id <id> [--title "<title>"] [--text "<text>"] [--color <color>]
        [--labels <id,...>] [--add-checklist "a,b"]
    python3 notes.py manage --note-id <id>
        --action archive|unarchive|pin|unpin|delete|restore|check|uncheck [--item-index N]

Notes are personal: nobody else sees them. Deleting moves a note to the
trash; restore brings it back. Method shapes come from the open-source
Mizito MCP server's source (Erfouni/mizito-ai-connector, mizito/notes.py);
only the shapes were read, the server itself was never installed or run.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, sanitize

COLORS = ["white", "red", "orange", "yellow", "grey", "blue", "cyan", "green"]


def _find_note(note_id):
    for query in ({}, {"archived": True}):
        notes = api_call("notes", "getAll", query) or []
        for note in notes:
            if note.get("_id") == note_id:
                return note
    raise MizitoError("note %s was not found." % note_id)


def main():
    parser = argparse.ArgumentParser(description="Mizito notes helpers.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="List personal notes.")
    p.add_argument("--archived", action="store_true")

    p = sub.add_parser("create", help="Create a note.")
    p.add_argument("--title", required=True)
    p.add_argument("--text", default="")
    p.add_argument("--color", default="white", choices=COLORS)
    p.add_argument("--checklist", default="")
    p.add_argument("--labels", default="")

    p = sub.add_parser("update", help="Edit a note (omitted fields stay).")
    p.add_argument("--note-id", required=True)
    p.add_argument("--title", default=None)
    p.add_argument("--text", default=None)
    p.add_argument("--color", default=None, choices=COLORS)
    p.add_argument("--labels", default=None)
    p.add_argument("--add-checklist", default="")

    p = sub.add_parser("manage", help="Archive, pin, delete/restore, tick a checklist item.")
    p.add_argument("--note-id", required=True)
    p.add_argument("--action", required=True,
                   choices=["archive", "unarchive", "pin", "unpin", "delete",
                            "restore", "check", "uncheck"])
    p.add_argument("--item-index", type=int, default=None)

    args = parser.parse_args()
    try:
        if args.cmd == "list":
            notes = api_call("notes", "getAll",
                             {"archived": True} if args.archived else {}) or []
            print(json.dumps({"archived": args.archived, "count": len(notes),
                              "notes": sanitize(notes)},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "create":
            payload = {"title": args.title, "note": args.text, "photo": None,
                       "color": args.color,
                       "labels": [l for l in args.labels.split(",") if l],
                       "checklist": [{"checked": False, "title": item}
                                     for item in args.checklist.split(",") if item]}
            result = api_call("notes", "create", payload)
            print(json.dumps({"created": True, "note": sanitize(result)},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "update":
            note = _find_note(args.note_id)
            payload = {k: note.get(k) for k in
                       ("_id", "title", "note", "photo", "color", "checklist", "labels")
                       if k in note}
            for key, value in (("title", args.title), ("note", args.text),
                               ("color", args.color)):
                if value is not None:
                    payload[key] = value
            if args.add_checklist:
                payload["checklist"] = list(note.get("checklist") or []) + [
                    {"checked": False, "title": t}
                    for t in args.add_checklist.split(",") if t]
            result = api_call("notes", "update", payload)
            if args.labels is not None:
                api_call("notes", "setLabels",
                         {"note_id": args.note_id,
                          "labels": [l for l in args.labels.split(",") if l]})
                result = _find_note(args.note_id)
            print(json.dumps({"note": sanitize(result)}, ensure_ascii=False, indent=2))
            return

        if args.cmd == "manage":
            if args.action in ("archive", "unarchive"):
                api_call("notes", "archiveNote",
                         {"note_id": args.note_id, "archived": args.action == "archive"})
            elif args.action in ("pin", "unpin"):
                api_call("notes", "updatePinState",
                         {"pinned": args.action == "pin", "noteId": args.note_id})
            elif args.action in ("delete", "restore"):
                api_call("notes", "deleteNote",
                         {"note_id": args.note_id, "deleted": args.action == "delete"})
            else:
                if args.item_index is None:
                    fail(MizitoError("check/uncheck needs --item-index."))
                api_call("notes", "setChecklistValue",
                         {"note_id": args.note_id, "check_index": args.item_index,
                          "checked": args.action == "check"})
            print(json.dumps({"note_id": args.note_id, "action": args.action,
                              "done": True}, ensure_ascii=False, indent=2))
            return
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
