#!/usr/bin/env python3
"""
Integration tests for the gmail-proxy Lambda.
Tests all actions and error cases against the deployed endpoint.

Usage:
    python test_lambda.py <endpoint_url>

Example:
    python test_lambda.py https://abc123.execute-api.us-east-1.amazonaws.com/dev

Requires: API_SECRET set in .env or environment.
"""

import json
import os
import sys

import requests

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FAKE_THREAD_ID = "test_fake_thread_000"


def load_env():
    """Load .env file from the project directory."""
    env_path = os.path.join(SCRIPT_DIR, ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                # Strip leading 'export ' if present
                if line.startswith("export "):
                    line = line[7:]
                key, _, value = line.partition("=")
                # Remove surrounding quotes
                value = value.strip().strip("'\"")
                os.environ.setdefault(key.strip(), value)


def run_test(name, endpoint, expected_status, payload, check_body=None):
    """Run a single test case. Returns True on pass, False on fail."""
    try:
        resp = requests.post(
            endpoint,
            headers={"Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
    except requests.RequestException as e:
        print(f"  {'FAIL':<6} {name}")
        print(f"         Connection error: {e}")
        return False

    body = resp.text
    status = resp.status_code

    if status != expected_status:
        print(f"  {'FAIL':<6} {name}")
        print(f"         Expected {expected_status}, got {status}: {body}")
        return False

    if check_body and check_body not in body:
        print(f"  {'FAIL':<6} {name}")
        print(f"         Body missing '{check_body}': {body}")
        return False

    print(f"  {'PASS':<6} {name}")
    return True


def main():
    if len(sys.argv) < 2:
        print("Usage: python test_lambda.py <endpoint_url>")
        print("Example: python test_lambda.py https://abc123.execute-api.us-east-1.amazonaws.com/dev")
        sys.exit(1)

    load_env()

    base_url = sys.argv[1].rstrip("/")
    endpoint = f"{base_url}/email"
    api_secret = os.environ.get("API_SECRET")

    if not api_secret:
        print("ERROR: API_SECRET not set. Set it in .env or export it.")
        sys.exit(1)

    passed = 0
    failed = 0

    print("=" * 50)
    print(" gmail-proxy Lambda Integration Tests")
    print(f" Endpoint: {endpoint}")
    print("=" * 50)

    # --- Auth Tests ---
    print("\n--- Auth Tests ---")
    tests = [
        ("Missing secret → 401", 401,
         {"id": "abc", "action": "archive"},
         "Unauthorized"),
        ("Wrong secret → 401", 401,
         {"secret": "wrong-secret-value", "id": "abc", "action": "archive"},
         "Unauthorized"),
        ("Empty body → 401", 401,
         {},
         "Unauthorized"),
    ]
    for name, status, payload, check in tests:
        if run_test(name, endpoint, status, payload, check):
            passed += 1
        else:
            failed += 1

    # --- Validation Tests ---
    print("\n--- Validation Tests ---")
    tests = [
        ("Missing id → 400", 400,
         {"secret": api_secret, "action": "archive"},
         "Missing id or action"),
        ("Missing action → 400", 400,
         {"secret": api_secret, "id": FAKE_THREAD_ID},
         "Missing id or action"),
        ("Invalid action → 400", 400,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "delete"},
         "Invalid action"),
        ("apply_label missing label → 400", 400,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "apply_label"},
         "Missing label"),
        ("remove_label missing label → 400", 400,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "remove_label"},
         "Missing label"),
    ]
    for name, status, payload, check in tests:
        if run_test(name, endpoint, status, payload, check):
            passed += 1
        else:
            failed += 1

    # --- Live Gmail Tests ---
    print("\n--- Live Action Tests ---")
    print("(Fake thread ID → expects 502 from Gmail API, confirming credentials work)")
    tests = [
        ("archive with bad thread → 502", 502,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "archive"},
         "Gmail API error"),
        ("unarchive with bad thread → 502", 502,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "unarchive"},
         "Gmail API error"),
        ("apply_label with bad thread → 502", 502,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "apply_label", "label": "STARRED"},
         "Gmail API error"),
        ("remove_label with bad thread → 502", 502,
         {"secret": api_secret, "id": FAKE_THREAD_ID, "action": "remove_label", "label": "STARRED"},
         "Gmail API error"),
    ]
    for name, status, payload, check in tests:
        if run_test(name, endpoint, status, payload, check):
            passed += 1
        else:
            failed += 1

    # --- Summary ---
    total = passed + failed
    print("\n" + "=" * 50)
    print(f" Results: {passed} passed, {failed} failed, {total} total")
    print("=" * 50)

    sys.exit(1 if failed > 0 else 0)


if __name__ == "__main__":
    main()
