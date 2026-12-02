# Progress

- **Status:** Working v2 prototype. Genetic fleet-stop optimization, Dijkstra road routing, explicit paths, independent fleet validator, closure rerouting, optional evolutionary warm starts, CLI outputs, visualizer-compatible reroute log.
- **Decision:** Default GA has no hill climbing or closure-time GA because equal-budget samples did not show consistent benefit. Both are available with `--hill` and `--dynamic-ga`. Future closures are excluded from dispatch fitness.
- **Interfaces:** `python solver.py CASE --output SOLUTION.json`; outputs solution, `.reroutes.json`, `.evaluation.json`. Load case, solution, and reroute log in `data/vizualizator.html`.
- **Benchmark:** `python run_benchmark.py --per-level 331 --seconds 10 --evaluations 250 --seeds 0 --skip-hill`; all 991 ordinary cases, 1,982 official-evaluator runs, all complete, zero errors. Mean distance km, greedy/GA: easy 18.28/10.22; medium 70.96/50.76; hard 213.55/187.21. GA better on 990 cases, tied on 1. Details in `full_benchmark_results.json`. The 60-case, two-seed GA versus hill sample is in `benchmark_results.json`.
- **Dynamic:** `python run_dynamic_benchmark.py --per-level 20 --evaluations 250`; 7 affected cases, dynamic vs equal-evaluation dispatch GA: 3 better, 3 worse, 1 tie. Details in `dynamic_results.json`. All 9 official edge cases complete; 3 reroutes, mean path replan latency ~0.015 ms.
- **Tests:** `python -m unittest test_solver.py -q` (8 tests); `python -m unittest discover -s data/benchmarks_v2 -p 'test_*.py' -q` (12 official tests).
- **Known limits:** The published dataset has no live callback; dynamic replanning is replayed from revealed event times and emitted as explicit roads plus a separate log. No global optimality claim.
- **Next:** Demo with `edge_closure_detour` and the visualizer; use the measured table in presentation, add team names/responsibilities and GitLab link.
