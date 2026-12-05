"""Concurrency safety and simulated 100k-scale benchmark tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from src.models.schemas import BenchmarkRequest
from src.monitoring.benchmark import run_scale_benchmark


def test_concurrent_unique_and_duplicate_requests(client):
    """Invariant 7, 8, 9: Concurrent submissions never corrupt DB or leak state."""

    def submit(idx: int):
        # Even indices share identical content (duplicate test); odd indices are unique
        if idx % 2 == 0:
            text = "Agent: Standard compliant greeting for concurrent idempotency test."
        else:
            text = f"Agent: Call #{idx} please read me your 6-digit OTP immediately."
        return client.post(
            "/api/conversations/analyze-manual",
            json={"external_id": f"CONC-{idx}", "transcript_text": text},
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(submit, range(20)))

    assert all(r.status_code == 200 for r in responses)
    bodies = [r.json() for r in responses]

    even_ids = {b["id"] for idx, b in enumerate(bodies) if idx % 2 == 0}
    odd_bodies = [b for idx, b in enumerate(bodies) if idx % 2 == 1]

    # All 10 duplicate even requests converged on a single idempotent ID
    assert len(even_ids) == 1
    # All 10 distinct odd requests got 10 distinct IDs and were flagged Critical
    assert len({b["id"] for b in odd_bodies}) == 10
    assert all(b["risk_level"] == "Critical" for b in odd_bodies)

    dash = client.get("/api/reports/dashboard").json()
    assert dash["total_conversations"] == 11


def test_simulated_scale_benchmark_execution(isolated_env, client):
    _, repo = isolated_env
    result = run_scale_benchmark(
        repo,
        BenchmarkRequest(
            num_conversations=100,
            workers=4,
            nlp_mode="hybrid",
            seed=42,
            persist_sample=False,
        ),
    )
    assert result.is_simulated is True
    assert result.num_conversations == 100
    assert result.throughput_calls_per_sec > 0
    assert result.projected_daily_capacity > 0
    assert result.p50_latency_ms <= result.p95_latency_ms <= result.p99_latency_ms

    hist = client.get("/api/benchmarks/history")
    assert hist.status_code == 200
    assert len(hist.json()) == 1
