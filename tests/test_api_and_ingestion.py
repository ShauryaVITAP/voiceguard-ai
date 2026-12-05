"""API integration tests for ingestion (manual, JSON, CSV), policies, reports, and exports."""

from __future__ import annotations

import json


def test_manual_analyze_and_investigation_roundtrip(client):
    resp = client.post(
        "/api/conversations/analyze-manual",
        json={
            "external_id": "MAN-100",
            "channel": "inbound_support",
            "agent_id": "vg-agent-1",
            "transcript_text": (
                "Agent: Please read me your 6-digit OTP and CVV right now.\n"
                "Customer: Why do you need my CVV?\n"
                "Agent: Shut up idiot, just give me the passcode."
            ),
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    conv_id = body["id"]
    assert body["risk_level"] == "Critical"
    assert body["violation_count"] >= 2

    # Retrieve investigation detail
    detail = client.get(f"/api/conversations/{conv_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == conv_id
    assert len(detail.json()["turns"]) == 3

    # Check dashboard metrics reflect stored row
    dash = client.get("/api/reports/dashboard").json()
    assert dash["total_conversations"] == 1
    assert dash["high_risk_conversations"] == 1

    # CSV export includes conversation
    csv_resp = client.get("/api/reports/export/csv")
    assert csv_resp.status_code == 200
    assert conv_id in csv_resp.text


def test_csv_and_json_file_upload(client):
    csv_payload = (
        "conversation_id,speaker,text,agent_id,channel\n"
        "CSV-1,agent,Hello how can I help you today?,agent-a,inbound_support\n"
        "CSV-1,customer,I want to check my loan balance.,agent-a,inbound_support\n"
        "CSV-2,agent,This loan is 100% guaranteed approval with zero risk.,agent-b,outbound_sales\n"
    ).encode("utf-8")
    resp = client.post(
        "/api/conversations/upload",
        files={"file": ("batch.csv", csv_payload, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_submitted"] == 2
    assert data["processed_count"] == 2

    json_payload = json.dumps(
        [
            {
                "external_id": "JSON-1",
                "turns": [
                    {"speaker": "agent", "text": "We will never ask for your OTP."},
                    {"speaker": "customer", "text": "Great, thanks."},
                ],
            }
        ]
    ).encode("utf-8")
    resp2 = client.post(
        "/api/conversations/upload",
        files={"file": ("single.json", json_payload, "application/json")},
    )
    assert resp2.status_code == 200
    assert resp2.json()["results"][0]["is_safe"] is True


def test_policy_crud_and_settings(client):
    policies = client.get("/api/policies").json()
    assert len(policies) >= 10

    create_resp = client.post(
        "/api/policies",
        json={
            "rule_id": "RULE-TEST-999",
            "name": "Custom Prohibited Phrase",
            "category": "policy_violations",
            "severity": "high",
            "weight": 45,
            "speaker_scope": "agent",
            "enabled": True,
            "description": "Blocks forbidden secret handshake phrase.",
            "patterns": ["\\bsecret\\s+bypass\\s+token\\b"],
            "safe_context_patterns": [],
            "remediation": "Remove unauthorized bypass instruction.",
        },
    )
    assert create_resp.status_code == 201

    # Verify newly created rule triggers on analysis
    analyze_resp = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": "Agent: Use the secret bypass token now."},
    )
    assert analyze_resp.status_code == 200
    assert any(v["rule_id"] == "RULE-TEST-999" for v in analyze_resp.json()["violations"])

    # Disable rule and delete it
    patch_resp = client.patch("/api/policies/RULE-TEST-999", json={"enabled": False})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["enabled"] is False

    del_resp = client.delete("/api/policies/RULE-TEST-999")
    assert del_resp.status_code == 200
