#!/usr/bin/env python3
"""Search Mizito chat messages.

Usage:
    python3 search_messages.py --query <text>
    python3 search_messages.py --query <text> --scope customers --offset 20
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, sanitize


def main():
    parser = argparse.ArgumentParser(description="Search Mizito messages.")
    parser.add_argument("--query", required=True,
                        help="Words to search for, Persian or English.")
    parser.add_argument("--scope", default="chat",
                        choices=["chat", "customers"],
                        help="chat searches every conversation, customers "
                        "searches CRM customer files.")
    parser.add_argument("--offset", type=int, default=0,
                        help="Skip this many results.")
    args = parser.parse_args()
    try:
        result = api_call("chat", "search", {
            "mode": args.scope,
            "search_str": args.query,
            "offset": args.offset,
        })
    except MizitoError as exc:
        fail(exc)
    print(json.dumps(sanitize(result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
