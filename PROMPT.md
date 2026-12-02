# Scooter Rebalancing — Evolutionary Optimization

## Role

Act as a Principal Software Engineer and AI Algorithm Engineer specializing in evolutionary computation, combinatorial optimization, graph algorithms and vehicle routing.

We are developing a solution for the Innopolis University Introduction to AI hackathon: Smart Rebalancing and Routing of Shared Scooters.

Our goal is to achieve the strongest possible benchmark results while maintaining exceptionally readable, simple and mathematically correct code.

Aim for competitive state-of-the-art solution quality. Prove improvements through experiments rather than unsupported claims.

Core philosophy:

**Sophisticated algorithms. Simple code. Maximum results. Minimum unnecessary complexity.**

## 1. Repository exploration

The repository already contains an unknown benchmark and visualizer. Their formats, interfaces and implementation are not known in advance.

First, inspect:

- Repository structure and documentation.
- Official task requirements.
- Benchmark, datasets and scoring function.
- Visualizer and integration contracts.
- Existing code, tests and dependencies.
- Available course materials and permitted algorithms.

Determine the exact input/output contracts, optimization objectives, execution model and constraints.

Reuse existing infrastructure. Do not invent a new benchmark format, frontend, simulator or architecture unless genuinely necessary.

Do not modify the official evaluator or benchmark to improve results.

Do not ask questions that can be answered by inspecting the repository.

After inspection, briefly state the implementation strategy and immediately proceed with development.

## 2. Problem

Develop an intelligent system that redistributes shared scooters between city zones using multiple vans.

Official constraints:

- 150–200 scooters.
- 2–5 vans.
- Capacity of each van: 10 scooters.
- Initially empty vans.
- City represented as a weighted graph.
- Edge weights represent travel time.
- Physical distance must be tracked separately.
- Traffic varies throughout the day.
- Roads may become blocked during execution.
- Rebalancing must finish before the next time slot.
- All imbalances must be resolved whenever feasible.
- Total fleet distance must be minimized.

Time slots:

- Morning: 07:00–10:00.
- Daytime: 10:00–17:00.
- Evening: 17:00–22:00.
- Night: 22:00–07:00.

Required outputs:

- Allocation Plan.
- Route Sheet for each van.
- Makespan.
- Total Distance.
- Working dynamic road-blocking simulation.
- Benchmark results.

Follow the actual official benchmark semantics whenever they provide more precise definitions.

Do not implement unrelated functionality.

## 3. Mandatory AI foundation

The primary decision-making algorithm must be an evolutionary/genetic algorithm, preferably a Memetic Genetic Algorithm.

The solution must visibly and genuinely use algorithms studied in Introduction to AI.

Use:

- Genetic Algorithm as the main optimizer.
- Greedy Search for initial population construction.
- Dijkstra / Uniform Cost Search for graph pathfinding.
- Hill Climbing for limited local improvement.
- Evolutionary warm starts for dynamic replanning.

Confirm compatibility with available course materials. Keep methods outside the course limited and supplementary.

Do not use a genetic algorithm merely as a decorative wrapper around an unrelated solver.

Do not replace the core evolutionary algorithm with OR-Tools, CP-SAT, a black-box optimizer or an LLM.

Neural networks and reinforcement learning are unnecessary unless the actual task provides a compelling reason to use them.

## 4. Solution representation

Model the problem as a dynamic multi-vehicle, one-commodity rebalancing problem with split loads and capacity constraints.

Each individual represents a complete fleet solution.

Prefer a compact representation:

A list of routes, one per van.

Each route is a sequence of service stops containing a node ID and signed scooter quantity.

Example:

Van 1: [(A, +6), (B, +4), (C, -3), (D, +3), (E, -10)]

Load: 0 → 6 → 10 → 7 → 10 → 0.

Support:

- Multiple pickups before delivery.
- Multiple deliveries.
- Partial loading and unloading.
- Repeated visits.
- Split quantities.
- Different vehicle starting locations.
- Multiple transportation cycles.

Do not artificially fix source-destination pairs or require vans to unload completely before collecting more scooters.

Scooters are interchangeable unless the official benchmark states otherwise.

Separate service stops from transit nodes.

If direct route encoding creates excessively complex genetic operators, consider an indirect chromosome with a deterministic capacity-aware decoder. Select the simplest representation that produces strong results.

## 5. Genetic algorithm

Implement a compact, effective evolutionary optimization pipeline.

### Initialization

Generate a diverse initial population using randomized greedy construction.

Include strong deterministic greedy solutions alongside randomized alternatives.

Avoid wasting computation on completely random infeasible routes.

### Fitness

Use the official scoring function.

If none exists, use lexicographic comparison:

Fitness = (remaining_deficit, deadline_violation, total_distance, makespan).

Physical constraints are mandatory.

