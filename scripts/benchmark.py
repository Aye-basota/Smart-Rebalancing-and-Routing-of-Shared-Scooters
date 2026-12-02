"""Evaluate the final solver on the bundled official cases."""

import argparse
import json
from pathlib import Path
import statistics
import time

from solver import solve

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "data" / "benchmarks_v2" / "cases"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "benchmark.json")
    parser.add_argument("--evaluations", type=int, default=250)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--limit", type=int, help="run only the first N cases")
    args = parser.parse_args()
    paths = sorted(args.cases.glob("*.json"))
    if args.limit is not None:
        paths = paths[:args.limit]
    if not paths:
        parser.error("no case files found")
    rows = []
    for path in paths:
        case = json.loads(path.read_text(encoding="utf-8-sig"))
        started = time.perf_counter()
        try:
            _, log, result, stats = solve(
                case, seconds=args.seconds, generations=10000,
                evaluation_limit=args.evaluations, seed=args.seed)
            rows.append({"case": case["id"], "difficulty": case["difficulty"],
                         "complete": result["complete"],
                         "distance_km": result["distance_km"],
                         "makespan_minutes": result["makespan_minutes"],
                         "replans": len(log["reroutes"]),
                         "evaluations": stats["evaluations"],
                         "runtime_seconds": time.perf_counter() - started})
        except ValueError as exc:
            rows.append({"case": case["id"], "difficulty": case["difficulty"],
                         "complete": False, "error": str(exc),
                         "runtime_seconds": time.perf_counter() - started})
    summary = {}
    for level in sorted({row["difficulty"] for row in rows}):
        group = [row for row in rows if row["difficulty"] == level]
        good = [row for row in group if row["complete"]]
        summary[level] = {"cases": len(group), "complete": len(good),
                          "mean_distance_km": statistics.mean(r["distance_km"] for r in good)
                          if good else None,
                          "mean_makespan_minutes": statistics.mean(r["makespan_minutes"] for r in good)
                          if good else None,
                          "mean_runtime_seconds": statistics.mean(r["runtime_seconds"] for r in group)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
