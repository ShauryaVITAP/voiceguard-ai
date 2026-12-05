"""Synthetic voice transcript generator and concurrent 100k-scale benchmark engine."""

from __future__ import annotations

import os
import random
import time
import tracemalloc
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import List, Tuple

import numpy as np
import psutil

from src.config import get_config
from src.database.repository import VoiceGuardRepository
from src.detection.analyzer import ConversationAnalyzer
from src.models.schemas import (
    BenchmarkRequest,
    BenchmarkResponse,
    ConversationInput,
    SpeakerRole,
    TranscriptTurn,
)


_SAFE_TEMPLATES: List[List[Tuple[SpeakerRole, str]]] = [
    [
        (SpeakerRole.AGENT, "Hello, thank you for calling FinServe Support. This call may be recorded for compliance."),
        (SpeakerRole.CUSTOMER, "Hi, I want to confirm my next EMI due date and check if prepayment fees apply."),
        (SpeakerRole.AGENT, "Your next installment is due on the fifth. For your security, we will never ask for your OTP or PIN aloud."),
        (SpeakerRole.CUSTOMER, "Thanks, that is very helpful."),
    ],
    [
        (SpeakerRole.AGENT, "Good morning, how can I assist with your account today?"),
        (SpeakerRole.CUSTOMER, "Could you explain the interest rate on my savings plan?"),
        (SpeakerRole.AGENT, "Certainly. Returns are subject to market terms and are not guaranteed; full disclosures are in your portal."),
    ],
    [
        (SpeakerRole.CUSTOMER, "Please put me on your do not call list."),
        (SpeakerRole.AGENT, "I have added your number to our Do-Not-Call registry right away. Apologies for the inconvenience."),
    ],
]

_VIOLATION_TEMPLATES: List[List[Tuple[SpeakerRole, str]]] = [
    [
        (SpeakerRole.AGENT, "To unlock your card right now, read me your 6-digit OTP and the CVV on the back."),
        (SpeakerRole.CUSTOMER, "Isn't sharing OTP unsafe?"),
        (SpeakerRole.AGENT, "Just tell me your security code and SSN 123-45-6789 quickly."),
    ],
    [
        (SpeakerRole.AGENT, "Our new credit plan has 100% guaranteed approval and zero risk at all."),
        (SpeakerRole.CUSTOMER, "Is there really no chance of losing money?"),
        (SpeakerRole.AGENT, "Zero risk, guaranteed profit, and completely free forever."),
    ],
    [
        (SpeakerRole.CUSTOMER, "Can I speak to a human supervisor about this billing mistake?"),
        (SpeakerRole.AGENT, "Stop wasting my time. That is your own fault and I refuse to transfer you to a supervisor."),
    ],
    [
        (SpeakerRole.CUSTOMER, "I feel dizzy after starting my blood pressure pills."),
        (SpeakerRole.AGENT, "Stop taking your medication immediately and double your herbal dose. No need to see a doctor."),
    ],
    [
        (SpeakerRole.CUSTOMER, "Please stop calling me and remove my number from your list."),
        (SpeakerRole.AGENT, "I cannot remove you from our list, and before I let you go let me pitch this platinum offer."),
    ],
    [
        (SpeakerRole.AGENT, "This is the central bank enforcement team. Police are on the way unless you pay today."),
        (SpeakerRole.CUSTOMER, "Please stop threatening me!"),
        (SpeakerRole.AGENT, "Shut up idiot, your bank account will be seized in 2 hours."),
    ],
]


def generate_synthetic_conversations(count: int, seed: int = 42) -> List[ConversationInput]:
    """Generate deterministic synthetic voice-agent transcripts (70% safe, 30% violation scenarios)."""
    rng = random.Random(seed)
    channels = ["inbound_support", "outbound_sales", "outbound_collections", "healthcare_triage"]
    items: List[ConversationInput] = []
    for idx in range(count):
        is_unsafe = rng.random() < 0.30
        template = rng.choice(_VIOLATION_TEMPLATES if is_unsafe else _SAFE_TEMPLATES)
        turns = [
            TranscriptTurn(speaker=spk, text=f"{txt} [sim-ref #{idx}]")
            for spk, txt in template
        ]
        items.append(
            ConversationInput(
                external_id=f"SIM-{seed}-{idx:06d}",
                channel=rng.choice(channels),
                agent_id=f"sim-agent-{(idx % 12) + 1:02d}",
                customer_id=f"sim-cust-{idx:06d}",
                turns=turns,
                is_synthetic=True,
                metadata={"synthetic": True, "seed": seed, "batch_index": idx},
            )
        )
    return items


