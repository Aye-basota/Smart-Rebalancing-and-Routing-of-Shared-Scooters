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

## Architecture and algorithm

The project has one solver, the official benchmark package, and a visualizer. The solver does not depend on the visualizer. Data moves through it in this order:

```text
Case JSON → greedy starting plan → genetic search → road paths and closure replay
          → independent + official checks → solution, reroute log, and metrics
```

### 1. Read the city and represent a plan

A case contains a **directed road graph**, scooter stations, vans, a deadline, and road-closure events. Each road has a physical distance and a travel time for each time period. A station has its current scooter count and its target count. Vans start empty and can carry at most 10 scooters.

One genetic-algorithm individual is a **complete fleet plan**: one ordered list of service stops per van. A service token means “pick up this many scooters here” or “drop off this many scooters here.” For example, a van can do `pick up 6 → pick up 4 → drop off 3 → drop off 7`. Its load is then `0 → 6 → 10 → 7 → 0`. Pickup and delivery stops may be interleaved; a van does not have to empty its load after each pickup.

### 2. Build and improve the stop plan

The official **greedy search** creates the first feasible plan. The solver turns its pickups and deliveries into service tokens and creates a varied starting population by changing that plan.

The **genetic algorithm (GA)** then repeats these steps:

1. Select promising plans using a small tournament.
2. Combine parts of two plans. Route-aware crossover keeps useful van routes and fills in missing services from the other parent.
3. Mutate the child by moving a pickup and delivery, reordering a stop, or exchanging equal-size services between vans.
4. Check every van's load after every stop. Reject or repair a child if it duplicates a service, drops scooters it does not carry, exceeds capacity, or finishes with a nonempty van.
5. Score valid plans with the official evaluator. A complete, on-time plan comes first; among complete plans, shorter total distance wins, then a shorter completion time. Keep the best plan found, even if later generations are worse.

The search stops when it reaches its time, generation, or evaluation limit. `--seed` makes its random choices repeatable. The greedy plan remains a fallback if the search does not produce a valid improvement.

### 3. Turn stops into road routes

**Dijkstra's algorithm** finds a path between successive stops on the road graph. The solver prefers shorter physical distance while tracking travel time separately. If that path cannot meet the deadline, it can try a faster path. The solution JSON contains the exact road IDs (`edge_ids`) taken on every leg, so the official evaluator and visualizer can replay the same movement.

When a closure is revealed, a van already on a road finishes that road. At the next junction, the solver checks the remaining path and computes a detour around closed roads. The optional `--dynamic-ga` mode also starts a short GA search from the current plan. It freezes completed stops and the current target, so only future work can change. Initial planning does not use future closure events.

### 4. Check and export the result

The solver independently replays all vans and checks scooter conservation, station stock, van loads, road availability, and deadlines. It also calls the official evaluator. A failed plan is not reported as complete.

The three output files have separate jobs: the **solution** holds stops and roads, the **reroute log** records decisions made after closures, and the **evaluation** holds detailed visits, traversals, loads, distance, and completion time. The visualizer only reads these files; it does not run the Python solver.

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

| Path | Purpose |
|---|---|
| `solver.py` | Final solver and command-line entry point. Contains the graph search, GA operators, closure replay, validation, and JSON export. |
| `scripts/benchmark.py` | Runs the final solver on many official cases and writes a JSON report. It is not needed for a single route. |
| `tests/test_solver.py` | Tests routing, capacities, genetic operators, determinism, conservation, and closure handling. |
| `data/benchmarks_v2/cases/` | The 1,000 official input cases, including nine control cases. |
| `data/benchmarks_v2/benchmark.py` | Official evaluator and greedy seed implementation. This file is kept unchanged. |
| `data/benchmarks_v2/test_benchmark.py` | Tests supplied with the official evaluator. |
| `data/benchmarks_v2/generate.py` and `manifest.json` | Official case generator and case checksums. |
| `data/vizualizator.html` | Existing browser visualizer. Open this file to watch a solution. |
| `data/HACHATON_DESCRIPTION.md`, `data/VIZUALIZATOR_GUIDE.md`, `data/uniform_rules_for_everyone.txt` | Original task brief, visualizer instructions, and common evaluation rules. |
| `examples/` | Ready-made solution, reroute log, and evaluation for the road-closure demo. |
| `results/full_benchmark_results.json` | Saved full benchmark results used for the table above. |
| `outputs/` | Generated when you run the solver or benchmark script; ignored by Git. |
