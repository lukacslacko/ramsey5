# The 656 graphs of R(5,5): a working demonstration

> *"Different methods for generating such colourings of K₄₂ keep ending up with the
> same set of exactly 656 colourings (up to isomorphism)… multiple independent
> approaches to finding more (most recently with SAT solvers) keep finding the same
> 656 graphs over and over."* — B. McKay, quoted in T. Bloom, *Erdős, aliens, and
> evil spirits* (erdosproblems.com, 15 June 2026)

This project reproduces that phenomenon **from scratch on a laptop** (12 cores). It
implements the four families of methods that "keep finding the same 656 graphs,"
runs them, and shows — with rigorous verification — what they produce and why they
converge. Every graph any method emits is checked by an independent verifier, and
canonicalised with **nauty** so that "the same graph" means something exact.

---

## 1. The problem in one paragraph

`R(5,5)` is the least `n` such that every red/blue colouring of the edges of `Kₙ`
contains a monochromatic `K₅`. Equivalently (read red as "edge"), it is the least
`n` such that every graph on `n` vertices contains a `K₅` **or** an independent set
of size 5. A **(5,5,n) Ramsey graph** is a graph on `n` vertices with *neither* — a
witness that `R(5,5) > n`. The current bounds are

```
43 ≤ R(5,5) ≤ 46        (lower: Exoo 1989;  upper: Angeltveit–McKay)
```

and it is conjectured that `R(5,5) = 43`. The lower bound `43` means there exists a
**(5,5,42)** graph. Exactly **656** of them are known up to isomorphism, and despite
decades of searching by very different algorithms, no 657ᵗʰ has ever appeared, and
none of the 656 can be grown to a (5,5,43) graph. That is the evidence for `=43`.

We treat McKay's published 656 as **ground truth** and ask each method: *do you find
these, and only these?*

---

## 2. Foundation: ground truth + a rigorous verifier

* `data/r55_42some.g6` — McKay's 328 (5,5,42) graphs; the full **656 = 328 + their
  328 complements** (the family is closed under complement).
* `data/r44_17.g6` — the **unique** (4,4,17) graph (the Paley graph); the small
  analog of the 656.
* `src/verify.c` — decodes graph6 and checks "no `K_K`, no independent `K`-set" by an
  exact bitset clique search making **no structural assumptions**. It confirms all
  656 are genuine, and is the referee for every method below.

```
verify K=5: 328 graphs, 328 are (5,5)-Ramsey, 0 contain K_5, 0 contain independent-5   ✓
```

---

## 3. The four methods

### Method A — Algebraic / cyclic (circulant) constructions  ·  `src/circulant.c`

**How it works.** A *circulant* graph on `Z_n` is given by a set `S` of "differences":
`i ~ j` iff `(i−j) mod n ∈ ±S`. Such a graph is vertex-transitive, so it has a `K₅`
iff vertex 0 lies in one, i.e. iff the neighbourhood of 0 contains a `K₄`. That
collapses the test to a tiny search and lets us sweep **all** `2^⌊n/2⌋` connection
sets. This is the oldest style of Ramsey construction (Paley graphs, etc.).

**Results.** Validated where the answer is known: it rediscovers `C₅` for R(3,3) and
the connection set `{1,2,4,8}` = quadratic residues mod 17 (the **Paley graph**) for
R(4,4). For (5,5):

| n | distinct circulant (5,5,n) graphs |
|---|---|
| 38 | 2 |
| 40 | 4 |
| **41** | **1** — a unique 20-regular graph, `S={1,2,3,5,10,13,15,16,17,19}` (proves R(5,5) ≥ 42) |
| **42** | **0** — *exhaustive over all 2²¹ circulants, 0.03 s* |

> **The algebraic method falls exactly one vertex short.** A circulant reaches
> `n=41` but *no* circulant exists at the critical `n=42`. The same thing happens for
> R(4,4): there is **no** circulant (4,4,16) graph either. Symmetry runs out right
> before the answer — which is the whole reason the other methods are needed.

### Method B — Heuristic local search (Exoo's method)  ·  `src/localsearch.c`

**How it works.** Define the *energy* of a graph as the number of monochromatic `K₅`
subsets (red cliques + blue independent sets). A (5,5,n) graph is exactly a state of
**energy 0**. Start random, flip single edges, accept improving flips always and
worsening ones with probability `exp(−ΔE/T)`, and cool/reheat `T` (simulated
annealing). The trick that makes it fast is an **incremental ΔE**: flipping edge
`(i,j)` only changes 5-sets through both endpoints, so

```
red  K₅ through ij  =  #(K₃ among common neighbours of i,j)
blue K₅ through ij  =  #(independent-3 among common non-neighbours)
```

— `O(deg³)` per flip, not `O(n⁵)`. (A built-in `selftest` checks ΔE against a full
recount: 0 mismatches in 2000 flips.) This is essentially how Exoo found R(5,5) ≥ 43.

**Results.** From scratch it finds and we verify (4,4,17), (5,5,30), (5,5,35), … But
the critical order is genuinely hard:

