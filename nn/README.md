# nn/ — neural-guided search (work in progress)

The full design is in [`../NN_PLAN.md`](../NN_PLAN.md). This directory is the home
for the GPU training code (intended for an RTX 5070).

Suggested layout:
- `data_gen.py` — drive `../src/localsearch … traj`, parse trajectories, build tensors.
- `model.py` — permutation-equivariant GNN edge policy (+ value head).
- `train.py` — Phase 1 behavior cloning → Phase 2 RL / deep-cross-entropy.
- `search.py` — deploy the policy as a learned proposal inside annealing.
- `eval.py` — compare against baselines; verify every solution with `../src/verify`.

## Trajectory data format (`src/localsearch.c` `traj` mode)

```
./src/localsearch N K seed maxiters traj
```
emits one trajectory to stdout:
- line 1: `START <graph6>` — the initial random graph
- then one line per **accepted** flip: `i j dE energy_after`
- final line: `END reached0=<0|1> final_energy=<E>`

Replay the flips from the `START` graph to reconstruct the state before each
decision (states are not stored explicitly; this keeps trajectories compact).
Restarts are disabled in `traj` mode, so each run is a single contiguous walk.
Generate many trajectories across seeds and orders `n` (curriculum: `n = 30…41`
reach `E=0`; `n=42` supplies hard negative/near-miss states), and mix in the
"repair-the-656" supervised data described in the plan.

Ground truth — energy and per-edge ΔE — always comes from the C engine, never from
the network. Verify every candidate `(5,5,42)` graph with `../src/verify 5` and
canonicalize with nauty `labelg` against `../results/ref656.g6`.
