# Scooter Rebalancing

This program plans where vans pick up scooters, where they drop them off, and which roads they take. It reads a hackathon case and produces routes that work with the official evaluator and visualizer. It needs Python 3 and no extra packages.

## Quick start

From the project directory, run:

```bash
python3 solver.py data/benchmarks_v2/cases/edge_closure_detour.json --output outputs/demo.json
```

The terminal shows whether the plan is complete, the total distance, the completion time, and the number of reroutes. For this example, expect `complete: true`, **4.9 km**, **8 minutes**, and **1 reroute**.

The program creates three files in `outputs/`:

- `demo.json` — van stops and the exact roads between them;
- `demo.json.reroutes.json` — where and when a closed road caused a detour;
- `demo.json.evaluation.json` — detailed trips, van loads, and final metrics.

The same three files are available in `examples/` if you want to view a finished run without running the solver.

## Watch the vans on the map

Open `data/vizualizator.html` in a browser. In **“1 · Benchmark input”**, select:

1. **Case JSON:** `data/benchmarks_v2/cases/edge_closure_detour.json`;
2. **Solution JSON:** `outputs/demo.json` or `examples/edge_closure_solution.json`;
3. **Reroute log:** `outputs/demo.json.reroutes.json` or `examples/edge_closure_reroutes.json`.

Click **▶ Start**. A van drives to a junction, discovers the road closure, and takes a detour. The **⟳** marker shows where it changed its path. The visualizer also shows each route and van load.

## How the solver works

1. **Make a first plan.** The official greedy method quickly produces a starting route. The genetic algorithm uses it as a seed.
2. **Improve the stops.** The genetic algorithm tries different stop orders and moves work between vans. It keeps the best valid plan found. A van can pick up scooters at several places before making several deliveries.
3. **Choose roads.** Dijkstra's algorithm finds paths through the road graph. Road distance and travel time are tracked separately.
4. **Handle closures.** When a road closes, a van reaches the next junction and finds another path. The optional `--dynamic-ga` mode can also improve stops that have not yet been served, while preserving completed actions.
5. **Check the result.** The solver checks van capacity, scooter availability, deadlines, and scooter conservation. It uses both its own validator and the official evaluator.

The initial plan does not use information about future closures. The solver is a heuristic, so it does not claim that its routes are globally optimal.

## Other cases and tests

To solve another case, replace the case path in the quick-start command with any JSON file from `data/benchmarks_v2/cases/`. Add `--dynamic-ga` to enable genetic replanning after a closure.

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -m unittest discover -s data/benchmarks_v2 -p 'test_*.py' -v
python3 -m scripts.benchmark --limit 10
```

The last command checks the first 10 cases. Remove `--limit 10` to check the full set; the report goes to `outputs/benchmark.json`. Use `--evaluations` and `--seconds` to change the search budget.

## Verified results

`results/full_benchmark_results.json` contains the run on all 991 ordinary cases, with up to 250 fitness evaluations per case. Every solution was complete. The nine control cases, including road closures, also passed. Mean results from the official evaluator:

| Difficulty | Cases | Our distance (km) | Last van time (min) |
|---|---:|---:|---:|
| Easy | 331 | 10.22 | 17.07 |
| Medium | 330 | 50.76 | 52.08 |
| Hard | 330 | 187.21 | 111.54 |

The official greedy baseline traveled 18.28, 70.96, and 213.55 km on average for easy, medium, and hard cases. Our solver reduced distance in 990 cases and tied in one. These measured results do not prove global optimality.

## Project layout

- `solver.py` — the solver and command-line entry point;
- `tests/` — solver tests;
- `scripts/benchmark.py` — runs the final solver on benchmark cases;
- `data/` — official cases, evaluator, visualizer, and task description;
- `examples/` — ready-to-view map example;
- `results/` — saved full benchmark results;
- `outputs/` — created when you run the program and ignored by Git.
