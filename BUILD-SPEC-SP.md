# BUILD SPEC — Shortest Path Blitz (u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

Free entry (entry_fee=null, verified 2026-12-11). Prize pool $2 ($1.30/$0.40/$0.30). Deadline 2026-12-12T23:00Z (Beijing 12-13 07:00). opensAt 2026-12-09T07:27Z — repo/session created 2026-12-11 are after open. Harness program/v1, Python 3.13, stdlib only.

## Task (from official rules, saved in sp-rules.txt)
- Program is `main.py` at repo root, run by Python 3.13, stdlib only, no network, 1 CPU, 1024 MB.
- **File I/O, NOT stdin/stdout**: for each test it reads the only file in `/input/` (`/input/<id>.in`) and writes answers to `/output/<id>.out`. For local testing, main.py must accept optional argv: `python3 main.py <input_path> <output_path>`; with no argv it uses the /input + /output convention (find the single .in file in /input).
- Input format: first line `N M Q`; then M lines `u v w` (directed edge u->v weight w); then Q lines `s t` (query). Nodes 0..N-1. Bounds: N ≤ 25,000; M ≤ 60,000; Q ≤ 50,000; 0 ≤ w ≤ 10^12 (zero weights and zero cycles allowed; self-loops and parallel edges allowed). Answers can exceed 2^53 (up to ~10^16) — exact Python ints, never floats.
- Output: Q lines, one per query in input order: exact min total weight from s to t, or -1 if unreachable. s == t answers 0. Repeated query pairs must be answered consistently (cache them).
- Scoring: must pass ALL hidden tests exactly; among those, least CPU time wins. Time caps per test: 1.65s on eight tests, 1.2s on the small-graphs test, 0.6s on the no-edges test (wall time including Python startup). Repo ≤ 1 MiB.

## Performance requirements
- Parse fast: read whole file, `map(int, data.split())` or numpy-free equivalent.
- Group queries by distinct source; run Dijkstra (binary heap, heapq) once per distinct source, STOP as soon as all that source's targets are settled. Cache answers per (s,t) pair.
- Total "reach" over sources ≤ 160,000, so per-source early-stopped Dijkstra is the right shape. Avoid O(N) fresh-list allocation per source where a large N with many sources would hurt; the many-sources test has 291 sources over small components — a plain dist list per source is acceptable there, but prefer timestamp/visited-list reset technique if simple.
- Handle M=0 fast (all answers -1 except s==t -> 0) without building heavy structures.
- Micro-optimise the Dijkstra inner loop (local variable binding, adjacency as parallel lists or list of (to,w) tuples, heapq local refs).

## Deliverables (in shortest-path-repo/)
1. `main.py` — the solver.
2. `test_sp.py` — self-test: generates cases (random sparse graphs incl. zero weights, self-loops, parallel edges, unreachable pairs, s==t, M=0, a 20k chain with weights ~10^12, repeated pairs), computes expected answers with an independent brute-force/reference Dijkstra written differently in the test file, runs main.py as a subprocess with argv paths, compares outputs exactly, and times a large case (N=15000, M=30000, Q=15000 from 2 sources; and N=20000 chain) printing wall time.
3. `README.md` — one short paragraph: what it does, how it works, how to run.

Self-test must pass fully before finishing. Do not use anything outside the Python standard library. Python version available locally is 3.12 — write code compatible with both 3.12 and 3.13.
