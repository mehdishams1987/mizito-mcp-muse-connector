#!/usr/bin/env python3
"""Write helpers for Mizito tasks (named subcommands).

Usage:
    python3 task_write.py complete --task-id <id> [--undo]
    python3 task_write.py progress --task-id <id> --value <0-100>
    python3 task_write.py deadline --task-id <id> --deadline <ISO>|none
    python3 task_write.py snooze --task-id <id> --alarm-at <ISO>|none
    python3 task_write.py bookmark --task-id <id> [--undo]
    python3 task_write.py checklist --task-id <id> --checklist-id <id> [--unchecked]
    python3 task_write.py edit-comment --task-id <id> --comment-id <id> --text "<text>"
    python3 task_write.py delete-comment --task-id <id> --comment-id <id>
    python3 task_write.py add --title "<title>" --project <project_id>
        [--notes "<notes>"] [--assignee <uid,...>] [--deadline <ISO>]

Each write is verified by re-reading the task afterwards. The task access
token stays inside this process and is never printed. Method shapes come
from the open-source Mizito MCP server's API map (Erfouni/mizito-ai-connector);
only the names were read, the server itself was never installed or run here.
Writes need the user's approval for the specific action.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, resolve_task_token, sanitize


def get_task(token):
    return api_call("tasks", "get", {"token": token})


def get_comments(token):
    payload = api_call("tasks", "getComments", {"token": token})
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("comments", "list", "items", "result", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


def main():
    parser = argparse.ArgumentParser(description="Write helpers for Mizito tasks.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("complete", help="Mark a task completed (or undo).")
    p.add_argument("--task-id", required=True)
    p.add_argument("--undo", action="store_true")

    p = sub.add_parser("progress", help="Set task progress 0-100.")
    p.add_argument("--task-id", required=True)
    p.add_argument("--value", required=True, type=int)

    p = sub.add_parser("deadline", help="Set or clear the deadline (ISO 8601 or 'none').")
    p.add_argument("--task-id", required=True)
    p.add_argument("--deadline", required=True)

    p = sub.add_parser("snooze", help="Set or clear the reminder (ISO 8601 or 'none').")
    p.add_argument("--task-id", required=True)
    p.add_argument("--alarm-at", required=True)

    p = sub.add_parser("bookmark", help="Bookmark a task (or undo).")
    p.add_argument("--task-id", required=True)
    p.add_argument("--undo", action="store_true")

    p = sub.add_parser("checklist", help="Check/uncheck a checklist item.")
    p.add_argument("--task-id", required=True)
    p.add_argument("--checklist-id", required=True)
    p.add_argument("--unchecked", action="store_true")

    p = sub.add_parser("edit-comment", help="Edit a task comment.")
    p.add_argument("--task-id", required=True)
    p.add_argument("--comment-id", required=True)
    p.add_argument("--text", required=True)

    p = sub.add_parser("delete-comment", help="Delete a task comment.")
    p.add_argument("--task-id", required=True)
    p.add_argument("--comment-id", required=True)

    p = sub.add_parser("add", help="Create a task (project is required).")
    p.add_argument("--title", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--notes", default="")
    p.add_argument("--assignee", default="")
    p.add_argument("--deadline", default=None)
    p.add_argument("--labels", default="",
                   help="Comma-separated label ids (labels.py list --kind task).")
    p.add_argument("--no-announce", action="store_true",
                   help="Do NOT announce the task in the project group "
                   "(default announces, like the web form).")

    p = sub.add_parser("edit", help="Edit a task's title, notes or assignees (whole-task save).")
    p.add_argument("--task-id", required=True)
    p.add_argument("--title", default=None)
    p.add_argument("--notes", default=None)
    p.add_argument("--assignee", default=None,
                   help="Comma-separated user ids; replaces the assignee list.")
    p.add_argument("--add-assignee", default=None,
                   help="One user id to append to the assignee list.")

    args = parser.parse_args()
    try:
        if args.cmd == "add":
            # The web form announces a new task in the project group
            # (insert_to_chat_group) whenever the project has a dialog;
            # without it the task gets no dialog link and later comments
            # and completions leave no trace in the group either.
            dialog = None
            if not args.no_announce:
                try:
                    full = api_call("projects", "full", {"project_id": args.project})
                    dialog = (full or {}).get("dialog")
                except MizitoError:
                    dialog = None
            params = {
                "title": args.title, "notes": args.notes,
                "assignee": [a for a in args.assignee.split(",") if a],
                "project": args.project, "kanban_board": None,
                "labels": [l for l in args.labels.split(",") if l],
                "attachments": [], "deleted": False, "alarm_options": None,
                "progress": 0, "weight": 1, "responsible": None,
                "checklist": [], "from_chat": False, "from_minute": False,
                "insert_to_chat_group": bool(dialog),
            }
            if args.deadline:
                params["deadline"] = args.deadline
            result = api_call("tasks", "add", params)
            print(json.dumps({"created": sanitize(result)}, ensure_ascii=False, indent=2))
            return

        token = resolve_task_token(args.task_id)
        task = get_task(token)
        project = task.get("project")
        verified = None

        if args.cmd == "complete":
            completed = not args.undo
            api_call("tasks", "setCompleted",
                     {"token": token, "completed": completed, "project": project})
            after = get_task(token)
            verified = after.get("completed") is completed
        elif args.cmd == "progress":
            if not 0 <= args.value <= 100:
                fail(MizitoError("progress must be 0-100."))
            api_call("tasks", "updateProgress", {"token": token, "progress": args.value})
            after = get_task(token)
            verified = after.get("progress") == args.value
        elif args.cmd == "deadline":
            deadline = None if args.deadline == "none" else args.deadline
            api_call("tasks", "updateDeadline",
                     {"token": token, "project": project, "deadline": deadline})
            after = get_task(token)
            verified = (after.get("deadline") or None) == deadline
        elif args.cmd == "snooze":
            alarm_at = None if args.alarm_at == "none" else args.alarm_at
            api_call("tasks", "snooze",
                     {"token": token, "project": project, "alarm_at": alarm_at,
                      "update_repeat_base": False})
            after = get_task(token)
            verified = (after.get("alarm_at") or None) == alarm_at
        elif args.cmd == "bookmark":
            api_call("tasks", "toggleBookmark",
                     {"token": token, "bookmarked": not args.undo})
            after = get_task(token)
            verified = after.get("bookmarked") is (not args.undo)
        elif args.cmd == "checklist":
            api_call("tasks", "setChecklistCheckedValue",
                     {"token": token, "checklistId": args.checklist_id,
                      "checked": not args.unchecked})
            after = get_task(token)
            item = [c for c in (after.get("checklist") or [])
                    if c.get("_id") == args.checklist_id]
            verified = bool(item) and item[0].get("checked") is (not args.unchecked)
        elif args.cmd == "edit-comment":
            api_call("tasks", "editComment",
                     {"token": token, "commentId": args.comment_id,
                      "newComment": args.text})
            comments = get_comments(token)
            item = [c for c in comments if c.get("_id") == args.comment_id]
            verified = bool(item) and (item[0].get("comment") or "").strip() == args.text.strip()
        elif args.cmd == "delete-comment":
            api_call("tasks", "deleteComment",
                     {"token": token, "commentId": args.comment_id})
            comments = get_comments(token)
            verified = all(c.get("_id") != args.comment_id for c in comments)
        elif args.cmd == "edit":
            # tasks.save replaces the whole task: fetch it, change only the
            # requested fields, send everything back unchanged otherwise.
            payload = {
                "task_id": args.task_id, "token": token,
                "title": task.get("title"), "notes": task.get("notes") or "",
                "assignee": list(task.get("assignee") or []),
                "project": task.get("project"),
                "kanban_board": task.get("kanban_board"),
                "labels": task.get("labels") or [],
                "attachments": task.get("attachments") or [],
                "deleted": task.get("deleted") or False,
                "alarm_options": task.get("alarm_options"),
                "progress": task.get("progress") or 0,
                "weight": task.get("weight") or 1,
                "responsible": task.get("responsible"),
                "checklist": task.get("checklist") or [],
                "from_chat": False, "from_minute": False,
                "insert_to_chat_group": False,
            }
            if task.get("deadline"):
                payload["deadline"] = task["deadline"]
            if args.title is not None:
                payload["title"] = args.title
            if args.notes is not None:
                payload["notes"] = args.notes
            if args.assignee is not None:
                payload["assignee"] = [a for a in args.assignee.split(",") if a]
            if args.add_assignee and args.add_assignee not in payload["assignee"]:
                payload["assignee"].append(args.add_assignee)
            api_call("tasks", "save", payload)
            after = get_task(token)
            verified = (
                (args.title is None or after.get("title") == args.title)
                and (args.notes is None or (after.get("notes") or "") == args.notes)
                and (args.add_assignee is None or args.add_assignee in (after.get("assignee") or []))
                and (args.assignee is None or (after.get("assignee") or []) == payload["assignee"])
            )
        print(json.dumps({"ok": True, "verified": verified,
                          "task_id": args.task_id, "cmd": args.cmd},
                         ensure_ascii=False, indent=2))
        if not verified:
            raise SystemExit(2)
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
