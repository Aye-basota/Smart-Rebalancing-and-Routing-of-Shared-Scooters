"""Memetic genetic solver for the bundled scooter rebalancing benchmark."""

import argparse
from collections import defaultdict
from functools import lru_cache
from heapq import heappop, heappush
import json
import math
from pathlib import Path
import random
import sys
import time

from data.benchmarks_v2.benchmark import evaluate, greedy, validate_case


class Graph:
    def __init__(self, case, metric):
        self.metric = metric
        self.period = case["period"]
        self.edges = {edge["id"]: edge for edge in case["edges"]}
        self.outgoing = defaultdict(list)
        for edge in case["edges"]:
            self.outgoing[edge["from"]].append(edge)

    @lru_cache(maxsize=100000)
    def path(self, source, target, closed=frozenset()):
        """Dijkstra with the other metric as a deterministic tie breaker."""
        if source == target:
            return (), 0.0, 0.0
        queue = [(0.0, 0.0, source)]
        best = {source: (0.0, 0.0)}
        parent = {}
        while queue:
            primary, secondary, node = heappop(queue)
            if (primary, secondary) != best[node]:
                continue
            if node == target:
                ids = []
                while node != source:
                    edge = parent[node]
                    ids.append(edge["id"])
                    node = edge["from"]
                ids.reverse()
                return (tuple(ids),
                        sum(self.edges[e]["travel_minutes"][self.period] for e in ids),
                        sum(self.edges[e]["distance_km"] for e in ids))
            for edge in self.outgoing[node]:
                if edge["id"] in closed:
                    continue
                km = edge["distance_km"]
                minutes = edge["travel_minutes"][self.period]
                add = (km, minutes) if self.metric == "distance" else (minutes, km)
                cost = (primary + add[0], secondary + add[1])
                nxt = edge["to"]
                if cost < best.get(nxt, (math.inf, math.inf)):
                    best[nxt] = cost
                    parent[nxt] = edge
                    heappush(queue, (*cost, nxt))
        return None


def seed_from_greedy(case):
    """Numbered pickup/drop tokens preserve quantities without fixed van cycles."""
    jobs = []
    routes = [[] for _ in case["trucks"]]
    truck_index = {truck["id"]: i for i, truck in enumerate(case["trucks"])}
    for route in greedy(case)["routes"]:
        genes = routes[truck_index[route["truck_id"]]]
        for pickup, drop in zip(route["stops"][::2], route["stops"][1::2]):
            assert pickup["pickup"] == drop["drop"]
            jobs.append((pickup["station_id"], drop["station_id"], pickup["pickup"]))
            token = len(jobs)
            genes.extend((token, -token))
    return jobs, routes


def copy_routes(routes):
    return [route.copy() for route in routes]


def legal(routes, jobs, capacities):
    """Check unique services, each van load, and the full service multiset."""
    if len(routes) != len(capacities):
        return False
    seen = set()
    for route, capacity in zip(routes, capacities):
        load = 0
        for token in route:
            if token == 0 or abs(token) > len(jobs) or token in seen:
                return False
            seen.add(token)
            load += jobs[abs(token) - 1][2] * (1 if token > 0 else -1)
            if not 0 <= load <= capacity:
                return False
        if load:
            return False
    return len(seen) == 2 * len(jobs)


def move_pair(routes, rng, frozen=None):
    """Transfer a complete job; its services may surround other visits."""
    child = copy_routes(routes)
    frozen = frozen or [0] * len(child)
    tokens = [token for i, route in enumerate(child) for token in route[frozen[i]:]
              if token > 0 and -token in route[frozen[i]:]]
    if not tokens:
        return child
    token = rng.choice(tokens)
    for route in child:
        if token in route:
            route.remove(token)
        if -token in route:
            route.remove(-token)
    dest = rng.randrange(len(child))
    first = rng.randrange(frozen[dest], len(child[dest]) + 1)
    child[dest].insert(first, token)
    second = rng.randrange(first + 1, len(child[dest]) + 1)
    child[dest].insert(second, -token)
    return child


def mutate(routes, jobs, capacities, rng, frozen=None):
    frozen = frozen or [0] * len(routes)
    for _ in range(12):
        child = copy_routes(routes)
        kind = rng.randrange(4)
        if kind == 0:
            child = move_pair(child, rng, frozen)
        elif kind == 3:
            # Equal-size services can trade vans without changing either load curve.
            sign = rng.choice((-1, 1))
            amount = rng.choice(jobs)[2] if jobs else 0
            options = [(i, k) for i, route in enumerate(child)
                       for k, token in enumerate(route) if k >= frozen[i]
                       if (1 if token > 0 else -1) == sign
                       and jobs[abs(token) - 1][2] == amount]
            if len(options) >= 2:
                (a, x), (b, y) = rng.sample(options, 2)
                child[a][x], child[b][y] = child[b][y], child[a][x]
        else:
            occupied = [i for i, route in enumerate(child)
                        if len(route) - frozen[i] > 1]
            if not occupied:
                return child
            k = rng.choice(occupied)
            i = rng.randrange(frozen[k], len(child[k]))
            token = child[k].pop(i)
            child[k].insert(rng.randrange(frozen[k], len(child[k]) + 1), token)
        if legal(child, jobs, capacities):
            return child
    return copy_routes(routes)


