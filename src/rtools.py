#!/usr/bin/env python3
"""Helpers tying the C search to networkx + nauty.

Subcommands:
  gen-circulant N        read connection sets (one per line: differences) from
                         stdin, emit one graph6 line per circulant graph on Z_N.
  analyze K < g6         print structural facts (regularity, #cyclic, automorphisms)
"""
import sys
import networkx as nx


def circulant_g6(n, diffs):
    g = nx.circulant_graph(n, list(diffs))
    return nx.to_graph6_bytes(g, header=False).decode().strip()


def gen_circulant():
    n = int(sys.argv[2])
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        diffs = [int(x) for x in line.split()]
        print(circulant_g6(n, diffs))


def analyze():
    k = int(sys.argv[2])
    regs = 0
    degs = {}
    n_total = 0
    for line in sys.stdin:
        line = line.strip()
        if not line or line.startswith(">"):
            continue
        g = nx.from_graph6_bytes(line.encode())
        n_total += 1
        ds = sorted(d for _, d in g.degree())
        degs.setdefault(ds[0] if ds[0] == ds[-1] else -1, 0)
        if ds[0] == ds[-1]:
            regs += 1
            degs[ds[0]] = degs.get(ds[0], 0) + 1
    print(f"graphs={n_total} regular={regs}")
    print("regular-degree histogram:", dict(sorted((k, v) for k, v in degs.items() if k >= 0)))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen-circulant":
        gen_circulant()
    elif cmd == "analyze":
        analyze()
    else:
        sys.exit("unknown subcommand: " + cmd)
