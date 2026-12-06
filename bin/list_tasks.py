#!/usr/bin/env python3
"""List Mizito tasks.

Usage:
    python3 list_tasks.py --scope mine
    python3 list_tasks.py --scope following
    python3 list_tasks.py --scope project --project-id <project_id>
    python3 list_tasks.py --scope done --offset 20
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, extract_list, fail, sanitize


def build_params(scope, project_id, offset):
    base = {"sort_type": "default", "filter": None, "from": offset}
    if scope == "mine":
        return {"inbox": True, **base}
    if scope == "following":
        return {"outbox": True, **base}
    if scope == "project":
        if not project_id:
            raise MizitoError("scope project needs --project-id.")
        return {"project_id": project_id, "all": True, **base}
    if scope == "done":
        return {"done_timeline": True, "filter": {}, "from": offset}
    raise MizitoError("unknown --scope %r." % (scope,))


def main():
    parser = argparse.ArgumentParser(description="List Mizito tasks.")
    parser.add_argument(
        "--scope",
        default="mine",
        choices=["mine", "following", "project", "done"],
        help="mine is tasks assigned to you, following is tasks you follow, "
        "project is one project, done is completed tasks.",
    )
    parser.add_argument("--project-id", default=None,
                        help="Project id, required with --scope project.")
    parser.add_argument("--offset", type=int, default=0,
                        help="Skip this many tasks.")
    args = parser.parse_args()
    try:
        params = build_params(args.scope, args.project_id, args.offset)
        result = api_call("tasks", "upcoming", params)
    except MizitoError as exc:
        fail(exc)
    tasks = sanitize(extract_list(result))
    print(json.dumps(
        {"scope": args.scope, "count": len(tasks), "tasks": tasks},
        ensure_ascii=False, indent=2,
    ))


if __name__ == "__main__":
    main()