def crossover(first, second, jobs, capacities, rng, frozen=None):
    """Preserve complete van routes and fill the remaining jobs from parent two."""
    frozen = frozen or [0] * len(first)
    child = [route[:frozen[i]] for i, route in enumerate(first)]
    keep = {i for i in range(len(first)) if rng.random() < 0.5}
    if len(keep) == len(first):
        keep.remove(rng.choice(sorted(keep)))
    used = {token for route in child for token in route}
    for i in keep:
        child[i] = first[i].copy()
        used.update(child[i])
    for i, route in enumerate(second):
        child[i].extend(token for token in route[frozen[i]:] if token not in used)
    if legal(child, jobs, capacities):
        return child
    # Keep the first parent's service allocation; import the second parent's
    # relative stop order where it remains capacity-safe.
    repaired = copy_routes(first)
    rank = {token: k for k, token in enumerate(
        token for route in second for token in route)}
    changed = False
    for i in range(len(first)):
        if i in keep:
            continue
        candidate = first[i][:frozen[i]] + sorted(first[i][frozen[i]:], key=rank.get)
        old = repaired[i]
        repaired[i] = candidate
        if legal(repaired, jobs, capacities):
            changed |= candidate != old
        else:
            repaired[i] = old
    return repaired if changed else None


def render(case, routes, jobs, graph):
    """Replay revealed closures at junctions, retaining executed roads and loads."""
    stations = {s["id"]: s["node_id"] for s in case["stations"]}
    events = sorted(case["events"], key=lambda e: e["at_minute"])
    output, reroutes = [], []
    for truck, genes in zip(case["trucks"], routes):
        tid = truck["id"]
        node, minute = truck["start_node_id"], 0.0
        stops = []
        for token in genes:
            source, dest, count = jobs[abs(token) - 1]
            sid = source if token > 0 else dest
            target = stations[sid]
            operation = "pickup" if token > 0 else "drop"
            closed = frozenset(eid for event in events if event["at_minute"] <= minute + 1e-9
                               for eid in event["edge_ids"])
            planned = graph.path(node, target, closed)
            if planned is None:
                raise ValueError(f"No path from {node} to {target}")
            remaining = list(planned[0])
            actual = []
            while node != target:
                closed = frozenset(eid for event in events if event["at_minute"] <= minute + 1e-9
                                   for eid in event["edge_ids"])
                affected = sorted(set(remaining).intersection(closed))
                if affected:
                    replanning_started = time.perf_counter()
                    new_path = graph.path(node, target, closed)
                    latency_ms = (time.perf_counter() - replanning_started) * 1000
                    if new_path is None:
                        raise ValueError(f"Closure disconnected {node} from {target}")
                    replacement = list(new_path[0])
                    reroutes.append({
                        "at_minute": minute, "truck_id": tid, "node_id": node,
                        "station_id": sid, "closed_edge_ids": affected,
                        "old_edge_ids": remaining.copy(), "new_edge_ids": replacement.copy(),
                        "latency_ms": latency_ms,
                    })
                    remaining = replacement
                eid = remaining.pop(0)
                edge = graph.edges[eid]
                actual.append(eid)
                minute += edge["travel_minutes"][case["period"]]
                node = edge["to"]
            stops.append({"station_id": sid, operation: count, "edge_ids": actual})
        output.append({"truck_id": tid, "stops": stops})
    return {"routes": output}, {"reroutes": reroutes}


