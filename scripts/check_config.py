#!/usr/bin/env python3
"""
check_config.py - rejects malformed JSON and known private RPC provider URLs.

Usage: git show ":file.json" | python3 check_config.py
"""

import json
import sys

# Known RPC providers whose URLs must never be committed.
FORBIDDEN_PROVIDERS = ["alchemy", "infura"]


def find_provider_urls(data):
    """Recursively scan all string values for known provider URLs."""
    found = []
    if isinstance(data, str):
        for provider in FORBIDDEN_PROVIDERS:
            if provider in data.lower():
                found.append(data)
    elif isinstance(data, list):
        for item in data:
            found.extend(find_provider_urls(item))
    elif isinstance(data, dict):
        for value in data.values():
            found.extend(find_provider_urls(value))
    return found


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError as error:
        print(f"ERROR: Invalid JSON ({error})", file=sys.stderr)
        sys.exit(1)

    errors = []

    for url in find_provider_urls(data):
        errors.append(f"provider URL must not be committed: {url}")

    if errors:
        print()
        print("❌ ERROR: Committed config contains sensitive values:")
        for error in errors:
            print(f"   - {error}")
        print()
        sys.exit(1)


if __name__ == "__main__":
    main()
