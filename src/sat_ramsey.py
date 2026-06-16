#!/usr/bin/env python3
"""SAT approach to (k,k,n) Ramsey graphs.

Boolean variable e_{ij} (i<j) = "edge ij is red".  For every k-subset S of the
n vertices we forbid a monochromatic K_k in EITHER colour:
    (NOT all-red)  : the 10... C(k,2) edge-vars of S are not all true
    (NOT all-blue) : they are not all false
A satisfying assignment is exactly a (k,k,n) Ramsey graph; UNSAT means R(k,k)<=n.

Subcommands:
  small                       prove R(3,3)=6 and R(4,4)=18 by SAT (SAT then UNSAT)
  extend FILE.g6              for each graph, SAT-test whether a 43rd vertex can be
                              added keeping it (5,5)-Ramsey  (the R(5,5)=43 crux)
  same FILE.g6 K              run many independent solver/seed combos, canonicalize
                              every solution, show they collapse to the same set
  find N K [secs] [solver]    try to find one (K,K,N) graph from scratch (-> g6)
"""
import sys, itertools, subprocess, threading
import networkx as nx
import pysat.solvers as PS
from pysat.formula import CNF

DEFAULT = "Cadical195"


def pair_vars(n):
    pid = {}
    v = 1
    for i in range(n):
        for j in range(i + 1, n):
            pid[(i, j)] = v
            v += 1
    return pid


def ramsey_clauses(n, k, pid):
    for S in itertools.combinations(range(n), k):
        ps = [pid[(a, b)] for a, b in itertools.combinations(S, 2)]
        yield [-p for p in ps]   # not monochromatic red
        yield ps[:]              # not monochromatic blue


def model_to_g6(n, pid, model):
    pos = {x for x in model if x > 0}
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for (i, j), v in pid.items():
        if v in pos:
            G.add_edge(i, j)
    return nx.to_graph6_bytes(G, header=False).decode().strip(), G


def canon(g6):
    out = subprocess.run(["labelg", "-q"], input=g6 + "\n",
                         capture_output=True, text=True)
    return out.stdout.strip()


def build_solver(n, k, name=DEFAULT):
    s = getattr(PS, name)()
    for cl in ramsey_clauses(n, k, pid := pair_vars(n)):
        s.add_clause(cl)
    return s, pid


def find_one(n, k, secs=None, name=DEFAULT):
    s, pid = build_solver(n, k, name)
    timer = None
    if secs:
        timer = threading.Timer(secs, s.interrupt)
        timer.start()
        res = s.solve_limited(expect_interrupt=True)
    else:
        res = s.solve()
    if timer:
        timer.cancel()
    out = None
    if res:
        out = model_to_g6(n, pid, s.get_model())[0]
    s.delete()
    return res, out  # res True/False/None(timeout)


def cmd_small():
    print("== Proving small Ramsey numbers by SAT ==")
    for (k, nsat, nunsat) in [(3, 5, 6), (4, 17, 18)]:
        r, g6 = find_one(nsat, k)
        tag = ""
        if r and k == 4:
            tag = " (== Paley graph)" if canon(g6) == canon(open('data/r44_17.g6').read().strip()) else ""
        print(f"  R({k},{k}): n={nsat} -> {'SAT' if r else 'UNSAT'}  (a ({k},{k},{nsat}) graph exists){tag}")
        r2, _ = find_one(nunsat, k)
        print(f"  R({k},{k}): n={nunsat} -> {'SAT' if r2 else 'UNSAT'}  => R({k},{k}) = {nunsat}\n")


