# A neural-guided search plan for (5,5,42) Ramsey graphs

This document specifies a concrete plan to **learn a policy that guides local
search** toward `(5,5,n)` Ramsey graphs — the "augment/replace Exoo's heuristic
with a neural network" idea — and how to evaluate it honestly. It is written so a
single run on one GPU (an RTX 5070) plus this repo's CPU tooling can execute it.

---

## 0. Honest scope — read this first

**What this can plausibly do (a *methods* result):** learn a proposal/policy that
finds `(5,5,n)` graphs with fewer steps than vanilla simulated annealing, and
ideally reaches the **critical order n = 42 from scratch** — which none of our
baselines (single-core CaDiCaL, 12-core CP-SAT with degree bounds, CP-SAT with a
fixed-point-free involution, 12-core simulated annealing at 800M iters/worker) did:
they time out or plateau at ~117 monochromatic K₅'s.

**What this cannot do (no new mathematics):**
- It will **not** find a 657th `(5,5,42)` graph. The evidence is strong that the
  656 are complete; search can only *rediscover* members of that set.
- It **cannot** prove `R(5,5) = 43`. That needs either *completeness* of the 656 or
  *non-existence* of a `(5,5,43)` graph — both are universal statements no
  stochastic search can establish.
- It will **not** find a `(5,5,43)` graph (almost certainly none exists).

So the target is: **beat the baselines at the "find a `(5,5,n)`" task**, with
`n=42` from scratch as the stretch goal. That is a real, publishable methods
contribution if it works, and a clean negative result if it doesn't.

**Precedent (this is a real research direction, not a long shot):**
- A. Z. Wagner, *Constructions in combinatorics via neural networks* (2021) — deep
  cross-entropy method builds extremal graphs by a learned edge-decision policy.
- *PatternBoost* (Charton, Ellenberg, Wagner, et al., 2024) — alternate local
  search with a transformer trained on the best examples to propose new starts.
  **This is the closest template to the idea here.**
- DeepMind *FunSearch* (2023) — LLM-guided search for combinatorial constructions.
- NeuroSAT and "neural improvement heuristics" — GNNs guiding combinatorial search.

---

## 1. The decision problem

Reuse this repo's exact machinery as the environment (ground truth, fast):
- **State** `G`: a graph on `n` vertices (here `n=42`), 861 possible edges.
- **Energy** `E(G)`: number of monochromatic K₅'s = (# K₅ cliques) + (# independent
  5-sets). A `(5,5,n)` graph is exactly a state with `E = 0`. Computed by
  `localsearch.c` / `verify.c`.
- **Action**: flip one edge `(i,j)` → 861 actions.
- **Exact per-edge ΔE** is cheap (`O(deg³)` incremental, in `localsearch.c::delta`),
  so for any state we can compute the full vector of 861 ΔE values quickly. **This
  is both a strong input feature and the reason the NN must learn something beyond
  greedy ΔE** — pure steepest descent on ΔE is just a baseline that gets stuck.

The policy's job is **not** to reproduce greedy ΔE, but to choose flips that escape
local minima / navigate toward the rare `E=0` basin better than temperature-based
random acceptance.

---

## 2. Architecture — a permutation-equivariant GNN edge policy

The energy and the optimal action are invariant/equivariant under vertex
relabeling, so use a GNN (strong, correct inductive bias; the alternative — a CNN on
the adjacency matrix — breaks permutation symmetry and wastes capacity).

**Inputs**
- Node features (per vertex `v`): degree; number of K₅-completing 4-cliques through
  `v`; number of independent-5-completing structures; one or two spectral
  coordinates (optional).
- Edge features (per pair `(i,j)`, present or not): current state bit; **ΔE if
  flipped**; # red-K₅ and # blue-K₅ through `(i,j)` (the `redc`/`bluec` already
  computed in `delta`); # common neighbors; # common non-neighbors.

**Body**: a few message-passing layers (GIN / GraphConv style, hidden width
128–256) over the *complete* graph K₄₂ where each pair carries its edge features and
state. Equivalently, run on the line graph or use an edge-update MP net.

**Heads**
- **Policy head**: a scalar logit per edge → softmax over 861 edges = which edge to
  flip. Built from the two endpoint embeddings + edge features.
- **Value head** (optional but recommended): predict energy-to-go (a scalar),
  enabling RL and search guidance.

Keep it small: a 5070 (~12 GB, strong bf16) runs this with large batches; inference
must be cheap because search takes many steps. Consider amortizing by proposing a
*ranked shortlist* of edges per call and letting the C engine compute exact ΔE for
the shortlist (NN guides, C decides) — this keeps the exact-energy ground truth and
limits NN calls.

---

## 3. Training data — the crux. Use three complementary sources.

At `n=42`, simulated annealing rarely (never, in our runs) reaches `E=0`, so naive
imitation has **no positive examples** there. Solve this with:

**(a) Annealing trajectories (the original idea).** Run `localsearch.c` in a
`traj` mode that logs the initial graph + the stream of accepted flips + per-step
energy + whether the run reached 0 (this repo includes that mode — see §6). Use the
temperature schedule to get diverse states. Label flips by trajectory return
(energy reduction achieved downstream), not just immediate ΔE.

**(b) Curriculum over n.** Generate *successful* descent trajectories at smaller
orders `n = 30 … 41`, where annealing **does** reach `E=0` (we verified `30, 35`
trivially; the cyclic boundary and SA both work up to ~38–41). A size-invariant GNN
trains on these and transfers up. This supplies the positive data that `n=42` lacks.

