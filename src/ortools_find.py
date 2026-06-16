#!/usr/bin/env python3
"""Find a (K,K,N) Ramsey graph with OR-Tools CP-SAT (multi-core portfolio).

Modes (5th arg):
  boost  (default) sound degree bounds [N-25,24] + degree-sort symmetry breaking
  plain            direct encoding only (apples-to-apples with a raw SAT solver)
  inv [F]          additionally assume an involution automorphism with F fixed
                   points (default 0 = fixed-point-free): forces e_ij = e_{si,sj},
                   which roughly HALVES the independent edge variables.

  python3 src/ortools_find.py N K [workers] [seconds] [mode] [F]
"""
import sys, time, math, itertools
from ortools.sat.python import cp_model


def main():
    n = int(sys.argv[1]); k = int(sys.argv[2])
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    secs = float(sys.argv[4]) if len(sys.argv) > 4 else 300.0
    mode = sys.argv[5] if len(sys.argv) > 5 else "boost"
    fixed = int(sys.argv[6]) if len(sys.argv) > 6 else 0

    t0 = time.time()
    model = cp_model.CpModel()
    e = {(i, j): model.NewBoolVar(f"e_{i}_{j}")
         for i in range(n) for j in range(i + 1, n)}
    def lit(a, b):
        return e[(a, b)] if a < b else e[(b, a)]

    for S in itertools.combinations(range(n), k):
        ls = [lit(a, b) for a, b in itertools.combinations(S, 2)]
        model.AddBoolOr([x.Not() for x in ls])      # forbid a monochromatic clique
        model.AddBoolOr(ls)                          # forbid a monochromatic independent set

    extra = ""
    if mode != "plain" and k == 5:
        lo, hi = max(0, n - 25), min(n - 1, 24)
        deg = []
        for i in range(n):
            di = model.NewIntVar(lo, hi, f"d_{i}")
            model.Add(di == sum(lit(i, j) for j in range(n) if j != i))
            deg.append(di)
        extra += f" + degree bounds [{lo},{hi}]"
        if mode == "boost":
            for i in range(n - 1):
                model.Add(deg[i] <= deg[i + 1])      # WLOG sort vertices by degree
            extra += " + degree-sort SB"

    if mode == "inv":
        m = n - fixed
        assert m % 2 == 0, "n - fixed must be even"
        sigma = list(range(n))
        for a in range(0, m, 2):
            sigma[a], sigma[a + 1] = a + 1, a       # transpositions on [0,m); fixed on [m,n)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = sigma[i], sigma[j]
                if frozenset((a, b)) != frozenset((i, j)):
                    model.Add(lit(i, j) == lit(a, b))
        fixed_pairs = fixed * (fixed - 1) // 2 + m // 2
        norb = fixed_pairs + (n * (n - 1) // 2 - fixed_pairs) // 2
        extra += f" + involution ({fixed} fixed, {m//2} transpositions) -> {norb} free edge-orbits"
    build = time.time() - t0

    solver = cp_model.CpSolver()
    try:
        solver.parameters.num_workers = workers
    except AttributeError:
        solver.parameters.num_search_workers = workers
    solver.parameters.max_time_in_seconds = secs
    solver.parameters.log_search_progress = True
    print(f"model: {n*(n-1)//2} bool vars, {2*math.comb(n,k)} clauses{extra}, built {build:.0f}s;"
          f" {workers} workers, budget {secs:.0f}s\n", flush=True)

    t1 = time.time()
    status = solver.Solve(model)
    dt = time.time() - t1
    print(f"\n=== {solver.StatusName(status)} after {dt:.1f}s wall ===", flush=True)
    if status in (cp_model.FEASIBLE, cp_model.OPTIMAL):
        import networkx as nx
        G = nx.Graph(); G.add_nodes_from(range(n))
        for (i, j), v in e.items():
            if solver.Value(v):
                G.add_edge(i, j)
        g6 = nx.to_graph6_bytes(G, header=False).decode().strip()
        out = f"/tmp/ortools_{k}{k}_{n}_{mode}{fixed if mode=='inv' else ''}.g6"
        open(out, "w").write(g6 + "\n")
        print(f"FOUND -> {out}")
        print("graph6:", g6)
    elif status == cp_model.INFEASIBLE:
        print("INFEASIBLE: no such graph exists in this class")
    else:
        print("no solution within the time budget")


if __name__ == "__main__":
    main()
