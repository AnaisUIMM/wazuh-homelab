#!/usr/bin/env python3
"""
Monitor Wazuh alerts and send to Discord
Lit les alertes en temps réel depuis alerts.json
"""

import json
import os
import time
import urllib.request

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK", "")
ALERTS_FILE = "/var/ossec/logs/alerts/alerts.json"
MIN_LEVEL = 5

LEVEL_COLORS = {
    "low": 3066993,
    "medium": 16776960,
    "high": 15105570,
    "critical": 15158332,
}

LEVEL_EMOJI = {
    "low": "🟢",
    "medium": "🟡",
    "high": "🟠",
    "critical": "🔴",
}

def get_severity(level):
    level = int(level)
    if level <= 6:
        return "low"
    elif level <= 11:
        return "medium"
    elif level <= 14:
        return "high"
    else:
        return "critical"

def send_discord(alert):
    try:
        rule = alert.get("rule", {})
        agent = alert.get("agent", {})
        level = rule.get("level", 0)
        severity = get_severity(level)

        payload = {
            "embeds": [{
                "title": f"{LEVEL_EMOJI[severity]} Alerte Wazuh — Level {level}",
                "description": rule.get("description", "N/A"),
                "color": LEVEL_COLORS[severity],
                "fields": [
                    {"name": "🖥️ Agent", "value": agent.get("name", "N/A"), "inline": True},
                    {"name": "📋 Rule ID", "value": str(rule.get("id", "N/A")), "inline": True},
                    {"name": "⚠️ Sévérité", "value": severity.upper(), "inline": True},
                    {"name": "🕐 Timestamp", "value": alert.get("timestamp", "N/A"), "inline": False},
                ],
                "footer": {"text": "Wazuh Homelab — Anaxis Group"}
            }]
        }

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            WEBHOOK_URL,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        )
        urllib.request.urlopen(req)
        print(f"✅ Alerte envoyée : {rule.get('description', 'N/A')}")
    except Exception as e:
        print(f"❌ Erreur : {e}")

def monitor():
    print(f"🔍 Surveillance de {ALERTS_FILE}...")
    with open(ALERTS_FILE, "r") as f:
        f.seek(0, 2)  # Aller à la fin du fichier
        while True:
            line = f.readline()
            if not line:
                time.sleep(1)
                continue
            try:
                alert = json.loads(line.strip())
                level = int(alert.get("rule", {}).get("level", 0))
                if level >= MIN_LEVEL:
                    send_discord(alert)
            except json.JSONDecodeError:
                continue

if __name__ == "__main__":
    if not WEBHOOK_URL:
        print("❌ Variable DISCORD_WEBHOOK non définie")
        exit(1)
    monitor()