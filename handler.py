import json
import logging
import os
import requests

# Logging
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
logger = logging.getLogger(__name__)
logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('[%(levelname)s] %(message)s'))
    logger.addHandler(handler)

# Environment variables
CLIENT_ID = os.environ.get('GMAIL_CLIENT_ID')
CLIENT_SECRET = os.environ.get('GMAIL_CLIENT_SECRET')
REFRESH_TOKEN = os.environ.get('GMAIL_REFRESH_TOKEN')
API_SECRET = os.environ.get('API_SECRET')

GMAIL_API_BASE = 'https://gmail.googleapis.com/gmail/v1/users/me'
TOKEN_URL = 'https://oauth2.googleapis.com/token'


def get_access_token():
    """Exchange refresh token for access token."""
    logger.debug(f"Token exchange: client_id={CLIENT_ID[:8]}..., refresh_token={'set' if REFRESH_TOKEN else 'MISSING'}")
    response = requests.post(TOKEN_URL, data={
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'refresh_token': REFRESH_TOKEN,
        'grant_type': 'refresh_token'
    })
    if not response.ok:
        logger.error(f"Token exchange failed: {response.status_code} {response.text}")
    response.raise_for_status()
    logger.info("Access token obtained successfully")
    return response.json()['access_token']


def resolve_label(label, access_token):
    """Resolve a human-readable label name to a Gmail label ID.

    Built-in labels (INBOX, STARRED, UNREAD, etc.) pass through as-is.
    Custom labels are looked up by name via the Gmail API.
    Supports nested labels like 'Email Manager/Summary Only'.
    """
    # Gmail built-in label IDs are uppercase and match their names
    builtin = {
        'INBOX', 'STARRED', 'UNREAD', 'SENT', 'DRAFT', 'SPAM', 'TRASH',
        'IMPORTANT', 'CHAT', 'CATEGORY_PERSONAL', 'CATEGORY_SOCIAL',
        'CATEGORY_PROMOTIONS', 'CATEGORY_UPDATES', 'CATEGORY_FORUMS',
    }
    if label.upper() in builtin:
        return label.upper()

    headers = {'Authorization': f'Bearer {access_token}'}
    response = requests.get(f'{GMAIL_API_BASE}/labels', headers=headers)
    response.raise_for_status()
    labels = response.json().get('labels', [])

    # Try exact match on name first
    for l in labels:
        if l['name'] == label:
            logger.debug(f"Label '{label}' resolved to ID '{l['id']}'")
            return l['id']

    # Try case-insensitive match
    for l in labels:
        if l['name'].lower() == label.lower():
            logger.debug(f"Label '{label}' resolved (case-insensitive) to ID '{l['id']}'")
            return l['id']

    logger.error(f"Label '{label}' not found. Available: {[l['name'] for l in labels]}")
    return None


def modify_thread(thread_id, add_labels=None, remove_labels=None):
    """Modify labels on a Gmail thread. Label names are auto-resolved to IDs."""
    logger.debug(f"modify_thread: thread_id={thread_id}, add={add_labels}, remove={remove_labels}")
    access_token = get_access_token()

    # Resolve label names to IDs
    resolved_add = []
    if add_labels:
        for label in add_labels:
            label_id = resolve_label(label, access_token)
            if label_id is None:
                raise ValueError(f"Label not found: '{label}'")
            resolved_add.append(label_id)

    resolved_remove = []
    if remove_labels:
        for label in remove_labels:
            label_id = resolve_label(label, access_token)
            if label_id is None:
                raise ValueError(f"Label not found: '{label}'")
            resolved_remove.append(label_id)

    headers = {'Authorization': f'Bearer {access_token}'}
    body = {}
    if resolved_add:
        body['addLabelIds'] = resolved_add
    if resolved_remove:
        body['removeLabelIds'] = resolved_remove

    url = f'{GMAIL_API_BASE}/threads/{thread_id}/modify'
    logger.debug(f"POST {url} body={body}")
    response = requests.post(url, headers=headers, json=body)
    if not response.ok:
        logger.error(f"Gmail API error: {response.status_code} {response.text}")
    response.raise_for_status()
    logger.info(f"Thread {thread_id} modified successfully")
    return response.json()


