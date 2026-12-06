#!/usr/bin/env python3
"""Print one Mizito task with its comments.

Usage:
    python3 get_task.py --task-id <task_id>
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, resolve_task_token, sanitize


def main():
    parser = argparse.ArgumentParser(
        description="Read one Mizito task and its comments.")
    parser.add_argument("--task-id", required=True,
                        help="Task _id from list_tasks.py.")
    args = parser.parse_args()
    try:
        token = resolve_task_token(args.task_id)
        task = api_call("tasks", "get", {"token": token})
        comments = api_call("tasks", "getComments", {"token": token})
    except MizitoError as exc:
        fail(exc)
    print(json.dumps(
        {"task": sanitize(task), "comments": sanitize(comments)},
        ensure_ascii=False, indent=2,
    ))


if __name__ == "__main__":
    main()