def validate_solution(case, solution):
    """Independent fleet replay for generated paths and scooter conservation."""
    roads = {edge["id"]: edge for edge in case["edges"]}
    stations = {station["id"]: station for station in case["stations"]}
    trucks = {truck["id"]: truck for truck in case["trucks"]}
    stock = {sid: station["available"] for sid, station in stations.items()}
    loads = {tid: truck["initial_load"] for tid, truck in trucks.items()}
    initial_total = sum(stock.values()) + sum(loads.values())
    visits = []
    distance = 0.0
    makespan = 0.0
    seen = set()
    for route in solution["routes"]:
        tid = route["truck_id"]
        if tid not in trucks or tid in seen:
            raise ValueError("Invalid or duplicated truck")
        seen.add(tid)
        node, minute = trucks[tid]["start_node_id"], 0.0
        for stop in route["stops"]:
            if stop["station_id"] not in stations or "edge_ids" not in stop:
                raise ValueError("Invalid station or missing explicit path")
            for eid in stop["edge_ids"]:
                edge = roads.get(eid)
                if edge is None or edge["from"] != node:
                    raise ValueError("Disconnected road path")
                if any(event["at_minute"] <= minute + 1e-9 and eid in event["edge_ids"]
                       for event in case["events"]):
                    raise ValueError("Entered a closed road")
                minute += edge["travel_minutes"][case["period"]]
                distance += edge["distance_km"]
                node = edge["to"]
            if node != stations[stop["station_id"]]["node_id"]:
                raise ValueError("Path ends before the service station")
            visits.append((minute, tid, stop))
        if minute > case["deadline_minutes"] + 1e-9:
            raise ValueError("Deadline exceeded")
        makespan = max(makespan, minute)
    for _, tid, stop in sorted(visits, key=lambda visit: (visit[0], visit[1])):
        sid = stop["station_id"]
        pickup, drop = stop.get("pickup", 0), stop.get("drop", 0)
        if any(type(x) is not int or x < 0 for x in (pickup, drop)):
            raise ValueError("Invalid service quantity")
        if drop > loads[tid] or pickup > stock[sid] + drop:
            raise ValueError("Scooter stock or load underflow")
        loads[tid] += pickup - drop
        stock[sid] += drop - pickup
        if loads[tid] > trucks[tid]["capacity"]:
            raise ValueError("Truck capacity exceeded")
        if sum(stock.values()) + sum(loads.values()) != initial_total:
            raise ValueError("Scooter conservation violated")
    if any(loads.values()) or any(stock[sid] != station["target"]
                                  for sid, station in stations.items()):
        raise ValueError("Final scooter distribution incomplete")
    return distance, makespan


