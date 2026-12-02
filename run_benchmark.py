"""Reproducible, official-evaluator comparison on a stratified v2 sample."""

import argparse
import json
from pathlib import Path
import statistics
import time

from solver import solve

ROOT = Path(__file__).parent / "data" / "benchmarks_v2" / "cases"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-level", type=int, default=20)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--evaluations", type=int, default=250)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--skip-hill", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("benchmark_results.json"))
    args = parser.parse_args()
    paths = []
    for level in ("easy", "medium", "hard"):
        candidates = sorted(ROOT.glob(f"{level}_*.json"))
        step = max(1, len(candidates) // args.per_level)
        paths.extend(candidates[::step][:args.per_level])
    rows = []
    for path in paths:
        case = json.loads(path.read_text())
        methods = [("greedy", None, False)]
        methods += [("ga", seed, False) for seed in args.seeds]
        if not args.skip_hill:
            methods += [("memetic", seed, True) for seed in args.seeds]
        for method, seed, hill in methods:
            started = time.perf_counter()
            try:
                _, log, result, search = solve(
                    case, optimize_routes=method != "greedy", seconds=args.seconds,
                    generations=10000, population=20, seed=seed or 0, hill=hill,
                    evaluation_limit=args.evaluations, dynamic_ga=False)
                rows.append({"case": case["id"], "level": case["difficulty"],
                             "method": method, "seed": seed, "complete": result["complete"],
                             "distance_km": result["distance_km"],
                             "makespan_minutes": result["makespan_minutes"],
                             "reroutes": len(log["reroutes"]),
                             "reroute_latency_ms": sum(event["latency_ms"]
                                 for event in log["reroutes"]),
                             "evaluations": search["evaluations"],
                             "runtime_seconds": time.perf_counter() - started})
            except ValueError as exc:
                rows.append({"case": case["id"], "level": case["difficulty"],
                             "method": method, "seed": seed, "complete": False,
                             "error": str(exc), "runtime_seconds": time.perf_counter() - started})
    summary = {}
    for level in ("easy", "medium", "hard"):
        for method in (("greedy", "ga") if args.skip_hill else ("greedy", "ga", "memetic")):
            group = [r for r in rows if r["level"] == level and r["method"] == method]
            good = [r for r in group if r["complete"]]
            summary[f"{level}/{method}"] = {
                "runs": len(group), "complete": len(good),
                "mean_distance_km": statistics.mean(r["distance_km"] for r in good) if good else None,
                "mean_makespan_minutes": statistics.mean(r["makespan_minutes"] for r in good) if good else None,
                "mean_runtime_seconds": statistics.mean(r["runtime_seconds"] for r in group),
                "mean_evaluations": statistics.mean(r["evaluations"] for r in good) if good else None,
                "total_reroutes": sum(r["reroutes"] for r in good),
                "mean_reroute_latency_ms": (sum(r["reroute_latency_ms"] for r in good)
                    / sum(r["reroutes"] for r in good)) if sum(r["reroutes"] for r in good) else None,
            }
    args.output.write_text(json.dumps({"settings": {"per_level": args.per_level,
        "seconds": args.seconds, "evaluations": args.evaluations,
        "seeds": args.seeds, "skip_hill": args.skip_hill}, "summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
