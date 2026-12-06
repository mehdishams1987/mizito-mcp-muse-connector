#!/usr/bin/env python3
"""List Mizito projects of the active workspace.

Usage:
    python3 list_projects.py
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mizito_api import MizitoError, api_call, fail, sanitize


def main():
    argparse.ArgumentParser(
        description="List Mizito projects of the active workspace."
    ).parse_args()
    try:
        result = api_call("projects", "getList", {})
    except MizitoError as exc:
        fail(exc)
    print(json.dumps(sanitize(result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
