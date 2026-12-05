"""CLI runner for VoiceGuard AI simulated 100k-call scale benchmarking."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database.repository import VoiceGuardRepository
from src.database.session import get_db_manager
from src.models.schemas import BenchmarkRequest
from src.monitoring.benchmark import run_scale_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="VoiceGuard AI Scale Benchmark Runner")
    parser.add_argument("--calls", type=int, default=2000, help="Number of synthetic calls to process")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent worker threads")
    parser.add_argument("--mode", choices=["hybrid", "rules_only"], default="hybrid")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    manager = get_db_manager()
    manager.create_tables()
    repo = VoiceGuardRepository(manager)
    repo.seed_policies_from_file()

    result = run_scale_benchmark(
        repo,
        BenchmarkRequest(
            num_conversations=args.calls,
            workers=args.workers,
            nlp_mode=args.mode,
            seed=args.seed,
            persist_sample=False,
        ),
    )
    print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
