#!/usr/bin/env python3
"""Mizito labels (برچسب‌ها) helpers: list, add, manage.

Usage:
    python3 labels.py list [--kind task|inbox|note|project|customer|deal|payment|minute]
    python3 labels.py add --title "<title>" [--kind <kind>] [--color <color>]
    python3 labels.py manage --label-id <id> --kind <kind>
        --action history|delete|save [--title "<title>"] [--color <color>]
        [--confirm "<title>"]

Deleting a label is irreversible and needs --confirm with the label's
exact title. Some label kinds can only be created by workspace admins.
Method shapes come from the open-source Mizito MCP server's source
(Erfouni/mizito-ai-connector, mizito/notes.py); only the shapes were read,
the server itself was never installed or run.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, sanitize

KINDS = ["task", "inbox", "note", "project", "customer", "deal", "payment", "minute"]
# The API's type strings differ from the kind names for notes and customers.
LABEL_TYPES = {"task": "task", "inbox": "inbox", "note": "notes",
               "project": "project", "customer": "crm", "deal": "deal",
               "payment": "payment", "minute": "minute"}


def _list(kind):
    data = api_call("labels", "getAll", {"type": LABEL_TYPES[kind]}) or {}
    if isinstance(data, dict):
        return data.get("labels") or []
    return []


def main():
    parser = argparse.ArgumentParser(description="Mizito labels helpers.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="List labels of one kind.")
    p.add_argument("--kind", default="task", choices=KINDS)

    p = sub.add_parser("add", help="Create a label.")
    p.add_argument("--title", required=True)
    p.add_argument("--kind", default="task", choices=KINDS)
    p.add_argument("--color", default="grey")

    p = sub.add_parser("manage", help="Show history, rename/recolor or delete a label.")
    p.add_argument("--label-id", required=True)
    p.add_argument("--kind", required=True, choices=KINDS)
    p.add_argument("--action", required=True, choices=["history", "delete", "save"])
    p.add_argument("--title", default=None)
    p.add_argument("--color", default=None)
    p.add_argument("--confirm", default=None,
                   help="For delete: the label's exact title.")

    args = parser.parse_args()
    try:
        if args.cmd == "list":
            labels = _list(args.kind)
            print(json.dumps({"kind": args.kind, "count": len(labels),
                              "labels": sanitize(labels)},
                             ensure_ascii=False, indent=2))
            return

        if args.cmd == "add":
            api_call("labels", "add",
                     {"title": args.title, "color": args.color,
                      "type": LABEL_TYPES[args.kind]})
            labels = _list(args.kind)
            created = [l for l in labels if l.get("title") == args.title]
            print(json.dumps({"created": bool(created),
                              "label": sanitize(created[0]) if created else None},
                             ensure_ascii=False, indent=2))
            if not created:
                raise SystemExit(2)
            return

        if args.cmd == "manage":
            labels = _list(args.kind)
            label = [l for l in labels if l.get("_id") == args.label_id]
            if not label:
                fail(MizitoError("label %s was not found among %s labels."
                                 % (args.label_id, args.kind)))
            label = label[0]
            if args.action == "history":
                history = api_call("labels", "history",
                                   {"label_id": args.label_id}) or []
                print(json.dumps({"label": sanitize(label),
                                  "history": sanitize(history)},
                                 ensure_ascii=False, indent=2))
            elif args.action == "delete":
                title = (label.get("title") or "").strip()
                if not args.confirm or args.confirm.strip() != title:
                    fail(MizitoError(
                        "deleting a label is irreversible: call again with "
                        "--confirm %r (the label's exact title)." % title))
                api_call("labels", "delete",
                         {"label_id": args.label_id, "label_type": LABEL_TYPES[args.kind]})
                print(json.dumps({"label_id": args.label_id, "action": "delete",
                                  "done": True}, ensure_ascii=False, indent=2))
            elif args.action == "save":
                api_call("labels", "save",
                         {"label_id": args.label_id, "type": LABEL_TYPES[args.kind],
                          "title": args.title if args.title is not None else label.get("title"),
                          "color": args.color if args.color is not None else label.get("color")})
                labels = _list(args.kind)
                updated = [l for l in labels if l.get("_id") == args.label_id]
                print(json.dumps({"label": sanitize(updated[0]) if updated else None},
                                 ensure_ascii=False, indent=2))
            return
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
