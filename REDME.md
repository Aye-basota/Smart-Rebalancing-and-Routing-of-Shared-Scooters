# Scooter rebalancing prototype

Python 3, no third-party packages. `solver.py` reads an official v2 case and writes a solution with explicit road paths. Each route may contain several pickups, deliveries, split quantities, and repeated station visits. Dijkstra selects road paths; a genetic algorithm optimizes fleet stops. The solver replans road paths when closures are revealed. Optional `--dynamic-ga` warm-starts a short genetic search for future stops while preserving completed visits and the current target of each van.

## Run and demonstrate

```bash
python solver.py data/benchmarks_v2/cases/edge_closure_detour.json --output /tmp/scooter-solution.json
python data/benchmarks_v2/benchmark.py evaluate data/benchmarks_v2/cases/edge_closure_detour.json /tmp/scooter-solution.json --output /tmp/official-result.json
python solver.py data/benchmarks_v2/cases/easy_daytime_s38.json --output /tmp/dynamic-solution.json --dynamic-ga --evaluations 250 --seconds 10
```

Open `data/vizualizator.html` in a browser. Load the case, `<output>.json`, and `<output>.json.reroutes.json` in its three file inputs. The solver also writes `<output>.json.evaluation.json`, containing allocation visits, actual road traversals, van loads, makespan, and distance. The official evaluator reports `reroute_count=0` for explicit `edge_ids`; the solver's actual replans are recorded in the separate log and shown by the visualizer.

`--seed` fixes the random stream, `--evaluations` limits official fitness evaluations, `--generations`, `--seconds`, and optional `--stall-generations` set additional stopping limits, and `--hill` enables bounded local improvement. Default GA settings are 1,000 evaluations and 2 seconds. `--no-optimize` runs the explicit-path greedy baseline. If no complete route is found, the CLI exits with status 2 and reports `unresolved`.

## Verification and measured results

```bash
python -m unittest test_solver.py -v
python -m unittest discover -s data/benchmarks_v2 -p 'test_*.py' -v
python run_benchmark.py --per-level 331 --seconds 10 --evaluations 250 --seeds 0 --skip-hill --output full_benchmark_results.json
python run_benchmark.py --per-level 20 --seconds 10 --evaluations 250 --seeds 0 1 --output benchmark_results.json
python run_dynamic_benchmark.py --per-level 20 --evaluations 250 --output dynamic_results.json
```

The full ordinary set has 991 cases. In `full_benchmark_results.json`, all 1,982 official-evaluator runs (greedy and GA) were complete, with no errors. Both methods emitted explicit `edge_ids`; GA used at most 250 fitness evaluations per case.

| Difficulty | Cases | Greedy km | GA km | Greedy makespan min | GA makespan min | GA mean runtime s |
|---|---:|---:|---:|---:|---:|---:|
| Easy | 331 | 18.28 | 10.22 | 25.20 | 17.07 | 0.072 |
| Medium | 330 | 70.96 | 50.76 | 62.76 | 52.08 | 0.146 |
| Hard | 330 | 213.55 | 187.21 | 114.32 | 111.54 | 0.479 |

GA reduced distance in 990 cases and tied in 1. The 60-case, two-seed sample in `benchmark_results.json` compares GA with bounded hill climbing at the same 250-evaluation limit: mean distance km was 10.34/10.19 (easy), 49.99/50.88 (medium), and 190.36/192.76 (hard), for GA/GA + hill climbing.

Hill climbing is optional because it did not improve medium or hard results at equal evaluation counts. `dynamic_results.json` compares closure-time warm starts with a dispatch GA allowed the same total number of evaluations. Among 7 affected cases, the dynamic run was better in 3, worse in 3, and tied in 1. It is optional for that reason. The solver completed all 9 official edge cases; 3 required path replanning, with a measured mean Dijkstra replan latency of about 0.015 ms on this machine. The full ordinary set plus the 9 official edge cases were run; these heuristic results do not establish global optimality.