Feasible, complete and on-time solutions must be preferred over invalid solutions.

Do not use arbitrary penalty coefficients without justification.

### Selection

Prefer tournament selection.

Keep selection pressure reasonable to preserve diversity.

### Crossover

Use route-aware crossover or another representation-compatible operator.

Preserve useful route fragments from parents.

Handle duplicated and missing service quantities.

Do not assume standard permutation crossover works directly for split-load routes with repeated nodes.

### Mutation

Start with a small number of useful operators:

- Relocate a stop or compatible block.
- Swap stops.
- Reorder route fragments.
- Transfer service quantities between vehicles.
- Split or merge service visits.

Add operators only if they improve benchmark results.

### Repair

Repair offspring to ensure:

- Capacity is respected at every stop.
- No negative vehicle loads.
- No duplicated scooter quantities.
- No pickup beyond available surplus.
- No delivery beyond required demand.
- All required quantities are preserved.
- Unreachable stops are handled correctly.

If repair fails, reject the offspring or explicitly classify it as infeasible. Never silently accept an invalid route.

### Elitism

Always preserve the best feasible individual.

Maintain sufficient diversity to avoid premature convergence.

### Memetic improvement

Apply a small, bounded Hill Climbing procedure to promising offspring or elite individuals.

Use capacity-aware local search.

Keep this supplementary to the genetic algorithm.

### Termination

Support:

- Fixed computational time budget.
- Generation or evaluation limit.
- Early stopping.
- Fixed random seed.

Return the best feasible solution found, not merely the last individual.

Start with reasonable population and mutation parameters. Tune them using actual benchmark results, not guesswork.

Do not implement unnecessary evolutionary mechanisms.

## 6. Graph optimization

Use Dijkstra / Uniform Cost Search as the default pathfinding algorithm.

Distinguish:

- Travel time.
- Physical distance.
- Road availability.

Cache or precompute shortest paths between relevant service nodes when appropriate.

Invalidate affected caches when graph weights or road availability change.

Account for both physical distance and travel time when selecting routes.

The shortest-distance path is not necessarily the fastest path.

Use departure-time-aware evaluation if required by the benchmark.

Consider alternative algorithms only when they demonstrate a measurable improvement.

## 7. Dynamic replanning

When roads become blocked or traffic changes:

1. Preserve all executed actions.
2. Preserve actual vehicle positions and loads.
3. Preserve actual zone inventories.
4. Update the graph.
5. Immediately repair affected paths.
6. Recalculate remaining travel costs.
7. If useful, run a short evolutionary reoptimization of remaining routes.

Use existing solutions as warm starts.

Freeze executed route prefixes.

Optimize only the remaining future decisions.

Allow redistribution of future service quantities between vans.

Do not teleport vehicles, duplicate scooters, erase completed actions or reset simulation state.

Follow the official simulator's rules for vehicles already traveling along blocked edges.

Do not exploit knowledge of future events unavailable to the solver.

Prioritize low replanning latency while maintaining solution quality.

## 8. Validation

Create a simple independent solution validator.

Verify:

- Scooter conservation.
- Nonnegative zone inventories.
- Vehicle load between zero and capacity after every stop.
- Correct pickup and delivery quantities.
- No duplicated operations.
- Valid graph paths.
- Road availability.
- Time consistency.
- Deadline compliance.
- Final zone balances.

Core invariant:

Scooters in zones + scooters inside vehicles = total scooters.

Validate global fleet behavior, not just individual routes.

Return explicit failure or partial-result status when full feasibility cannot be achieved.

Never claim that a heuristic proves infeasibility or global optimality.

## 9. Benchmark-driven development

Use the provided benchmark as the primary evaluation mechanism.

First create a simple correct greedy baseline.

Then implement the genetic algorithm and measure its improvement.

Compare:

- Greedy baseline.
- Genetic Algorithm.
- Genetic Algorithm + Hill Climbing.
- Dynamic replanning with and without evolutionary reoptimization.

Measure:

- Feasibility.
- Remaining imbalance.
- Total distance.
- Makespan.
- Deadline compliance.
- Computation time.
- Replanning latency.

Use multiple random seeds where appropriate.

Compare algorithms under equivalent computational budgets.

If permitted, use exact solutions for small instances or valid mathematical lower bounds to assess solution quality.

Keep improvements only when they demonstrate practical value.

Do not overfit to the official benchmark.

Never fabricate benchmark results.

## 10. Visualization

Integrate with the provided visualizer.

Respect existing interfaces and data formats.

Do not build another frontend.

Keep solver logic independent of presentation.

The visualizer must show actual routes, vehicle states, loads and dynamic replanning.

Make only minimal necessary changes to the integration layer.

## 11. Engineering standards

Readability is a critical requirement.

Follow KISS, YAGNI and pragmatic separation of concerns.

