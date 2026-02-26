#!/usr/bin/env python3
"""
Generate a Gmail OAuth refresh token from a Google OAuth client JSON file.

Usage:
    python generate_token.py <path-to-client-secret.json>

This will:
  1. Read your OAuth client credentials from the JSON file
  2. Open a browser for you to authorize Gmail access
  3. Print the refresh token (and update .env if it exists)

The client JSON file is downloaded from:
  Google Cloud Console → APIs & Services → Credentials → OAuth 2.0 Client IDs → Download JSON
"""

import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlparse, parse_qs
import webbrowser

import requests

SCOPES = "https://mail.google.com/"
REDIRECT_URI = "http://localhost:8089"
TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


class CallbackHandler(BaseHTTPRequestHandler):
    """Handle the OAuth redirect and capture the auth code."""

    auth_code = None

    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        if "code" in query:
            CallbackHandler.auth_code = query["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Authorization successful!</h1><p>You can close this tab.</p>")
        else:
            error = query.get("error", ["unknown"])[0]
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(f"<h1>Authorization failed: {error}</h1>".encode())

    def log_message(self, format, *args):
        pass  # Suppress request logs


def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_token.py <path-to-client-secret.json>")
        sys.exit(1)

    client_file = sys.argv[1]
    if not os.path.exists(client_file):
        print(f"ERROR: File not found: {client_file}")
        sys.exit(1)

    with open(client_file) as f:
        creds = json.load(f)

    # Handle both "installed" and "web" application types
    if "installed" in creds:
        client = creds["installed"]
    elif "web" in creds:
        client = creds["web"]
    else:
        print("ERROR: Unrecognized JSON format. Expected 'installed' or 'web' key.")
        sys.exit(1)

    client_id = client["client_id"]
    client_secret = client["client_secret"]

    print(f"Client ID: {client_id[:20]}...")
    print(f"Scopes: {SCOPES}")
    print(f"Redirect: {REDIRECT_URI}")

    # Build authorization URL
    auth_params = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
    }
    auth_url = f"{AUTH_URL}?{urlencode(auth_params)}"

    print(f"\nOpening browser for authorization...")
    print(f"If it doesn't open, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)

    # Start local server to receive the callback
    server = HTTPServer(("localhost", 8089), CallbackHandler)
    print("Waiting for authorization...")
    while CallbackHandler.auth_code is None:
        server.handle_request()
    server.server_close()

    auth_code = CallbackHandler.auth_code
    print("Got authorization code. Exchanging for tokens...")

    # Exchange auth code for tokens
    resp = requests.post(TOKEN_URL, data={
        "client_id": client_id,
        "client_secret": client_secret,
        "code": auth_code,
        "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI,
    })

    if not resp.ok:
        print(f"ERROR: Token exchange failed: {resp.status_code}")
        print(resp.text)
        sys.exit(1)

    tokens = resp.json()
    refresh_token = tokens.get("refresh_token")

    if not refresh_token:
        print("ERROR: No refresh token in response. Try revoking access and re-running.")
        print(f"Response: {json.dumps(tokens, indent=2)}")
        sys.exit(1)

    print(f"\n{'=' * 50}")
    print(f"  Refresh token: {refresh_token}")
    print(f"  Client ID:     {client_id}")
    print(f"  Client Secret: {client_secret}")
    print(f"{'=' * 50}")

    # Update .env if it exists
    env_path = os.path.join(SCRIPT_DIR, ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            lines = f.readlines()

        updated = {}
        new_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("export "):
                stripped = stripped[7:]
            if stripped.startswith("GMAIL_REFRESH_TOKEN="):
                new_lines.append(f'export GMAIL_REFRESH_TOKEN="{refresh_token}"\n')
                updated["GMAIL_REFRESH_TOKEN"] = True
            elif stripped.startswith("GMAIL_CLIENT_ID="):
                new_lines.append(f'export GMAIL_CLIENT_ID="{client_id}"\n')
                updated["GMAIL_CLIENT_ID"] = True
            elif stripped.startswith("GMAIL_CLIENT_SECRET="):
                new_lines.append(f'export GMAIL_CLIENT_SECRET="{client_secret}"\n')
                updated["GMAIL_CLIENT_SECRET"] = True
            else:
                new_lines.append(line)

        with open(env_path, "w") as f:
            f.writelines(new_lines)

        print(f"\nUpdated .env: {', '.join(updated.keys())}")
    else:
        print("\nNo .env file found. Add these values manually.")


if __name__ == "__main__":
    main()
