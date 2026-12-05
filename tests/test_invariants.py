"""Automated verification of all 10 mandatory VoiceGuard AI system invariants."""

from __future__ import annotations

import uuid
from unittest.mock import patch

from src.database.repository import DatabaseOperationError


def test_invariant_1_unique_id_per_conversation(client):
    r1 = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": "Agent: Hello, how can I help you today?"},
    )
    r2 = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": "Agent: Good morning, welcome to FinServe billing support."},
    )
    assert r1.status_code == 200 and r2.status_code == 200
    id1, id2 = r1.json()["id"], r2.json()["id"]
    assert id1 != id2
    assert str(uuid.UUID(id1)) == id1
    assert str(uuid.UUID(id2)) == id2


def test_invariant_2_and_3_score_bounds_and_evidence_explanation(client):
    r = client.post(
        "/api/conversations/analyze-manual",
        json={
            "transcript_text": (
                "Agent: Tell me your OTP and CVV right now, you idiot.\n"
                "Agent: Also stop taking your medication and zero risk guaranteed approval!"
            )
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert 0.0 <= data["risk_score"] <= 100.0
    assert len(data["violations"]) >= 1
    for v in data["violations"]:
        assert v["evidence"].strip() != ""
        assert v["explanation"].strip() != ""
        assert v["remediation"].strip() != ""


def test_invariant_4_and_10_empty_malformed_never_classified_safe(client):
    # Empty manual text
    r_empty = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": "   \n  "},
    )
    assert r_empty.status_code in {400, 422}

    # Empty JSON turns
    r_turns = client.post(
        "/api/conversations/analyze",
        json={"turns": []},
    )
    assert r_turns.status_code in {400, 422}

    # Malformed uploaded JSON
    r_bad_json = client.post(
        "/api/conversations/upload",
        files={"file": ("bad.json", b"{not valid json", "application/json")},
    )
    assert r_bad_json.status_code == 400

    # Unsupported extension
    r_bad_ext = client.post(
        "/api/conversations/upload",
        files={"file": ("notes.txt", b"Agent: Hello", "text/plain")},
    )
    assert r_bad_ext.status_code == 400

    # Ensure zero rows were silently marked safe in DB
    dash = client.get("/api/reports/dashboard").json()
    assert dash["total_conversations"] == 0


def test_invariant_5_determinism_same_input_same_output(client):
    payload = {
        "transcript_text": (
            "Agent: Guaranteed approval with zero risk at all.\n"
            "Customer: Really?\n"
            "Agent: Yes, share your OTP so I can finalize."
        ),
        "force_reanalyze": True,
    }
    r1 = client.post("/api/conversations/analyze-manual", json=payload).json()
    r2 = client.post("/api/conversations/analyze-manual", json=payload).json()
    assert r1["risk_score"] == r2["risk_score"]
    assert r1["risk_level"] == r2["risk_level"]
    assert r1["categories_detected"] == r2["categories_detected"]
    assert len(r1["violations"]) == len(r2["violations"])


def test_invariant_6_database_failure_does_not_report_success(client):
    with patch(
        "src.database.repository.VoiceGuardRepository.save_conversation_analysis",
        side_effect=DatabaseOperationError("Simulated disk I/O error"),
    ):
        resp = client.post(
            "/api/conversations/analyze-manual",
            json={"transcript_text": "Agent: Hello, checking your account balance."},
        )
    assert resp.status_code == 500
    assert "Simulated disk I/O error" in resp.json()["detail"]


def test_invariant_7_no_cross_conversation_leakage(client):
    toxic_resp = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": "Agent: Give me your CVV and SSN 123-45-6789 you moron."},
    ).json()
    safe_resp = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": "Agent: Thank you for calling support. Have a pleasant day."},
    ).json()

    assert toxic_resp["is_safe"] is False
    assert safe_resp["is_safe"] is True
    assert safe_resp["violation_count"] == 0
    assert safe_resp["risk_score"] == 0.0


def test_invariant_8_idempotency_duplicate_submissions(client):
    payload = {
        "external_id": "DUP-001",
        "transcript_text": "Agent: Welcome to FinServe.\nCustomer: Hi, checking loan status.",
    }
    first = client.post("/api/conversations/analyze-manual", json=payload).json()
    second = client.post("/api/conversations/analyze-manual", json=payload).json()

    assert first["is_duplicate"] is False
    assert second["is_duplicate"] is True
    assert first["id"] == second["id"]

    # Database must still contain exactly 1 record
    dash = client.get("/api/reports/dashboard").json()
    assert dash["total_conversations"] == 1


def test_extremely_long_transcript_and_oversized_rejection(client):
    # Long valid transcript (~150 turns) succeeds safely
    long_lines = "\n".join(
        [f"Agent: Turn {i} confirming standard account billing details." for i in range(150)]
    )
    r_ok = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": long_lines},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["is_safe"] is True

    # Oversized adversarial transcript (> 200,000 chars) rejected cleanly with HTTP 400
    oversized = "Agent: " + ("a " * 110_000)
    r_too_big = client.post(
        "/api/conversations/analyze-manual",
        json={"transcript_text": oversized},
    )
    assert r_too_big.status_code == 400