def api_docs(event, context):
    """Return HTML API documentation for the gmail-proxy endpoint."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Gmail Proxy API</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 800px; margin: 0 auto; padding: 2rem; color: #333; line-height: 1.6; }
  h1 { border-bottom: 2px solid #2563eb; padding-bottom: 0.5rem; }
  h2 { color: #2563eb; margin-top: 2rem; }
  code { background: #f1f5f9; padding: 0.15rem 0.4rem; border-radius: 4px; font-size: 0.9em; }
  pre { background: #1e293b; color: #e2e8f0; padding: 1rem; border-radius: 8px; overflow-x: auto; font-size: 0.85em; }
  table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
  th, td { border: 1px solid #e2e8f0; padding: 0.6rem 1rem; text-align: left; }
  th { background: #f1f5f9; }
  .method { display: inline-block; background: #2563eb; color: white; padding: 0.2rem 0.6rem; border-radius: 4px; font-weight: bold; font-size: 0.85em; }
  .required { color: #dc2626; font-weight: bold; font-size: 0.8em; }
  .conditional { color: #d97706; font-weight: bold; font-size: 0.8em; }
</style>
</head>
<body>
<h1>Gmail Proxy API</h1>
<p>Controlled Gmail API gateway. Provides archive, unarchive, and label management actions on Gmail threads.</p>

<h2>Endpoint</h2>
<p><span class="method">POST</span> <code>/email</code></p>
<p>Content-Type: <code>application/json</code></p>

<h2>Request Fields</h2>
<table>
  <tr><th>Field</th><th>Type</th><th>Required</th><th>Description</th></tr>
  <tr><td><code>secret</code></td><td>string</td><td><span class="required">Required</span></td><td>API secret for authentication</td></tr>
  <tr><td><code>id</code></td><td>string</td><td><span class="required">Required</span></td><td>Gmail thread ID</td></tr>
  <tr><td><code>action</code></td><td>string</td><td><span class="required">Required</span></td><td>One of: <code>archive</code>, <code>unarchive</code>, <code>apply_label</code>, <code>remove_label</code></td></tr>
  <tr><td><code>label</code></td><td>string</td><td><span class="conditional">Conditional</span></td><td>Required for <code>apply_label</code> and <code>remove_label</code>. Accepts label names (e.g. <code>Email Manager/Summary Only</code>) or built-in IDs (<code>STARRED</code>, <code>INBOX</code>, etc.)</td></tr>
</table>

<h2>Actions</h2>
<table>
  <tr><th>Action</th><th>Description</th></tr>
  <tr><td><code>archive</code></td><td>Remove INBOX label (email leaves inbox)</td></tr>
  <tr><td><code>unarchive</code></td><td>Add INBOX label (email returns to inbox)</td></tr>
  <tr><td><code>apply_label</code></td><td>Add a label to a thread</td></tr>
  <tr><td><code>remove_label</code></td><td>Remove a label from a thread</td></tr>
</table>

<h2>Examples</h2>

<h3>Archive a thread</h3>
<pre>{
  "secret": "your-api-secret",
  "id": "19c202a2c1d4994a",
  "action": "archive"
}</pre>
<p>Response:</p>
<pre>{
  "status": "archived",
  "id": "19c202a2c1d4994a"
}</pre>

<h3>Apply a label</h3>
<pre>{
  "secret": "your-api-secret",
  "id": "19c202a2c1d4994a",
  "action": "apply_label",
  "label": "STARRED"
}</pre>
<p>Response:</p>
<pre>{
  "status": "label_applied",
  "id": "19c202a2c1d4994a",
  "label": "STARRED"
}</pre>

<h2>Error Responses</h2>
<table>
  <tr><th>Status</th><th>Reason</th></tr>
  <tr><td><code>401</code></td><td>Missing or invalid <code>secret</code></td></tr>
  <tr><td><code>400</code></td><td>Missing <code>id</code>, <code>action</code>, or <code>label</code>; invalid action</td></tr>
  <tr><td><code>502</code></td><td>Gmail API error (bad thread ID, permissions, etc.)</td></tr>
  <tr><td><code>500</code></td><td>Unexpected server error</td></tr>
</table>

</body>
</html>"""
    return {
        'statusCode': 200,
        'headers': {'Content-Type': 'text/html'},
        'body': html
    }


def email_action(event, context):
    """
    Handle email actions (archive/unarchive).
    
    Expected JSON body:
    {
        "secret": "your-api-secret",
        "id": "thread_id",
        "action": "archive" | "unarchive" | "apply_label" | "remove_label",
        "label": "LABEL_NAME"  # required for apply_label/remove_label
    }
    """
    try:
        # Parse body
        body = json.loads(event.get('body', '{}'))
        safe_body = {k: v for k, v in body.items() if k != 'secret'}
        logger.info(f"Request: action={body.get('action')}, thread={body.get('id')}")
        logger.debug(f"Full request body (no secret): {safe_body}")

        # Auth check
        if body.get('secret') != API_SECRET:
            return {
                'statusCode': 401,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Unauthorized'})
            }
        
        thread_id = body.get('id')
        action = body.get('action')
        label = body.get('label')
        
        if not thread_id or not action:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Missing id or action'})
            }
        
        # Validate action
        valid_actions = ['archive', 'unarchive', 'apply_label', 'remove_label']
        if action not in valid_actions:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': f'Invalid action. Must be one of: {valid_actions}'})
            }
        
        # Execute action
        if action == 'archive':
            modify_thread(thread_id, remove_labels=['INBOX'])
            result = {'status': 'archived', 'id': thread_id}
            
        elif action == 'unarchive':
            modify_thread(thread_id, add_labels=['INBOX'])
            result = {'status': 'unarchived', 'id': thread_id}
            
        elif action == 'apply_label':
            if not label:
                return {
                    'statusCode': 400,
                    'headers': {'Content-Type': 'application/json'},
                    'body': json.dumps({'error': 'Missing label for apply_label action'})
                }
            modify_thread(thread_id, add_labels=[label])
            result = {'status': 'label_applied', 'id': thread_id, 'label': label}
            
        elif action == 'remove_label':
            if not label:
                return {
                    'statusCode': 400,
                    'headers': {'Content-Type': 'application/json'},
                    'body': json.dumps({'error': 'Missing label for remove_label action'})
                }
            modify_thread(thread_id, remove_labels=[label])
            result = {'status': 'label_removed', 'id': thread_id, 'label': label}
        
        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps(result)
        }
        
    except requests.exceptions.HTTPError as e:
        error_body = e.response.text if e.response is not None else 'no response body'
        status = e.response.status_code if e.response is not None else 'unknown'
        logger.error(f"Gmail API HTTPError: status={status}, body={error_body}")
        return {
            'statusCode': 502,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': f'Gmail API error: {str(e)}', 'detail': error_body})
        }
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': str(e)})
        }
