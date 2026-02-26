#!/usr/bin/env python3
"""
Local test script for gmail-proxy Lambda.
Calls handler functions directly — no deploy needed.

Loads credentials from .env, then tests:
  1. Google OAuth token exchange
  2. Gmail API connectivity (thread modify with fake ID)
  3. Full handler flow (simulated Lambda event)

Usage:
    python test_local.py
"""

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def load_env():
    """Load .env file into os.environ."""
    env_path = os.path.join(SCRIPT_DIR, ".env")
    if not os.path.exists(env_path):
        print("ERROR: .env file not found")
        sys.exit(1)
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:]
            key, _, value = line.partition("=")
            value = value.strip().strip("'\"")
            os.environ[key.strip()] = value


def main():
    # Load env BEFORE importing handler (handler reads env at import time)
    load_env()
    os.environ['LOG_LEVEL'] = 'DEBUG'

    # Now import handler so it picks up the env vars
    import handler

    print("=" * 55)
    print(" gmail-proxy Local Test")
    print("=" * 55)

    # --- Step 1: Check env vars ---
    print("\n[1] Checking environment variables...")
    missing = []
    for var in ['GMAIL_CLIENT_ID', 'GMAIL_CLIENT_SECRET', 'GMAIL_REFRESH_TOKEN', 'API_SECRET']:
        val = os.environ.get(var)
        if val:
            print(f"  {var}: {val[:12]}...")
        else:
            print(f"  {var}: MISSING")
            missing.append(var)
    if missing:
        print(f"\nERROR: Missing env vars: {missing}")
        sys.exit(1)
    print("  All env vars present.")

    # --- Step 2: Token exchange ---
    print("\n[2] Testing Google OAuth token exchange...")
    try:
        token = handler.get_access_token()
        print(f"  OK — got access token: {token[:20]}...")
    except Exception as e:
        print(f"  FAILED — {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"  Response status: {e.response.status_code}")
            print(f"  Response body: {e.response.text}")
        print("\nToken exchange failed. Fix credentials before continuing.")
        sys.exit(1)

    # --- Step 3: Gmail API call (fake thread ID, expect 404) ---
    print("\n[3] Testing Gmail API connectivity (fake thread ID)...")
    fake_id = "test_fake_thread_000"
    try:
        handler.modify_thread(fake_id, remove_labels=['INBOX'])
        print(f"  Unexpected success (thread {fake_id} shouldn't exist)")
    except Exception as e:
        if hasattr(e, 'response') and e.response is not None:
            status = e.response.status_code
            print(f"  Got {status} from Gmail API (expected — fake thread ID)")
            if status == 404:
                print("  OK — Gmail API is reachable, credentials work.")
            elif status == 400:
                print("  OK — Gmail API rejected the request (API is reachable).")
            else:
                print(f"  Response body: {e.response.text}")
        else:
            print(f"  FAILED — {e}")
            sys.exit(1)

    # --- Step 4: Full handler flow ---
    print("\n[4] Testing full handler flow (simulated Lambda event)...")

    tests = [
        ("Auth rejection (bad secret)", {
            "body": json.dumps({"secret": "wrong", "id": fake_id, "action": "archive"})
        }, 401),
        ("Validation (missing action)", {
            "body": json.dumps({"secret": os.environ['API_SECRET'], "id": fake_id})
        }, 400),
        ("Archive (fake thread → 502)", {
            "body": json.dumps({"secret": os.environ['API_SECRET'], "id": fake_id, "action": "archive"})
        }, 502),
    ]

    for name, event, expected_status in tests:
        result = handler.email_action(event, None)
        status = result['statusCode']
        body = result['body']
        if status == expected_status:
            print(f"  PASS  {name} → {status}")
        else:
            print(f"  FAIL  {name} → expected {expected_status}, got {status}")
            print(f"        Body: {body}")

    print("\n" + "=" * 55)
    print(" Done. If steps 2-3 passed, Google connection is working.")
    print("=" * 55)


if __name__ == "__main__":
    main()