* **From scratch at n=42:** 12 workers × 800 M iterations plateau at best energy
  **117–124** — never 0. Blind search does *not* stumble onto a (5,5,42) graph in
  minutes. (This is why only 656 are known and why Exoo's 1989 result was a feat.)
* **Warm-started near the 656:** perturb a known (5,5,42) graph by 15–35 random edge
  flips and re-anneal. Out of 15 runs, **12 repaired to a genuine (5,5,42) graph, all
  12 landed inside the 656, none returned to the original graph, and they scattered
  across 7 distinct members of the 656.** Local search doesn't just find these graphs
  — it *wanders among them*. That is the mechanism of "keeps finding the same 656."

### Method C — SAT solvers (the most recent approach)  ·  `src/sat_ramsey.py`

**How it works.** One Boolean variable `e_{ij}` per pair = "edge is red." For every
`k`-subset `S`, add two clauses: *not all red* and *not all blue*. A model is exactly
a (k,k,n) graph; UNSAT means `R(k,k) ≤ n`. We use the modern solvers in PySAT
(Cadical, Kissat, Glucose, …).

**Results.**
* **Decides small cases exactly:** proves `R(3,3)=6` (SAT at 5, UNSAT at 6, instant)
  and finds the Paley graph for (4,4,17) in 0.03 s.
* **The SAT/UNSAT asymmetry:** finding a graph is trivial; proving *non-existence* is
  the bottleneck. Raw SAT did **not** prove `R(4,4)=18` (UNSAT at n=18) even after
  30+ minutes. This is exactly why the upper-bound / non-existence side of R(5,5) is
  so hard.
* **The crux of R(5,5)=43 — verified here.** For each of the **656** graphs we build
  a tiny SAT instance asking "can a 43rd vertex be added keeping it (5,5)?"
  (a new `K₅` would need a `K₄` in the new vertex's neighbourhood; a new
  independent-5 an independent-4 among its non-neighbours).

```
RESULT: 0 of 656 graphs extend to 43 vertices.   (all 656 instances UNSAT, ~10 s)
```

  None of the known critical graphs can be grown by even one vertex — the
  computational heart of the conjecture.

### Method D — Isomorphism reduction (nauty), the glue  ·  `shortg` / `labelg`

"The same 656" is only meaningful *up to isomorphism*. nauty's canonical labelling
turns each graph into a unique string, so different methods' outputs can be compared
exactly. We build the reference set (328 ⊕ complements → confirmed **656 distinct**),
and then test convergence at the **critical orders** where the complete answer is
known (`src/converge.py`):

| order | circulant | local search | SAT | all inside the known set? |
|---|---|---|---|---|
| (4,4,17) — 1 graph | 1/1 | 1/1 | 1/1 | ✓ (all find the Paley graph) |
| (4,4,16) — 2 graphs | **0/2** | 2/2 | 2/2 | ✓ |

(4,4,16) is the perfect miniature of (5,5,42): the algebraic method finds *nothing*,
yet local search and SAT **independently converge on the complete set**. Scale that up
and you get the 656.

---

## 4. What the result actually looks like  ·  `results/structure_656.txt`, `*.svg`

We measured the 656 directly:

* **Count:** 656 distinct, complement-closed (328 + 328 complements), none
  self-complementary.
* **Degrees:** **none is regular**; edge counts 423–438; average degree ≈ 20.5 — i.e.
  near-balanced but irregular.
* **Symmetry (nauty `pickg`):** **0 are vertex-transitive**; **424 are completely
  rigid** (`|Aut|=1`), **232 have a single involution** (`|Aut|=2`), none more
  symmetric.

So the critical graphs are essentially **structureless** — the opposite of the
symmetric `C₅`, Paley, and circulant graphs that settle the smaller cases. Vertex-
transitivity ⇒ regularity, so a structureless graph can't come from *any* group /
Cayley / circulant construction — which is precisely why Method A returns 0 at n=42.

The pictures make it visible. **Circulant (5,5,41) — clean diagonal bands
(symmetry):**

![circulant (5,5,41) adjacency matrix](results/viz_matrix_circulant41.svg)

**One of the 656 (5,5,42) graphs — structureless texture (no symmetry):**

![(5,5,42) adjacency matrix](results/viz_matrix_42.svg)

As chord diagrams — a 41-fold-symmetric rose versus a symmetry-free hairball:

![circulant (5,5,41) chords](results/viz_circular_circulant41.svg)
![(5,5,42) chords](results/viz_circular_42.svg)

---

## 4b. All 656 at once — contact sheet & aggregate properties

`src/props.py` loads all 656, renders them, and measures them in aggregate
(`results/properties_656.txt`).

**Every one of the 656 (5,5,42) graphs as a 42×42 adjacency matrix**, in a grid
16-across × 41-down, sorted by edge count (the top→bottom gradient is the complement
symmetry — 423-edge graphs at the top, their 438-edge complements at the bottom):

![contact sheet of all 656 adjacency matrices](results/montage_656.png)

Despite being individually structureless, *as a family* they are remarkably coherent —
near-regular and strongly quasirandom:

| property | across all 656 |
|---|---|
| edges | 423–438, mean **430.5** (symmetric about 861/2) |
| degree | 19–22, mean **20.50** ≈ (42−1)/2 |
| triangles / graph | 1296–1376, mean **1336** |
| Perron eigenvalue λ₁ | 20.18–20.89 (≈ average degree) |
| second eigenvalue λ₂ | 5.13–5.65 |
| least eigenvalue λₙ | −6.65 … −6.13 |
| spectral gap λ₁−λ₂ | ≈ **15.1** (large ⇒ expander-like) |
| symmetry | 0 vertex-transitive; 424 rigid, 232 with an order-2 automorphism |

The non-Perron eigenvalues sit well inside the Ramanujan bound 2√(d−1) ≈ 8.8, i.e.
these extremal graphs are **strongly pseudo-random** — exactly the disorder that
defeats algebraic constructions.

**Pooled adjacency spectrum** (all 656 × 42 eigenvalues): a quasirandom "bulk" in
[−6.6, 5.6] split from the Perron spike near 20.5 by a wide gap.

![pooled spectrum](results/spectrum_656.svg)

**Spectral fingerprints** — the sorted spectrum of each of the 656 overlaid (black =
mean). The band is tight: all 656 are spectrally near-identical.

![spectral fingerprints](results/spectral_curves_656.svg)

**Degree sequences** (sorted, overlaid) and the **edge-count distribution**:

![degree sequences](results/degseq_656.svg)

![edge counts](results/edges_656.svg)

**Quasirandomness** — second-largest vs least eigenvalue, one dot per graph:

![lambda scatter](results/lambda_scatter_656.svg)

---

## 5. The punchline

Three completely different algorithms — an exhaustive algebraic sweep, randomized
local search, and clause-learning SAT solvers — plus nauty as the arbiter, all point
the same way:

1. **Symmetry gets you to 41, not 42.** Exhaustively, no circulant (and nothing
   vertex-transitive) exists at the critical order; the 656 are rigid/asymmetric.
2. **Search converges.** Wherever the complete answer is knowable (the small critical
   orders, and the neighbourhood of the 656 at n=42), independent methods land on the
   *same* graphs and nothing else.
3. **Nothing extends.** All 656 fail, by SAT, to gain a 43rd vertex.

This is **not a proof** that `R(5,5)=43` — the space of K₄₂ colourings is far too
large to exhaust, so an undiscovered 657ᵗʰ graph can't be ruled out. But it is exactly
the convergent, self-consistent evidence McKay describes, reproduced end-to-end here.

---

## 6. File guide & how to run

```
data/                McKay ground-truth graph6 files
clique.h             shared bitset clique search
src/circulant.c      Method A: exhaustive circulant search        ./src/circulant N K [threads]
src/localsearch.c    Method B: Exoo-style annealing (+ warm-start) ./src/localsearch N K seed iters [warm file nflips]
src/sat_ramsey.py    Method C: SAT encoding, small proofs, extendability
src/verify.c         rigorous referee                              ./src/verify K < graphs.g6
src/converge.py      Method D: cross-method convergence at critical orders
src/ortools_find.py  multi-core CP-SAT finder (boost / plain / involution modes)
src/draw.py          SVG visualisations (single graphs)
src/props.py         aggregate properties of all 656 (contact sheet, spectra, degrees)
results/             every output above, incl. structure_656.txt, properties_656.txt, pictures
NN_PLAN.md, nn/      plan + scaffold for a neural-guided search experiment
```

Build the C tools with `make`. A learned-local-search ("augment Exoo with a neural
net") experiment is specified in **[NN_PLAN.md](NN_PLAN.md)** — including an honest
account of what it can (beat search baselines, maybe crack n=42 from scratch) and
cannot (produce new mathematics) do.

```
```

Build & reproduce the headline numbers:

```sh
clang -O3 -pthread -o src/circulant src/circulant.c
clang -O3          -o src/verify    src/verify.c
clang -O3          -o src/localsearch src/localsearch.c -lm

./src/verify 5 < data/r55_42some.g6                 # 328/328 genuine (5,5,42)
./src/circulant 42 5 12                             # 0 circulants at n=42 (≈0.03s)
python3 src/sat_ramsey.py extend data/r55_42some.g6 # 0 of 656 extend to 43
python3 src/converge.py 16 4 data/r44_16.g6         # circulant 0/2, local 2/2, SAT 2/2
./src/localsearch 42 5 1 100000000 warm data/r55_42some.g6 20   # repairs into the 656
```

## Sources
* T. Bloom, *Erdős, aliens, and evil spirits*, erdosproblems.com forum (blog:7), 2026.
* B. McKay, Ramsey graph data: `users.cecs.anu.edu.au/~bdm/data/ramsey.html`.
* G. Exoo, *A lower bound for R(5,5)*, J. Graph Theory 13 (1989).
* McKay & Radziszowski, *Subgraph counting identities and Ramsey numbers*, 1997; and
  Radziszowski, *Small Ramsey Numbers*, dynamic survey DS1.
* Angeltveit & McKay, *R(5,5) ≤ 48* (and the subsequent improvement to 46).
