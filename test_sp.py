#!/usr/bin/env python3
"""Independent self-test for main.py (Shortest Path Blitz).

The expected answers are produced by reference code written separately from
the solver:

* ``reference_answers`` builds a dict-of-lists graph and runs a *full*
  Dijkstra (no early stop, dict distances) from every distinct source.
* ``bellman_ford_answers`` is a brute-force Bellman-Ford relaxation used as a
  second opinion on the small cases.

main.py is executed as a subprocess with explicit argv paths (exactly as the
grader invokes it, except the grader uses the /input,/output convention), and
its file output is compared line by line.  The large cases are also timed
against the hidden tests' wall-time caps.
"""

import heapq
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "main.py")
INF = 1 << 62

FAILURES = []
TIMINGS = []
CASE_NUMBER = 0
CHECKS = 0


# ---------------------------------------------------------------------------
# Reference implementations (deliberately different from main.py)
# ---------------------------------------------------------------------------

def reference_answers(n, edges, queries):
    """Full Dijkstra per source on a dict graph; no early stop, no pair cache."""
    adjacency = {}
    for u, v, w in edges:
        bucket = adjacency.get(u)
        if bucket is None:
            adjacency[u] = [(v, w)]
        else:
            bucket.append((v, w))

    table = {}
    sources = sorted({s for s, t in queries})
    for source in sources:
        dist = {source: 0}
        heap = [(0, source)]
        while heap:
            d, u = heapq.heappop(heap)
            if dist.get(u) != d:
                continue
            for v, w in adjacency.get(u, ()):
                nd = d + w
                old = dist.get(v)
                if old is None or nd < old:
                    dist[v] = nd
                    heapq.heappush(heap, (nd, v))
        for s, t in queries:
            if s == source:
                table[(s, t)] = dist.get(t, -1)
    return table


def bellman_ford_answers(n, edges, queries):
    """Brute force: relax every edge n-1 times from each source."""
    table = {}
    for source in {s for s, t in queries}:
        dist = [INF] * n
        dist[source] = 0
        for _ in range(n - 1):
            changed = False
            for u, v, w in edges:
                du = dist[u]
                if du != INF:
                    nd = du + w
                    if nd < dist[v]:
                        dist[v] = nd
                        changed = True
            if not changed:
                break
        for s, t in queries:
            if s == source:
                table[(s, t)] = -1 if dist[t] == INF else dist[t]
    return table


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def write_case(path, n, edges, queries):
    chunks = ["%d %d %d\n" % (n, len(edges), len(queries))]
    for u, v, w in edges:
        chunks.append("%d %d %d\n" % (u, v, w))
    for s, t in queries:
        chunks.append("%d %d\n" % (s, t))
    with open(path, "w", newline="\n") as handle:
        handle.write("".join(chunks))


def run_solver(in_path, out_path):
    start = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, MAIN, in_path, out_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    elapsed = time.perf_counter() - start
    if proc.returncode != 0:
        raise RuntimeError(
            "main.py exited %d: %s"
            % (proc.returncode, proc.stderr.decode("utf-8", "replace")[:400])
        )
    if proc.stdout.strip():
        raise RuntimeError("main.py wrote to stdout: %r" % proc.stdout[:200])
    return elapsed


