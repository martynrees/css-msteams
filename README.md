# Catalyst Center to Teams Webhook Forwarder

A minimal Flask application that receives Cisco Catalyst Center (DNA Center) webhooks and forwards them to Microsoft Teams.

## What it does

Catalyst Center → Flask → Teams: Receives network events from Catalyst Center and posts formatted alerts to a Microsoft Teams channel.

## Prerequisites

- Python 3.10+
- A Microsoft Teams Incoming Webhook URL
- Optional: Docker for containerized deployment

## Setup and Run (Python)

1. Create and activate virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate on Windows
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment:
   ```bash
   cp .env.example .env
   # Edit .env and set your TEAMS_WEBHOOK_URL
   ```

4. Run the application:
   ```bash
   python app.py
   ```

## Setup and Run (Docker)

1. Ensure Docker is installed

2. Build the Docker image:
   ```bash
   docker build -t catalyst-teams-webhook .
   ```

3. Configure environment variables:
   Create a `.env` file (if not already present) with your `TEAMS_WEBHOOK_URL`, `WEBHOOK_SECRET`, and `PORT`. Docker Compose will automatically pick this up.

4. Run with Docker Compose:
   ```bash
   docker-compose up -d
   ```

5. To stop:
   ```bash
   docker-compose down
   ```

## Local Testing

1. Health check:
   ```bash
   curl http://127.0.0.1:5000/health
   ```

2. Test webhook endpoint:
   ```bash
   curl -H "Content-Type: application/json" -d @sample_payload.json http://127.0.0.1:5000/webhook
   ```

## Teams End-to-End Testing

1. Set `TEAMS_WEBHOOK_URL` in your `.env` file
2. Repeat the POST command above
3. Confirm the message appears in your Teams channel

## Optional: HMAC Signature Verification

To compute the X-Signature-SHA256 header for testing with WEBHOOK_SECRET:

```bash
# Replace 'your-secret' with your actual WEBHOOK_SECRET
echo -n "$(cat sample_payload.json)" | openssl dgst -sha256 -hmac 'your-secret' -binary | xxd -p | sed 's/^/sha256=/'

# Then use in curl:
curl -H "Content-Type: application/json" \
     -H "X-Signature-SHA256: sha256=<computed-hash>" \
     -d @sample_payload.json \
     http://127.0.0.1:5000/webhook
```

## Optional: Expose to Catalyst Center

Use ngrok to expose your local webhook to Catalyst Center:

```bash
ngrok http 5000
# Use the HTTPS URL provided by ngrok as your webhook endpoint in Catalyst Center
```

## Environment Variables

- `TEAMS_WEBHOOK_URL` (required): Microsoft Teams Incoming Webhook URL
- `WEBHOOK_SECRET` (optional): Secret for HMAC-SHA256 signature verification
- `PORT` (optional): Port to run the Flask app on (default: 5000)
