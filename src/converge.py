#!/usr/bin/env python3
"""Do independent methods converge on the SAME graphs at a CRITICAL order?

At the critical order the set of (k,k,n) graphs is small and (believed) complete,
so every method should rediscover the same canonical graphs -- this is exactly the
phenomenon McKay describes for the 656 graphs of (5,5,42), shown here on the small
analogs (4,4,17) [unique] and (4,4,16) [two graphs].

  python3 converge.py N K reference.g6
"""
import sys, itertools, subprocess, random
import networkx as nx
import pysat.solvers as PS

random.seed(12345)


def canon(g6_lines):
    inp = "\n".join(g6_lines) + "\n"
    out = subprocess.run(["labelg", "-q"], input=inp, capture_output=True, text=True)
    return set(l.strip() for l in out.stdout.splitlines() if l.strip())


def pid_(n):
    d = {}; v = 1
    for i in range(n):
        for j in range(i + 1, n):
            d[(i, j)] = v; v += 1
    return d


def circulant_set(n, k):
    cs = subprocess.run(["./src/circulant", str(n), str(k), "12"],
                        capture_output=True, text=True).stdout
    g6 = subprocess.run(["python3", "src/rtools.py", "gen-circulant", str(n)],
                        input=cs, capture_output=True, text=True).stdout
    return canon([l for l in g6.splitlines() if l.strip()])


def localsearch_set(n, k, seeds=range(1, 13), iters=40_000_000):
    gs = []
    for s in seeds:
        r = subprocess.run(["./src/localsearch", str(n), str(k), str(s), str(iters)],
                           capture_output=True, text=True)
        gs += [l.strip() for l in r.stdout.splitlines() if l.strip()]
    return canon(gs)


def sat_set(n, k, solvers=("Cadical195", "Glucose42", "Minisat22", "MapleCM"), cap=50):
    found = []
    pid = pid_(n)
    base = []
    for S in itertools.combinations(range(n), k):
        ps = [pid[(a, b)] for a, b in itertools.combinations(S, 2)]
        base.append([-p for p in ps]); base.append(ps[:])
    for name in solvers:
        s = getattr(PS, name)()
        for cl in base:
            s.add_clause(cl)
        runs = 0
        while s.solve() and runs < cap:
            model = {x for x in s.get_model() if x > 0}
            G = nx.Graph(); G.add_nodes_from(range(n))
            for (i, j), v in pid.items():
                if v in model:
                    G.add_edge(i, j)
            found.append(nx.to_graph6_bytes(G, header=False).decode().strip())
            for _ in range(120):                          # drain this isomorph class
                perm = list(range(n)); random.shuffle(perm)
                H = nx.relabel_nodes(G, {i: perm[i] for i in range(n)})
                s.add_clause([(-v if H.has_edge(i, j) else v) for (i, j), v in pid.items()])
            runs += 1
        s.delete()
    return canon(found)


def main():
    n, k, ref = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    refset = canon([l.strip() for l in open(ref) if l.strip()])
    print(f"=== convergence test at the critical order ({k},{k},{n}) ===")
    print(f"reference set (McKay): {len(refset)} graph(s) up to isomorphism\n")
    methods = {
        "circulant (algebraic)": circulant_set(n, k),
        "local search (Exoo)":   localsearch_set(n, k),
        "SAT solvers":           sat_set(n, k),
    }
    print(f"{'method':<24}{'#found':>8}{'subset of ref?':>16}{'recovered':>12}")
    for name, s in methods.items():
        print(f"{name:<24}{len(s):>8}{str(s <= refset):>16}{f'{len(s & refset)}/{len(refset)}':>12}")
    union = set().union(*methods.values())
    print(f"\nunion of all methods recovers {len(union & refset)}/{len(refset)} of the reference graphs;"
          f" all inside reference: {union <= refset}")


if __name__ == "__main__":
    main()
