#!/usr/bin/env python3
"""Call any Mizito internal API method (generic write/read helper).

Usage:
    python3 call.py --module tasks --method getComments --task-id <id>
    python3 call.py --module tasks --method setCompleted --task-id <id> \
        --params-json '{"completed": true}'

With --task-id the task access token is resolved in-process and merged
into the params as "token" (unless the params already carry one). Without
--task-id the params are sent as given. The token is never printed.

Method names and shapes come from the open-source Mizito MCP server's API
map (Erfouni/mizito-ai-connector, API_MAP.md / docs/site-map/api.md); only
the names were read, the server itself was never installed or run here.
Writes need the user's approval for the specific action.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, resolve_task_token, sanitize


def main():
    parser = argparse.ArgumentParser(description="Call a Mizito API method.")
    parser.add_argument("--module", required=True, help="API module, e.g. tasks.")
    parser.add_argument("--method", required=True, help="API method, e.g. getComments.")
    parser.add_argument("--task-id", help="Task _id; its access token is merged as token.")
    parser.add_argument("--params-json", default="{}", help="Extra params as JSON.")
    args = parser.parse_args()
    try:
        params = json.loads(args.params_json)
        if not isinstance(params, dict):
            fail(MizitoError("--params-json must be a JSON object."))
        if args.task_id and "token" not in params:
            params["token"] = resolve_task_token(args.task_id)
        result = api_call(args.module, args.method, params)
        print(json.dumps(sanitize(result), ensure_ascii=False, indent=2))
    except MizitoError as exc:
        fail(exc)


if __name__ == "__main__":
    main()