def optimize(case, jobs, seed, seconds, generations, population_size, hill, rng,
             evaluation_limit, known_events=None, frozen=None, stall_generations=None):
    capacities = [truck["capacity"] for truck in case["trucks"]]
    planning_case = dict(case, events=known_events or [])
    frozen = frozen or [0] * len(seed)
    graph = Graph(planning_case, "distance")
    scores = {}
    deadline = time.perf_counter() + seconds
    evaluations = 0

    def score(routes):
        nonlocal evaluations
        key = tuple(tuple(route) for route in routes)
        if key not in scores:
            if evaluations >= evaluation_limit:
                return (3, math.inf, math.inf)
            evaluations += 1
            try:
                solution, _ = render(planning_case, routes, jobs, graph)
                result = evaluate(planning_case, solution)
                scores[key] = (0 if result["complete"] else 1,
                               result["distance_km"], result["makespan_minutes"])
            except ValueError:
                scores[key] = (2, math.inf, math.inf)
        return scores[key]

    population = [copy_routes(seed)]
    known = {tuple(tuple(route) for route in seed)}
    score(seed)
    attempts = 0
    while (len(population) < population_size and attempts < population_size * 15
           and evaluations < evaluation_limit and time.perf_counter() < deadline):
        attempts += 1
        candidate = copy_routes(seed)
        for _ in range(rng.randint(1, max(2, len(jobs) // 3))):
            candidate = mutate(candidate, jobs, capacities, rng, frozen)
        key = tuple(tuple(route) for route in candidate)
        if key not in known:
            known.add(key)
            score(candidate)
            population.append(candidate)
    population.sort(key=score)
    best = copy_routes(population[0])
    completed_generations = 0
    stagnant = 0
    for _ in range(generations):
        if (time.perf_counter() >= deadline or evaluations >= evaluation_limit
                or (stall_generations is not None and stagnant >= stall_generations)):
            break
        completed_generations += 1
        stagnant += 1
        def tournament():
            return min(rng.sample(population, min(3, len(population))), key=score)
        child = crossover(tournament(), tournament(), jobs, capacities, rng, frozen)
        if child is None:
            continue
        child = mutate(child, jobs, capacities, rng, frozen)
        if hill and score(child) < score(population[len(population) // 2]):
            # Spend local-search evaluations only on promising offspring.
            for _ in range(2):
                neighbor = mutate(child, jobs, capacities, rng, frozen)
                if score(neighbor) < score(child):
                    child = neighbor
        key = tuple(tuple(route) for route in child)
        if key in known:
            continue
        known.add(key)
        value = score(child)
        if value < score(best):
            best = copy_routes(child)
            stagnant = 0
        population.append(child)
        population.sort(key=score)
        population = population[:population_size]
    return best, {"evaluations": evaluations, "generations": completed_generations,
                  "population": len(population), "planning_score": score(best)}


def warm_start_after_events(case, jobs, routes, seed, evaluation_limit):
    """Reoptimize only future services after a closure becomes known."""
    current = copy_routes(routes)
    known_events = []
    total_evaluations = 0
    reoptimizations = 0
    for event_index, event in enumerate(sorted(case["events"], key=lambda e: e["at_minute"])):
        known_events.append(event)
        known_case = dict(case, events=known_events.copy())
        solution, log = render(known_case, current, jobs, Graph(case, "distance"))
        affected = set(event["edge_ids"])
        if not any(affected.intersection(item["closed_edge_ids"])
                   for item in log["reroutes"]):
            continue
        state = evaluate(known_case, solution)
        by_truck = {route["truck_id"]: route for route in state["routes"]}
        frozen = []
        for truck, route in zip(case["trucks"], current):
            visits = by_truck[truck["id"]]["visits"]
            completed = sum(v["at_minute"] <= event["at_minute"] + 1e-9 for v in visits)
            # Keep the current target too: a van may already be on its incoming edge.
            frozen.append(min(len(route), completed + 1))
        if all(count == len(route) for count, route in zip(frozen, current)):
            continue
        current, stats = optimize(
            case, jobs, current, seconds=0.1, generations=100,
            population_size=10, hill=False, rng=random.Random(seed + event_index + 1),
            evaluation_limit=min(60, evaluation_limit), known_events=known_events.copy(),
            frozen=frozen)
        total_evaluations += stats["evaluations"]
        reoptimizations += 1
    return current, {"dynamic_evaluations": total_evaluations,
                     "dynamic_reoptimizations": reoptimizations}


def solve(case, optimize_routes=True, seconds=2.0, generations=100,
          population=20, seed=0, hill=False, evaluation_limit=1000,
          dynamic_ga=False, stall_generations=None):
    validate_case(case)
    jobs, baseline = seed_from_greedy(case)
    search = {"evaluations": 0, "generations": 0, "population": 1}
    candidates = [baseline]
    if optimize_routes and jobs:
        improved, search = optimize(case, jobs, baseline, seconds, generations,
                                    population, hill, random.Random(seed), evaluation_limit,
                                    stall_generations=stall_generations)
        initial_improved = copy_routes(improved)
        if dynamic_ga and case["events"]:
            improved, dynamic_stats = warm_start_after_events(
                case, jobs, improved, seed, evaluation_limit)
            search.update(dynamic_stats)
        candidates = [improved, initial_improved, baseline]
    for genes in candidates:
        for metric in ("distance", "time"):
            try:
                solution, log = render(case, genes, jobs, Graph(case, metric))
                result = evaluate(case, solution)
                if result["complete"]:
                    checked_distance, checked_time = validate_solution(case, solution)
                    if (abs(checked_distance - result["distance_km"]) > 1e-7
                            or abs(checked_time - result["makespan_minutes"]) > 1e-7):
                        raise ValueError("Validator and official metrics differ")
                    return solution, log, result, search
            except ValueError:
                pass
    raise ValueError("Solver did not find a complete feasible route")


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="v2 benchmark case JSON")
    parser.add_argument("--output", type=Path, required=True, help="solution JSON for the evaluator")
    parser.add_argument("--no-optimize", action="store_true", help="use the greedy baseline")
    parser.add_argument("--hill", action="store_true", help="enable bounded hill climbing")
    parser.add_argument("--dynamic-ga", action="store_true",
                        help="warm-start a short genetic search after relevant closures")
    parser.add_argument("--seconds", type=float, default=2.0)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--evaluations", type=int, default=1000)
    parser.add_argument("--stall-generations", type=int, help="stop after this many unimproved generations")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if (args.seconds < 0 or args.generations < 0 or args.population < 1
            or args.evaluations < 1 or (args.stall_generations is not None
                                        and args.stall_generations < 1)):
        parser.error("invalid search budget")
    case = json.loads(args.case.read_text(encoding="utf-8-sig"))
    try:
        solution, log, result, search = solve(case, not args.no_optimize, args.seconds,
                                              args.generations, args.population,
                                              args.seed, args.hill, args.evaluations,
                                              args.dynamic_ga, args.stall_generations)
    except ValueError as exc:
        print(json.dumps({"status": "unresolved", "error": str(exc)}), file=sys.stderr)
        raise SystemExit(2) from exc
    write_json(args.output, solution)
    write_json(str(args.output) + ".reroutes.json", log)
    write_json(str(args.output) + ".evaluation.json", result)
    print(json.dumps({key: result[key] for key in
                      ("complete", "makespan_minutes", "distance_km")}
                     | {"observed_replans": len(log["reroutes"]), "search": search}, indent=2))


if __name__ == "__main__":
    main()