def record(name, ok, detail):
    global CHECKS
    CHECKS += 1
    print("[%s] %-38s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAILURES.append(name + ": " + detail)


def check_case(name, n, edges, queries, cap=None, brute=False):
    global CASE_NUMBER
    try:
        expected_map = reference_answers(n, edges, queries)
        if brute:
            other = bellman_ford_answers(n, edges, queries)
            if other != expected_map:
                diff = [k for k in expected_map if expected_map[k] != other.get(k)]
                record(name, False, "references disagree at %r" % (diff[:3],))
                return
        expected = [str(expected_map[(s, t)]) for s, t in queries]

        CASE_NUMBER += 1
        stem = "case%02d" % CASE_NUMBER
        in_path = os.path.join(TMP, stem + ".in")
        out_path = os.path.join(TMP, stem + ".out")
        write_case(in_path, n, edges, queries)
        elapsed = run_solver(in_path, out_path)

        with open(out_path, "r", newline="") as handle:
            text = handle.read()
        actual = text.splitlines()

        detail = "N=%d M=%d Q=%d %.1f ms" % (
            n, len(edges), len(queries), elapsed * 1000.0
        )
        if cap is not None:
            detail += " (cap %.2f s)" % cap
        TIMINGS.append((name, elapsed, cap))

        if actual != expected:
            where = "lengths %d vs %d" % (len(actual), len(expected))
            for i in range(min(len(actual), len(expected))):
                if actual[i] != expected[i]:
                    where = "line %d: got %r expected %r" % (
                        i + 1, actual[i], expected[i]
                    )
                    break
            record(name, False, detail + "; " + where)
            return
        if cap is not None and elapsed > cap:
            record(name, False, detail + "; OVER TIME CAP")
            return
        record(name, True, detail)
    except Exception as exc:  # noqa: BLE001 - self-test must report anything
        record(name, False, "%s: %s" % (type(exc).__name__, exc))


# ---------------------------------------------------------------------------
# Case generators
# ---------------------------------------------------------------------------

WEIGHTS = [0, 0, 0, 1, 2, 3, 5, 7, 10, 99, 1000, 10 ** 9, 10 ** 12]


def random_graph(rng, n, m):
    edges = []
    for _ in range(m):
        edges.append((
            rng.randrange(n),
            rng.randrange(n),
            rng.choice(WEIGHTS),
        ))
    if n >= 2:
        # Guarantee self-loops and parallel edges, with the lightest in odd spots.
        edges.append((0, 0, rng.choice(WEIGHTS)))
        edges.append((0, 1, 7))
        edges.append((0, 1, 0))
        edges.append((0, 1, 11))
    return edges


def random_queries(rng, n, q):
    queries = []
    for _ in range(q):
        roll = rng.random()
        if roll < 0.15:
            v = rng.randrange(n)
            queries.append((v, v))
        elif roll < 0.35 and queries:
            queries.append(rng.choice(queries))
        else:
            queries.append((rng.randrange(n), rng.randrange(n)))
    return queries


def no_edges_case():
    n = 1000
    queries = []
    for i in range(603):
        if i < 190:
            v = (i * 37) % n
            queries.append((v, v))
        else:
            queries.append(((i * 37) % n, (i * 91 + 17) % n))
    return n, [], queries


def small_graphs_case():
    """220 disconnected small graphs, like the hidden small-graphs test."""
    rng = random.Random(20261211)
    edges = []
    queries = []
    sources = []
    node = 0
    for _ in range(220):
        size = rng.randint(2, 60)
        for _ in range(max(1, int(size * 1.75))):
            u = node + rng.randrange(size)
            v = node + rng.randrange(size)
            edges.append((u, v, rng.choice([0, 0, 1, 2, 3, 5, 10, 10 ** 9])))
        for _ in range(2):
            sources.append(node + rng.randrange(size))
        node += size
    n = node
    for i in range(1545):
        if i % 11 == 0:
            v = rng.randrange(n)
            queries.append((v, v))
        else:
            s = sources[i % len(sources)]
            t = rng.randrange(n)
            queries.append((s, t))
    return n, edges, queries


def many_sources_case():
    """150 disconnected components with 291 distinct query sources."""
    rng = random.Random(424242)
    edges = []
    queries = []
    sources = []
    node = 0
    for _ in range(150):
        size = rng.randint(40, 200)
        for _ in range(max(1, int(size * 1.89))):
            u = node + rng.randrange(size)
            v = node + rng.randrange(size)
            edges.append((u, v, rng.choice([0, 1, 2, 5, 9, 100])))
        sources.append(node + rng.randrange(size))
        node += size
    n = node
    # Pad the source list to 291 distinct nodes.
    while len(sources) < 291:
        candidate = rng.randrange(n)
        if candidate not in sources:
            sources.append(candidate)
    for i in range(1054):
        if i % 13 == 0:
            v = sources[i % len(sources)]
            queries.append((v, v))
        else:
            queries.append((sources[i % len(sources)], rng.randrange(n)))
    return n, edges, queries


def repeated_pairs_case():
    rng = random.Random(777)
    n = 7500
    m = 17500
    edges = []
    for i in range(n - 1):
        edges.append((i, i + 1, rng.randrange(0, 1000)))
    while len(edges) < m:
        edges.append((
            rng.randrange(n),
            rng.randrange(n),
            rng.choice([0, 1, 2, 10, 1000, 10 ** 6]),
        ))
    sources = [0, 1, 2, 3, 4, 5]
    pairs = []
    for i in range(25):
        pairs.append((sources[i % 6], (i * 293 + 100) % n))
    queries = [pairs[i % 25] for i in range(50000)]
    return n, edges, queries


def large_random_case():
    """Timing case: N=15000, M=30000, Q=15000 from 2 sources."""
    rng = random.Random(999)
    n = 15000
    m = 30000
    edges = []
    for i in range(n - 1):
        edges.append((i, i + 1, rng.randrange(0, 10 ** 9 + 1)))
    while len(edges) < m:
        edges.append((
            rng.randrange(n),
            rng.randrange(n),
            rng.choice([0, 1, 2, 5, 10, 1000, 10 ** 6, 10 ** 9]),
        ))
    edges = edges[:m]
    queries = []
    for i in range(15000):
        s = 0 if i % 2 == 0 else 1
        t = s if i % 97 == 0 else rng.randrange(n)
        queries.append((s, t))
    return n, edges, queries


def long_chain_case():
    """Timing case: 20000-node chain, weights ~10^11..10^12, answers > 2^53."""
    rng = random.Random(4242)
    n = 20000
    edges = []
    for i in range(n - 1):
        edges.append((i, i + 1, rng.randrange(10 ** 11, 10 ** 12 + 1)))
    for _ in range(2000):
        i = rng.randrange(0, n - 1)
        j = min(n - 1, i + rng.randrange(2, 150))
        edges.append((i, j, (j - i) * 10 ** 12))  # dearer shortcuts
    for _ in range(2000):
        i = rng.randrange(1, n)
        j = max(0, i - rng.randrange(1, 50))
        edges.append((i, j, (i - j) * 10 ** 12))
    queries = []
    for i in range(10001):
        s = (0, 1, 2)[i % 3]
        t = s if i % 101 == 0 else rng.randrange(n)
        queries.append((s, t))
    return n, edges, queries


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    global TMP
    if not os.path.exists(MAIN):
        print("main.py not found next to test_sp.py")
        return 1

    TMP = tempfile.mkdtemp(prefix="sp-selftest-")
    try:
        # Hand-made edge cases.
        hand = [
            ("single node", 1, [], [(0, 0)]),
            ("self-loop s==t", 2, [(0, 0, 7), (0, 1, 3)],
             [(0, 0), (0, 1), (1, 0)]),
            ("one-way edge", 2, [(0, 1, 5)], [(0, 1), (1, 0)]),
            ("parallel lightest first", 2, [(0, 1, 1), (0, 1, 5), (0, 1, 9)],
             [(0, 1)]),
            ("parallel lightest middle", 2, [(0, 1, 9), (0, 1, 1), (0, 1, 5)],
             [(0, 1)]),
            ("parallel lightest last", 2, [(0, 1, 9), (0, 1, 5), (0, 1, 1)],
             [(0, 1)]),
            ("zero edge and zero cycle", 5,
             [(0, 1, 0), (1, 2, 0), (2, 1, 0), (2, 3, 0), (3, 4, 2),
              (0, 4, 7)],
             [(0, 4), (0, 3), (4, 0), (1, 1), (2, 4)]),
            ("longer path lighter", 4,
             [(0, 3, 10), (0, 1, 1), (1, 2, 1), (2, 3, 1)],
             [(0, 3), (0, 1), (1, 3)]),
            ("greedy lightest first misses", 4,
             [(0, 1, 1), (0, 2, 2), (1, 2, 100), (2, 3, 1), (1, 3, 10)],
             [(0, 3), (0, 2), (0, 1)]),
            ("node first reached heavier", 3,
             [(0, 1, 10), (0, 2, 1), (2, 1, 1)],
             [(0, 1), (0, 2)]),
            ("source with no edge out", 4,
             [(1, 2, 4), (2, 3, 1)],
             [(0, 1), (0, 3), (1, 3), (3, 3)]),
            ("target from three sources", 5,
             [(0, 3, 4), (1, 3, 2), (2, 3, 9), (0, 1, 1), (1, 2, 1)],
             [(0, 3), (1, 3), (2, 3)]),
            ("chain against id order", 6,
             [(5, 4, 1), (4, 3, 1), (3, 2, 1), (2, 1, 1), (1, 0, 1)],
             [(5, 0), (0, 5), (5, 5), (2, 4)]),
            ("unreachable pairs", 4,
             [(0, 1, 3), (2, 3, 4)],
             [(0, 1), (0, 3), (2, 3), (3, 2), (1, 0)]),
            ("zero parallel beats positive", 3,
             [(0, 1, 5), (0, 1, 0), (1, 2, 0), (0, 2, 10)],
             [(0, 2), (0, 1), (2, 0)]),
        ]
        # Answers larger than 2^53: twelve 10^12 edges.
        hand_edges = [(i, i + 1, 10 ** 12) for i in range(12)]
        hand.append(("answers past 2^53", 13, hand_edges,
                     [(0, 12), (12, 0), (0, 0), (3, 9)]))

        for name, n, edges, queries in hand:
            check_case(name, n, edges, queries, brute=True)

        # Random sparse graphs, including zero weights, self-loops, parallel
        # edges, unreachable pairs and repeated pairs.
        for seed in range(8):
            rng = random.Random(seed * 101 + 7)
            n = rng.randint(2, 40)
            m = rng.randint(0, min(4 * n, 130))
            edges = random_graph(rng, n, m)
            queries = random_queries(rng, n, rng.randint(6, 45))
            check_case("random sparse #%d" % seed, n, edges, queries, brute=True)

        # Hidden-test-shaped cases.
        n, edges, queries = no_edges_case()
        check_case("no edges (M=0)", n, edges, queries, cap=0.6)

        n, edges, queries = small_graphs_case()
        check_case("small graphs (220 comps)", n, edges, queries, cap=1.2)

        n, edges, queries = many_sources_case()
        check_case("many sources (291)", n, edges, queries, cap=1.65)

        n, edges, queries = repeated_pairs_case()
        check_case("repeated pairs (50k queries)", n, edges, queries, cap=1.65)

        n, edges, queries = large_random_case()
        check_case("large random timing", n, edges, queries, cap=1.65)

        n, edges, queries = long_chain_case()
        # Confirm the chain really produces answers past 2^53.
        chain_ref = reference_answers(n, edges, queries)
        biggest = max(chain_ref.values())
        check_case("20k chain timing", n, edges, queries, cap=1.65)
        if biggest <= 2 ** 53:
            record("chain answers exceed 2^53", False,
                   "largest answer is only %d" % biggest)
        else:
            record("chain answers exceed 2^53", True,
                   "largest answer %d (> 2^53)" % biggest)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)

    print()
    print("Timings:")
    for name, elapsed, cap in TIMINGS:
        cap_text = "%.2f s cap" % cap if cap is not None else "no cap"
        print("  %-38s %8.1f ms  (%s)" % (name, elapsed * 1000.0, cap_text))

    print()
    if FAILURES:
        print("FAILED: %d problem(s)" % len(FAILURES))
        for failure in FAILURES:
            print("  - " + failure)
        return 1
    print("ALL TESTS PASSED (%d checks, %d timed cases)"
          % (CHECKS, len(TIMINGS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
