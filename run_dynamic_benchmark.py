"""Compare closure-time warm starts with equal-evaluation dispatch search."""

import argparse
import json
from pathlib import Path
import statistics

from solver import solve

ROOT = Path(__file__).parent / "data" / "benchmarks_v2" / "cases"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-level", type=int, default=20)
    parser.add_argument("--evaluations", type=int, default=250)
    parser.add_argument("--output", type=Path, default=Path("dynamic_results.json"))
    args = parser.parse_args()
    rows = []
    for level in ("easy", "medium", "hard"):
        paths = sorted(ROOT.glob(f"{level}_*.json"))
        step = max(1, len(paths) // args.per_level)
        for path in paths[::step][:args.per_level]:
            case = json.loads(path.read_text())
            try:
                _, log, dynamic, stats = solve(case, seconds=10, generations=10000,
                    evaluation_limit=args.evaluations, dynamic_ga=True)
                if not stats.get("dynamic_reoptimizations"):
                    continue
                total_evaluations = stats["evaluations"] + stats["dynamic_evaluations"]
                _, _, static_initial, _ = solve(case, seconds=10, generations=10000,
                    evaluation_limit=args.evaluations, dynamic_ga=False)
                _, _, static, _ = solve(case, seconds=10, generations=10000,
                    evaluation_limit=total_evaluations, dynamic_ga=False)
                rows.append({"case": case["id"], "level": level,
                    "dynamic_distance_km": dynamic["distance_km"],
                    "static_initial_distance_km": static_initial["distance_km"],
                    "static_equal_distance_km": static["distance_km"],
                    "dynamic_makespan_minutes": dynamic["makespan_minutes"],
                    "static_equal_makespan_minutes": static["makespan_minutes"],
                    "initial_evaluations": stats["evaluations"],
                    "dynamic_evaluations": stats["dynamic_evaluations"],
                    "replans": len(log["reroutes"]),
                    "mean_reroute_latency_ms": statistics.mean(
                        e["latency_ms"] for e in log["reroutes"]) if log["reroutes"] else None,
                    "complete": dynamic["complete"] and static["complete"]})
            except ValueError as exc:
                rows.append({"case": case["id"], "level": level, "error": str(exc),
                             "complete": False})
    good = [row for row in rows if row["complete"]]
    summary = {"affected_cases": len(rows), "complete_pairs": len(good),
               "better_than_initial": sum(r["dynamic_distance_km"] < r["static_initial_distance_km"] - 1e-8
                                          for r in good),
               "dynamic_better": sum(r["dynamic_distance_km"] < r["static_equal_distance_km"] - 1e-8
                                     for r in good),
               "dynamic_worse": sum(r["dynamic_distance_km"] > r["static_equal_distance_km"] + 1e-8
                                    for r in good),
               "mean_dynamic_distance_km": statistics.mean(r["dynamic_distance_km"] for r in good)
                                           if good else None,
               "mean_static_equal_distance_km": statistics.mean(r["static_equal_distance_km"]
                                                        for r in good) if good else None}
    args.output.write_text(json.dumps({"settings": {"per_level": args.per_level,
        "initial_evaluations": args.evaluations, "seed": 0},
        "summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