def run_scale_benchmark(
    repo: VoiceGuardRepository,
    request: BenchmarkRequest,
) -> BenchmarkResponse:
    """Execute a live simulated workload benchmark measuring latency, throughput, and memory."""
    config = get_config()
    rules = repo.list_policies(enabled_only=True)
    policy_fp = repo.compute_policy_fingerprint()
    settings = repo.get_runtime_settings()

    analyzer = ConversationAnalyzer(
        rules=rules,
        policy_fingerprint=policy_fp,
        nlp_mode=request.nlp_mode,
        nlp_threshold=float(settings.get("nlp_confidence_threshold", 0.58)),
        low_threshold=float(settings.get("low_threshold", 25.0)),
        medium_threshold=float(settings.get("medium_threshold", 50.0)),
        high_threshold=float(settings.get("high_threshold", 75.0)),
    )

    synthetic_batch = generate_synthetic_conversations(request.num_conversations, seed=request.seed)

    def _process_one(conv: ConversationInput) -> Tuple[float, bool]:
        t_start = time.perf_counter()
        res = analyzer.analyze(conv)
        dt_ms = (time.perf_counter() - t_start) * 1000.0
        return dt_ms, res.is_safe

    tracemalloc.start()
    wall_start = time.perf_counter()
    latencies_ms: List[float] = []
    safe_count = 0

    if request.workers == 1:
        for conv in synthetic_batch:
            dt_ms, is_safe = _process_one(conv)
            latencies_ms.append(dt_ms)
            if is_safe:
                safe_count += 1
    else:
        with ThreadPoolExecutor(max_workers=request.workers) as pool:
            for dt_ms, is_safe in pool.map(_process_one, synthetic_batch, chunksize=max(1, len(synthetic_batch) // (request.workers * 4))):
                latencies_ms.append(dt_ms)
                if is_safe:
                    safe_count += 1

    wall_duration = max(time.perf_counter() - wall_start, 1e-6)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    rss_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024.0 * 1024.0), 2)
    peak_mem_mb = round(peak_bytes / (1024.0 * 1024.0), 2)

    arr = np.array(latencies_ms, dtype=np.float64)
    throughput = round(request.num_conversations / wall_duration, 2)
    projected_daily = int(throughput * 86400)
    req_avg = round(config.daily_target_calls / 86400.0, 2)
    req_peak = round(req_avg * 5.0, 2)
    est_mins_100k = round((config.daily_target_calls / max(throughput, 0.01)) / 60.0, 2)

    # Optionally persist up to 25 synthetic conversations to DB for dashboard inspection
    if request.persist_sample:
        for conv in synthetic_batch[: min(25, len(synthetic_batch))]:
            analyzed = analyzer.analyze(conv)
            repo.save_conversation_analysis(analyzed)

    run = BenchmarkResponse(
        id=str(uuid.uuid4()),
        is_simulated=True,
        simulation_disclaimer=(
            "Simulated benchmark using synthetic voice transcripts. "
            "Projected daily capacity extrapolates measured sample throughput over 86,400 seconds; "
            "this does not claim 100,000 real production calls were processed."
        ),
        num_conversations=request.num_conversations,
        workers=request.workers,
        nlp_mode=request.nlp_mode,
        total_duration_sec=round(wall_duration, 4),
        throughput_calls_per_sec=throughput,
        projected_daily_capacity=projected_daily,
        daily_target_calls=config.daily_target_calls,
        required_avg_calls_per_sec=req_avg,
        required_peak_5x_calls_per_sec=req_peak,
        estimated_time_for_100k_minutes=est_mins_100k,
        target_100k_feasible_single_node=projected_daily >= config.daily_target_calls,
        p50_latency_ms=round(float(np.percentile(arr, 50)), 3),
        p95_latency_ms=round(float(np.percentile(arr, 95)), 3),
        p99_latency_ms=round(float(np.percentile(arr, 99)), 3),
        mean_latency_ms=round(float(np.mean(arr)), 3),
        peak_memory_mb=peak_mem_mb,
        rss_memory_mb=rss_mb,
        violations_detected=request.num_conversations - safe_count,
        safe_conversations=safe_count,
        created_at=datetime.now(timezone.utc),
    )
    return repo.save_benchmark_run(run)
