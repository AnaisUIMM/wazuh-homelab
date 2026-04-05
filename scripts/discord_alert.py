#!/usr/bin/env python3
"""
Intégration Wazuh -> Discord
Envoie les alertes Wazuh en temps réel sur un canal Discord
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK", "")

if not WEBHOOK_URL:
    print("❌ Variable DISCORD_WEBHOOK non définie")
    sys.exit(1)

LEVEL_COLORS = {
    "low":      3066993,
    "medium":   16776960,
    "high":     15105570,
    "critical": 15158332,
}

LEVEL_EMOJI = {
    "low":      "🟢",
    "medium":   "🟡",
    "high":     "🟠",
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

def send_discord_alert(alert):
    try:
        rule = alert.get("rule", {})
        agent = alert.get("agent", {})
        data = alert.get("data", {})

        level = rule.get("level", 0)
        severity = get_severity(level)
        emoji = LEVEL_EMOJI[severity]
        color = LEVEL_COLORS[severity]

        description = rule.get("description", "N/A")
        rule_id = rule.get("id", "N/A")
        agent_name = agent.get("name", "N/A")
        timestamp = alert.get("timestamp", datetime.now().isoformat())
        src_ip = data.get("srcip", alert.get("srcip", "N/A"))

        payload = {
            "embeds": [{
                "title": f"{emoji} Alerte Wazuh — Level {level}",
                "description": description,
                "color": color,
                "fields": [
                    {"name": "🖥️ Agent", "value": agent_name, "inline": True},
                    {"name": "📋 Rule ID", "value": str(rule_id), "inline": True},
                    {"name": "⚠️ Sévérité", "value": severity.upper(), "inline": True},
                    {"name": "🌐 IP Source", "value": src_ip, "inline": True},
                    {"name": "🕐 Timestamp", "value": timestamp, "inline": False},
                ],
                "footer": {"text": "Wazuh Homelab — Anaxis Group"}
            }]
        }

        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            WEBHOOK_URL,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0"
            }
        )
        urllib.request.urlopen(req)
        print(f"✅ Alerte envoyée sur Discord : {description}")

    except urllib.error.URLError as e:
        print(f"❌ Erreur envoi Discord : {e}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_alert = {
            "rule": {"id": "100103", "level": "12", "description": "Tentative de bruteforce SSH sur le compte root"},
            "agent": {"name": "Agent-Wazuh"},
            "data": {"srcip": "127.0.0.1"},
            "timestamp": datetime.now().isoformat()
        }
        send_discord_alert(test_alert)
    else:
        try:
            alert_str = sys.stdin.read()
            alert = json.loads(alert_str)
            send_discord_alert(alert)
        except json.JSONDecodeError as e:
            print(f"❌ Erreur JSON : {e}")
            sys.exit(1)