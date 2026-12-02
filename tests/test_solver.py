"""Focused invariants for the evolutionary solver and explicit-road replay."""

import json
import random
from pathlib import Path
import unittest

from data.benchmarks_v2.benchmark import evaluate
from solver import (Graph, crossover, legal, mutate, optimize, seed_from_greedy,
                    solve, validate_solution)

CASES = Path(__file__).resolve().parents[1] / "data" / "benchmarks_v2" / "cases"


def load(name):
    return json.loads((CASES / f"{name}.json").read_text())


class SolverTests(unittest.TestCase):
    def test_dijkstra_metrics_and_closure(self):
        case = {"period": "morning", "edges": [
            {"id": "direct", "from": "A", "to": "C", "distance_km": 1,
             "travel_minutes": {"morning": 10}},
            {"id": "ab", "from": "A", "to": "B", "distance_km": 2,
             "travel_minutes": {"morning": 1}},
            {"id": "bc", "from": "B", "to": "C", "distance_km": 2,
             "travel_minutes": {"morning": 1}},
        ]}
        self.assertEqual(Graph(case, "distance").path("A", "C")[0], ("direct",))
        graph = Graph(case, "time")
        self.assertEqual(graph.path("A", "C")[0], ("ab", "bc"))
        self.assertEqual(graph.path("A", "C", frozenset({"direct", "bc"})), None)

    def test_mixed_services_and_capacity(self):
        jobs = [("a", "x", 6), ("b", "y", 4)]
        self.assertTrue(legal([[1, 2, -1, -2]], jobs, [10]))
        self.assertFalse(legal([[1, 2, 1, -1, -2]], jobs, [10]))
        self.assertFalse(legal([[1, 2, -1, -2]], jobs, [9]))
        self.assertFalse(legal([[-1, 1, 2, -2]], jobs, [10]))

    def test_operators_preserve_services_and_loads(self):
        case = load("medium_daytime_s11")
        jobs, routes = seed_from_greedy(case)
        capacities = [truck["capacity"] for truck in case["trucks"]]
        rng = random.Random(7)
        other = routes
        for _ in range(200):
            other = mutate(other, jobs, capacities, rng)
            self.assertTrue(legal(other, jobs, capacities))
            child = crossover(routes, other, jobs, capacities, rng)
            if child is not None:
                self.assertTrue(legal(child, jobs, capacities))

    def test_closure_keeps_traversed_edge_and_replans_at_junction(self):
        case = load("edge_closure_detour")
        solution, log, result, _ = solve(case, seconds=0.1)
        self.assertTrue(result["complete"])
        self.assertTrue(log["reroutes"])
        self.assertEqual(log["reroutes"][0]["node_id"], "X")
        self.assertEqual(log["reroutes"][0]["new_edge_ids"], ["X_C", "C_D"])
        self.assertEqual(result["routes"][0]["visits"][0]["load_after"], 6)
        self.assertEqual(validate_solution(case, solution),
                         (result["distance_km"], result["makespan_minutes"]))

    def test_independent_validator_rejects_closed_road(self):
        case = load("edge_closure_detour")
        solution, _, _, _ = solve(case, seconds=0)
        solution["routes"][0]["stops"][1]["edge_ids"] = ["A_X", "X_D"]
        with self.assertRaises(ValueError):
            validate_solution(case, solution)

    def test_dynamic_ga_preserves_executed_prefixes(self):
        case = load("easy_daytime_s38")
        options = dict(seconds=10, generations=100, evaluation_limit=100, seed=0)
        static = solve(case, dynamic_ga=False, **options)
        dynamic = solve(case, dynamic_ga=True, **options)
        self.assertGreater(dynamic[3]["dynamic_reoptimizations"], 0)
        event_time = case["events"][0]["at_minute"]
        for truck in case["trucks"]:
            tid = truck["id"]
            before = next(r for r in static[0]["routes"] if r["truck_id"] == tid)
            after = next(r for r in dynamic[0]["routes"] if r["truck_id"] == tid)
            visits = next(r for r in static[2]["routes"] if r["truck_id"] == tid)["visits"]
            frozen = min(len(before["stops"]),
                         sum(v["at_minute"] <= event_time + 1e-9 for v in visits) + 1)
            self.assertEqual(before["stops"][:frozen], after["stops"][:frozen])
        self.assertTrue(dynamic[2]["complete"])

    def test_future_closures_do_not_change_initial_ga_plan(self):
        case = load("edge_closure_detour")
        jobs, routes = seed_from_greedy(case)
        no_events = dict(case, events=[])
        options = dict(seconds=10, generations=10000, population_size=8,
                       evaluation_limit=30)
        first, _ = optimize(case, jobs, routes, rng=random.Random(3), **options)
        second, _ = optimize(no_events, jobs, routes, rng=random.Random(3), **options)
        self.assertEqual(first, second)

    def test_determinism_and_official_metrics(self):
        case = load("easy_daytime_s11")
        first = solve(case, seconds=1, generations=25, seed=17)
        second = solve(case, seconds=1, generations=25, seed=17)
        self.assertEqual(first[0], second[0])
        self.assertEqual(first[2]["distance_km"], evaluate(case, first[0])["distance_km"])


if __name__ == "__main__":
    unittest.main()
