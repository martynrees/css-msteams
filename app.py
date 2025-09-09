#!/usr/bin/env python3
"""
Cisco Catalyst Center to Microsoft Teams Webhook Forwarder
A minimal Flask app that receives Catalyst Center webhooks and forwards them to Teams.
"""

import hashlib
import hmac
import json
import logging
import os
import threading
import time
from typing import Dict, Any, Optional

import requests
from flask import Flask, request, jsonify
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configuration
TEAMS_WEBHOOK_URL = os.getenv('TEAMS_WEBHOOK_URL')
WEBHOOK_SECRET = os.getenv('WEBHOOK_SECRET')
PORT = int(os.getenv('PORT', 5000))

if not TEAMS_WEBHOOK_URL:
    logger.warning("TEAMS_WEBHOOK_URL environment variable not set - webhook forwarding will be disabled")


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify HMAC-SHA256 signature if WEBHOOK_SECRET is configured."""
    if not WEBHOOK_SECRET:
        return True

    if not signature or not signature.startswith('sha256='):
        return False

    expected_signature = hmac.new(
        WEBHOOK_SECRET.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()

    provided_signature = signature[7:]  # Remove 'sha256=' prefix
    return hmac.compare_digest(expected_signature, provided_signature)


def extract_catalyst_fields(payload: Dict[str, Any]) -> Dict[str, str]:
    """Extract key fields from Catalyst Center webhook payload with fallbacks."""
    return {
        'eventId': payload.get('eventId', 'unknown'),
        'category': payload.get('category', 'unknown'),
        'severity': payload.get('severity', 'unknown'),
        'description': payload.get('description', 'No description available'),
        'correlationId': payload.get('correlationId', 'unknown'),
        'device_hostname': payload.get('details', {}).get('device', {}).get('hostname',
                          payload.get('networkDeviceName', 'unknown')),
        'device_ip': payload.get('details', {}).get('device', {}).get('managementIpAddress',
                     payload.get('managementIpAddress', 'unknown'))
    }


def format_teams_message(fields: Dict[str, str]) -> str:
    """Format extracted fields into a Teams message."""
    return (
        f"🚨 **Catalyst Center Alert**\n\n"
        f"**Event ID:** {fields['eventId']}\n"
        f"**Category:** {fields['category']}\n"
        f"**Severity:** {fields['severity']}\n"
        f"**Description:** {fields['description']}\n"
        f"**Device:** {fields['device_hostname']} ({fields['device_ip']})\n"
        f"**Correlation ID:** {fields['correlationId']}"
    )


def send_to_teams(message: str) -> None:
    """Send message to Teams webhook with retry logic."""
    if not TEAMS_WEBHOOK_URL:
        logger.warning("TEAMS_WEBHOOK_URL not configured - message not sent")
        return

    payload = {"text": message}

    for attempt in range(2):  # Simple retry
        try:
            response = requests.post(
                TEAMS_WEBHOOK_URL,
                json=payload,
                timeout=5,
                headers={'Content-Type': 'application/json'}
            )
            response.raise_for_status()
            logger.info(f"Message sent to Teams successfully (attempt {attempt + 1})")
            return
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send to Teams (attempt {attempt + 1}): {e}")
            if attempt == 0:
                time.sleep(1)  # Brief delay before retry

    logger.error("Failed to send message to Teams after retries")


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    start_time = time.time()
    logger.info(f"GET /health - 200 - {(time.time() - start_time) * 1000:.2f}ms")
    return jsonify({"status": "healthy", "service": "catalyst-teams-webhook"})


@app.route('/', methods=['GET'])
def landing():
    """Simple landing page."""
    start_time = time.time()
    logger.info(f"GET / - 200 - {(time.time() - start_time) * 1000:.2f}ms")
    return "Cisco Catalyst Center to Microsoft Teams Webhook Forwarder"


@app.route('/webhook', methods=['POST'])
def webhook():
    """Main webhook endpoint for Catalyst Center events."""
    start_time = time.time()

    # Validate Content-Type
    if request.content_type != 'application/json':
        logger.warning(f"POST /webhook - 415 - {(time.time() - start_time) * 1000:.2f}ms - Invalid Content-Type")
        return jsonify({"error": "Content-Type must be application/json"}), 415

    # Get raw body for signature verification
    raw_body = request.get_data()
    signature = request.headers.get('X-Signature-SHA256', '')

    # Verify signature if WEBHOOK_SECRET is configured
    if not verify_signature(raw_body, signature):
        logger.warning(f"POST /webhook - 401 - {(time.time() - start_time) * 1000:.2f}ms - Invalid signature")
        return jsonify({"error": "Invalid signature"}), 401

    # Parse JSON safely
    try:
        payload = request.get_json(force=True)
        if payload is None:
            raise ValueError("No JSON payload")
    except (ValueError, json.JSONDecodeError) as e:
        logger.error(f"POST /webhook - 400 - {(time.time() - start_time) * 1000:.2f}ms - JSON parse error: {e}")
        return jsonify({"error": "Invalid JSON payload"}), 400

    # Extract fields and format message
    try:
        fields = extract_catalyst_fields(payload)
        teams_message = format_teams_message(fields)

        # Send to Teams in background thread (non-blocking)
        thread = threading.Thread(target=send_to_teams, args=(teams_message,))
        thread.daemon = True
        thread.start()

        logger.info(f"POST /webhook - 200 - {(time.time() - start_time) * 1000:.2f}ms - Event forwarded")
        return jsonify({"status": "ok"})

    except Exception as e:
        logger.error(f"POST /webhook - 500 - {(time.time() - start_time) * 1000:.2f}ms - Processing error: {e}")
        return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    logger.info(f"Starting Catalyst Center to Teams webhook forwarder on 0.0.0.0:{PORT}")
    app.run(host='0.0.0.0', port=PORT, debug=False)
