import json
import os
import requests

# Environment variables
CLIENT_ID = os.environ.get('GMAIL_CLIENT_ID')
CLIENT_SECRET = os.environ.get('GMAIL_CLIENT_SECRET')
REFRESH_TOKEN = os.environ.get('GMAIL_REFRESH_TOKEN')
API_SECRET = os.environ.get('API_SECRET')

GMAIL_API_BASE = 'https://gmail.googleapis.com/gmail/v1/users/me'
TOKEN_URL = 'https://oauth2.googleapis.com/token'


def get_access_token():
    """Exchange refresh token for access token."""
    response = requests.post(TOKEN_URL, data={
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'refresh_token': REFRESH_TOKEN,
        'grant_type': 'refresh_token'
    })
    response.raise_for_status()
    return response.json()['access_token']


def modify_thread(thread_id, add_labels=None, remove_labels=None):
    """Modify labels on a Gmail thread."""
    access_token = get_access_token()
    headers = {'Authorization': f'Bearer {access_token}'}
    
    body = {}
    if add_labels:
        body['addLabelIds'] = add_labels
    if remove_labels:
        body['removeLabelIds'] = remove_labels
    
    response = requests.post(
        f'{GMAIL_API_BASE}/threads/{thread_id}/modify',
        headers=headers,
        json=body
    )
    response.raise_for_status()
    return response.json()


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
        return {
            'statusCode': 502,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': f'Gmail API error: {str(e)}'})
        }
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': str(e)})
        }
