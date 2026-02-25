# Gmail Proxy Lambda

A minimal AWS Lambda that provides controlled Gmail actions (archive, unarchive, label management) via HTTP API.

## Why?

Google's Gmail API bundles `modify` and `send` permissions together. This proxy:
- Holds credentials with full Gmail access
- Exposes ONLY specific actions (no send capability)
- Provides a permission boundary between the AI assistant and Gmail

## Actions Supported

| Action | Description |
|--------|-------------|
| `archive` | Remove INBOX label (email disappears from inbox) |
| `unarchive` | Add INBOX label (email reappears in inbox) |
| `apply_label` | Add a label to a thread |
| `remove_label` | Remove a label from a thread |

## Setup

### 1. Prerequisites

- Node.js 18+ (for Serverless Framework)
- Python 3.11+
- AWS CLI configured with credentials
- Google OAuth credentials (client_id, client_secret, refresh_token)

### 2. Install Serverless Framework

```bash
npm install -g serverless
```

### 3. Install plugin

```bash
cd gmail-proxy
npm init -y
npm install --save-dev serverless-python-requirements
```

### 4. Get your Gmail refresh token

You should already have this from `gog auth add`. To extract it:

```bash
cat ~/Library/Application\ Support/gogcli/tokens.json | jq '.["ryan@redwoodcapitalgroup.com"]'
```

Or use `gog auth show` if available.

### 5. Configure environment variables

```bash
cp .env.example .env
# Edit .env with your values
```

For deployment, set these in AWS SSM Parameter Store or use Serverless Dashboard.

### 6. Deploy

```bash
# Load env vars
export $(cat .env | xargs)

# Deploy
serverless deploy
```

### 7. Note the endpoint URL

After deploy, you'll see something like:
```
endpoints:
  POST - https://xxxxxxx.execute-api.us-west-2.amazonaws.com/dev/email
```

## Usage

### Archive an email

```bash
curl -X POST https://YOUR_ENDPOINT/email \
  -H "Content-Type: application/json" \
  -d '{
    "secret": "your-api-secret",
    "id": "19c202a2c1d4994a",
    "action": "archive"
  }'
```

### Unarchive an email

```bash
curl -X POST https://YOUR_ENDPOINT/email \
  -H "Content-Type: application/json" \
  -d '{
    "secret": "your-api-secret",
    "id": "19c202a2c1d4994a",
    "action": "unarchive"
  }'
```

### Apply a label

```bash
curl -X POST https://YOUR_ENDPOINT/email \
  -H "Content-Type: application/json" \
  -d '{
    "secret": "your-api-secret",
    "id": "19c202a2c1d4994a",
    "action": "apply_label",
    "label": "STARRED"
  }'
```

## Security

- `API_SECRET` provides basic auth — anyone with the secret can call the API
- For production, consider:
  - AWS API Gateway API keys
  - AWS IAM authentication
  - Rate limiting
  - IP allowlisting

## Cost

At typical usage (few thousand requests/month):
- Lambda: Free tier (1M requests/month)
- API Gateway: ~$0.01/month
- Total: Essentially $0