**(c) Repair-the-656 (strongly recommended).** Take the 656 known graphs
(`data/r55_42some.g6` + complements), perturb each by `k = 1…30` random flips, and
the exact "undo" flips are **known-good supervised labels**. This yields abundant,
high-quality data about the geometry of the real solution basin — exactly the signal
missing from scratch — and we already showed warm-start repair works (12/15 runs
healed into the 656). Mix (c) with (a)+(b) so the policy learns both *basin repair*
and *long-range descent* (training only on (c) risks a policy that only works near
solutions).

Generate data on the 12 CPU cores (the C tools) in a producer/consumer loop feeding
the GPU trainer. Store trajectories compactly as `initial graph6 + flip stream`; the
trainer replays flips to reconstruct each state (states are not stored explicitly).

---

## 4. Training method — three phases

**Phase 1 — Behavior cloning (cheap, stable warm start).** Supervised: predict the
flip taken on successful trajectories (cross-entropy over 861 actions); regress the
value head to energy-to-go. Expect it to recover "smart greedy + basin repair".

**Phase 2 — RL / self-improvement (clears the "beat greedy" bar).** Either:
- *Deep cross-entropy method* (Wagner-style): roll out the policy as a search,
  keep the top-X% trajectories by final energy, reinforce them, repeat. Robust,
  simple, proven for extremal-graph constructions.
- *Policy gradient* with dense shaped reward `r = −ΔE` per step plus a bonus for
  reaching `E=0`; value head as baseline.
- *DAgger / PatternBoost loop*: run the current policy inside the search, collect
  newly successful trajectories, retrain, repeat — directly "augments Exoo with the
  NN" and improves the data distribution over time.

**Phase 3 — Deployment as a learned proposal.** Plug the policy into a
Metropolis/annealing loop: NN proposes a flip (or a shortlist), accept by
`E`/temperature; periodically retrain on freshly found good trajectories (continual
self-play). This is the "replace/augment the Exoo heuristic" end state.

---

## 5. Baselines & evaluation (mandatory for an honest result)

Compare at **matched wall-clock and matched #energy-evaluations**:
- random flips; greedy-ΔE + restarts; **vanilla SA** (`localsearch.c`); CP-SAT
  (`boost` and `inv` modes, `ortools_find.py`).

Metrics:
- success rate to `E=0` as a function of `n` (the headline curve);
- median steps / energy-evaluations to solution at fixed `n`;
- **lowest plateau energy reached at n=42** (our SA baseline: ~117);
- sample efficiency (solutions per GPU-hour) and wall-clock.

Ablations: with/without the ΔE feature; BC-only vs +RL; curriculum vs direct-42;
repair-data fraction; shortlist size.

**Every found graph must pass `./src/verify 5` and be canonicalized with nauty
`labelg` to check membership in the 656** (`results/ref656.g6`). A "new" graph would
be extraordinary and almost certainly a bug — verify hard.

---

## 6. What this repo already provides for you

- `src/localsearch.c` — the SA environment with exact incremental ΔE (`delta`),
  energy (`count_cliques`), warm-start/repair mode, and a **`traj` data-emit mode**
  (initial `graph6` + accepted-flip stream + energies + reached-0 flag) for
  generating training data on CPU. (`./src/localsearch N K seed iters traj`.)
- `src/verify.c` — ground-truth `(K,K)` checker for any candidate.
- `src/circulant.c`, `src/ortools_find.py`, `src/converge.py` — baselines.
- `data/r55_42some.g6` (+ complements) — the 656 for repair-data and membership checks.
- `results/ref656.g6` — canonical 656 for fast membership testing.

## 7. Suggested stack & milestones (for the 5070)

Stack: PyTorch + (PyTorch Geometric *or* a hand-rolled message-passing layer to keep
deps light) + bf16. CPU data generation via the C tools (subprocess or a small
pybind). Keep the energy/ΔE ground truth in C; never trust an NN-estimated energy.

- **M0** Data pipeline: `localsearch traj` → parsed `(state, flip, return)` tensors;
  unit-test that replaying flips reproduces energies from `verify`.
- **M1** BC GNN at `n=30`: beats random; approaches greedy; value head calibrated.
- **M2** NN-guided search reaches `E=0` at `n=35–38` in **fewer** energy-evals than SA.
- **M3** Add curriculum + repair data; reach `n=40–41` from scratch.
- **M4** *(stretch)* reach `n=42` from scratch; verify + confirm it's one of the 656.
- **M5** RL/self-play loop + ablations + write-up (and a clean negative result if M4
  fails — still worth reporting).

## 8. Risks / likely failure modes (so they're not surprises)

- **Imitating a stuck teacher**: SA trajectories mostly *don't* succeed; weight by
  return and lean on repair-data + RL.
- **NN ≈ greedy**: if it only learns ΔE it won't beat SA's temperature; RL/look-ahead
  is what clears this — track it explicitly in ablations.
- **Sparse reward at n=42**: mitigate with curriculum, dense `−ΔE` shaping, and
  repair tasks.
- **Transfer break at the critical order**: `n=42` is qualitatively hardest; success
  at `n≤41` may not carry over. This is the central scientific uncertainty.
- **Inference cost**: calling the GNN every step can be slower than SA's microsecond
  flips; use the shortlist/batched-parallel-search design.

If M1–M3 land but M4 doesn't, that's still a clean, honest finding: learned search
improves the reachable frontier but the critical order resists — consistent with
everything else we measured.