def extend_instance(G):
    """SAT instance: can we add one vertex to (5,5,42) graph G keeping it (5,5)?"""
    n = G.number_of_nodes()
    nodes = list(G.nodes())
    idx = {u: i + 1 for i, u in enumerate(nodes)}  # var i+1 = new vertex adjacent to u
    clauses = []
    # forbid new K5 = newvertex + K4 in its neighbourhood: not all 4 chosen
    for c in nx.enumerate_all_cliques(G):
        if len(c) == 4:
            clauses.append([-idx[u] for u in c])
        elif len(c) > 4:
            break
    # forbid new independent-5 = newvertex + independent-4 among non-neighbours:
    # at least one of any independent-4 must be a neighbour
    Gc = nx.complement(G)
    for c in nx.enumerate_all_cliques(Gc):
        if len(c) == 4:
            clauses.append([idx[u] for u in c])
        elif len(c) > 4:
            break
    return clauses, n


def cmd_extend():
    path = sys.argv[2]
    graphs = [nx.from_graph6_bytes(l.strip().encode()) for l in open(path) if l.strip()]
    # include complements too, to cover all 656
    allg = []
    for G in graphs:
        allg.append(G)
        allg.append(nx.complement(G))
    print(f"== Can any of {len(allg)} (5,5,42) graphs be extended to a (5,5,43) graph? ==")
    extendable = 0
    for i, G in enumerate(allg):
        clauses, n = extend_instance(G)
        s = PS.Cadical195()
        for cl in clauses:
            s.add_clause(cl)
        if s.solve():
            extendable += 1
            print(f"  graph {i}: EXTENDABLE (!!) -- would refute R(5,5)=43")
        s.delete()
        if (i + 1) % 100 == 0:
            print(f"  ... {i+1}/{len(allg)} checked, {extendable} extendable so far")
    print(f"\n  RESULT: {extendable} of {len(allg)} graphs extend to 43 vertices.")
    if extendable == 0:
        print("  => NONE of the known (5,5,42) graphs extends to a (5,5,43) graph.")
        print("     (computational crux behind the conjecture R(5,5)=43)")


def cmd_same():
    path, k = sys.argv[2], int(sys.argv[3])
    ref = set()
    for l in open(path):
        if l.strip():
            ref.add(canon(l.strip()))
    n = len(nx.from_graph6_bytes(next(l.strip() for l in open(path) if l.strip()).encode()).nodes())
    print(f"== independent SAT runs vs the {len(ref)} known ({k},{k},{n}) graphs ==")
    found = set()
    solvers = ["Cadical195", "Glucose42", "Minisat22", "Cadical153", "MapleCM"]
    for name in solvers:
        s, pid = build_solver(n, k, name)
        runs = 0
        while s.solve() and runs < 60:
            g6, G = model_to_g6(n, pid, s.get_model())
            cg = canon(g6)
            found.add(cg)
            # block this isomorph class by forbidding several random relabellings
            import random
            for _ in range(150):
                perm = list(range(n)); random.shuffle(perm)
                H = nx.relabel_nodes(G, {i: perm[i] for i in range(n)})
                lits = []
                for (i, j), v in pid.items():
                    lits.append(-v if H.has_edge(i, j) else v)
                s.add_clause(lits)
            runs += 1
        s.delete()
        print(f"  {name}: total distinct canonical graphs found so far = {len(found)}")
    print(f"\n  SAT found {len(found)} distinct graph(s); all in the known set? {found <= ref}")
    print(f"  known set has {len(ref)}; SAT recovered {len(found & ref)} of them.")


def cmd_find():
    n, k = int(sys.argv[2]), int(sys.argv[3])
    secs = float(sys.argv[4]) if len(sys.argv) > 4 else None
    name = sys.argv[5] if len(sys.argv) > 5 else DEFAULT
    print(f"== finding one ({k},{k},{n}) graph with {name}, budget={secs}s ==", flush=True)
    r, g6 = find_one(n, k, secs, name)
    if r:
        print("SAT. graph6:")
        print(g6)
    elif r is None:
        print("timeout (no answer within budget)")
    else:
        print(f"UNSAT => R({k},{k}) <= {n}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"small": cmd_small, "extend": cmd_extend, "same": cmd_same, "find": cmd_find}[cmd]()
