#!/usr/bin/env python3
"""Shortest Path Blitz solver.

Reads one case from a file (``/input/<id>.in`` by convention, or an explicit
path given as argv[1]) and writes one answer per query to an output file
(``/output/<id>.out`` by convention, or argv[2]).

Algorithm: group queries by distinct source, run one Dijkstra from each source
and stop as soon as every target asked from that source is settled.  Repeated
(s, t) pairs are deduplicated and cached by pair.  All arithmetic is done with
Python's exact integers.
"""

import heapq
import os
import sys


def _resolve_paths(argv):
    """Return (input_path, output_path) from argv or the /input,/output convention."""
    if len(argv) >= 3:
        return argv[1], argv[2]

    in_dir = "/input"
    out_dir = "/output"
    try:
        names = os.listdir(in_dir)
    except OSError:
        sys.stderr.write("usage: main.py <input_path> <output_path>\n")
        raise SystemExit(2)

    candidates = [name for name in names if name.endswith(".in")]
    if not candidates:
        candidates = names
    if not candidates:
        sys.stderr.write("no input file found in /input\n")
        raise SystemExit(2)

    name = candidates[0]
    in_path = os.path.join(in_dir, name)
    stem = name[:-3] if name.endswith(".in") else name
    out_path = os.path.join(out_dir, stem + ".out")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        pass
    return in_path, out_path


def _write_output(out_path, lines):
    body = "\n".join(lines)
    if body:
        body += "\n"
    with open(out_path, "w") as handle:
        handle.write(body)


def solve(in_path, out_path):
    with open(in_path, "rb") as handle:
        data = handle.read()
    values = list(map(int, data.split()))
    if not values:
        _write_output(out_path, [])
        return

    n, m, q = values[0], values[1], values[2]
    pos = 3

    # No edges: every answer is trivial, so avoid building any graph structure.
    if m == 0:
        lines = []
        append = lines.append
        for _ in range(q):
            s = values[pos]
            t = values[pos + 1]
            pos += 2
            append("0" if s == t else "-1")
        _write_output(out_path, lines)
        return

    # Adjacency list: adj[u] is a list of (v, weight) tuples.
    adj = [[] for _ in range(n)]
    for _ in range(m):
        u = values[pos]
        v = values[pos + 1]
        w = values[pos + 2]
        pos += 3
        adj[u].append((v, w))

    # Deduplicate query pairs so repeated (s, t) pairs cost one answer slot.
    pair_index = {}
    pairs = []
    query_pair = [0] * q
    for i in range(q):
        s = values[pos]
        t = values[pos + 1]
        pos += 2
        key = s * n + t
        pi = pair_index.get(key)
        if pi is None:
            pi = len(pairs)
            pair_index[key] = pi
            pairs.append((s, t))
        query_pair[i] = pi

    npairs = len(pairs)
    answers = [None] * npairs

    # Group the non-trivial pairs by source: source -> {target: pair index}.
    by_source = {}
    for pi in range(npairs):
        s, t = pairs[pi]
        if s == t:
            answers[pi] = 0
            continue
        targets = by_source.get(s)
        if targets is None:
            targets = {}
            by_source[s] = targets
        targets[t] = pi

    if by_source:
        INF = 1 << 62  # far above the largest possible path weight (~2.5e16)
        dist = [INF] * n
        heappush = heapq.heappush
        heappop = heapq.heappop

        for source, targets in by_source.items():
            # Reset only the nodes this search touched, so a source costs
            # O(reach) instead of O(N) even when there are many sources.
            touched = []
            dist[source] = 0
            touched.append(source)
            heap = [(0, source)]
            while heap:
                d, u = heappop(heap)
                if d != dist[u]:
                    continue
                pi = targets.pop(u, None)
                if pi is not None:
                    answers[pi] = d
                    if not targets:
                        break
                du = d
                for v, w in adj[u]:
                    nd = du + w
                    dv = dist[v]
                    if nd < dv:
                        if dv == INF:
                            touched.append(v)
                        dist[v] = nd
                        heappush(heap, (nd, v))
            # Targets never settled are unreachable from this source.
            if targets:
                for pi in targets.values():
                    answers[pi] = -1
            for v in touched:
                dist[v] = INF

    _write_output(out_path, [str(answers[pi]) for pi in query_pair])


def main(argv):
    in_path, out_path = _resolve_paths(argv)
    solve(in_path, out_path)


if __name__ == "__main__":
    main(sys.argv)