Prefer:

- Clear names.
- Straightforward functions.
- Simple lists, dictionaries and small data models.
- Explicit control flow.
- Minimal dependencies.
- Type hints where useful.
- Consistent formatting.
- Comments explaining mathematical reasoning and non-obvious decisions.

Avoid:

- Unnecessary classes.
- Abstract interfaces for single implementations.
- Factories, managers and wrappers without purpose.
- Deep inheritance.
- Design patterns for their own sake.
- Excessive modularization.
- Premature optimization.
- Clever one-liners.
- Unnecessary decorators and metaprogramming.
- Generic frameworks.
- Microservices, databases and new infrastructure.

Do not introduce an abstraction unless it clearly simplifies existing code.

Do not split simple logic across multiple files merely to appear professional.

Do not sacrifice correctness for shorter code.

Reuse the project's existing language and conventions.

Use English identifiers and comments. Communicate with the team in Russian.

## 12. Performance

Measure before optimizing.

Focus on likely bottlenecks:

- Repeated shortest-path calculations.
- Population evaluation.
- Route feasibility checks.
- Excessive copying.
- Repair operations.
- Replanning.

Use caching, incremental evaluation and candidate pruning only when justified.

Keep expensive local search bounded.

Do not sacrifice readability for negligible performance improvements.

The solver should produce a feasible solution quickly and improve it with additional computation.

## 13. Testing

Write focused tests covering:

- Shortest paths and traffic.
- Blocked roads and disconnected graphs.
- Multiple pickups and deliveries.
- Split loads.
- Capacity violations.
- Global scooter conservation.
- Genetic crossover and mutation.
- Offspring repair.
- Elitism.
- Deterministic runs.
- Replanning with loaded vehicles.
- Preservation of executed actions.
- Correct benchmark metrics.

Test actual behavior and invariants.

Use randomized tests where they efficiently uncover evolutionary operator bugs.

Do not generate dozens of redundant tests.

Run relevant tests after changes.

## 14. Token and context budget — critical

Work efficiently within a limited LLM context and token budget.

The priority is finishing the working solution, not producing long explanations.

Rules:

- Do not repeatedly read unchanged files.
- Inspect relevant files rather than dumping the entire repository into context.
- Prefer targeted searches and narrow file reads.
- Do not print entire files after editing them.
- Make direct file changes using available tools.
- Prefer small patches over unnecessary rewrites.
- Do not repeat the task description.
- Do not repeat already established architecture decisions.
- Avoid lengthy planning and speculative discussions.
- Keep intermediate explanations concise.
- Do not produce large documentation before the implementation works.
- Limit benchmark output to summaries and relevant failures.
- Do not repeatedly run expensive benchmarks after trivial changes.
- Avoid parallel agents unless their benefit justifies the additional token consumption.

Maintain a compact `PROGRESS.md` or equivalent existing project document.

It should contain only:

- Current implementation status.
- Important architectural decisions.
- Interfaces and benchmark commands.
- Actual benchmark results.
- Known issues.
- Next concrete steps.

Update it after meaningful milestones, not after every minor edit.

This document should enable continuation in a fresh context without rereading the entire conversation.

If the remaining context budget becomes limited, prioritize working core functionality, tests and a concise handoff.

Never leave the project in an unnecessarily broken intermediate state.

## 15. Execution order

Follow this order:

1. Inspect existing benchmark and visualizer.
2. Establish precise problem constraints and interfaces.
3. Implement a correct minimal baseline.
4. Implement pathfinding and feasibility validation.
5. Implement the Genetic Algorithm.
6. Integrate dynamic replanning.
7. Integrate with the provided visualizer.
8. Run the official benchmark.
9. Add bounded local search and other measured improvements.
10. Remove unnecessary code and abstractions.
11. Run final tests and benchmark.
12. Produce concise documentation and actual results.

Do not start advanced optimizations before the mandatory functionality works.

Do not stop after planning.

Implement, test, measure and improve.

## 16. Definition of done

The project must:

- Run with the official benchmark.
- Work with the provided visualizer.
- Use Genetic Algorithm as its central AI algorithm.
- Correctly handle combined pickups and deliveries.
- Respect all physical constraints.
- Minimize total distance while meeting demand and deadlines.
- Dynamically replan after road closures.
- Preserve actual vehicle and scooter states.
- Produce all mandatory outputs.
- Pass correctness tests.
- Produce reproducible benchmark results.
- Remain simple and readable.
- Be explainable by students during the defense.

After each major milestone, provide only a concise summary:

- Implemented.
- Tested.
- Measured results.
- Remaining issues.
- Next action.

Do not claim success without execution and verification.

The strongest solution is not the one with the most algorithms or the most code. It is the one with the best verified results under the actual constraints.

Start by inspecting the repository. Then implement the solution.