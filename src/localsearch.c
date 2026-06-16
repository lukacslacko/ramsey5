/* Exoo-style heuristic search for (K,K,n) Ramsey graphs by simulated annealing.
 *
 * "Energy" = number of monochromatic K_K subsets (red K_K = a clique; blue K_K =
 * an independent set).  A (K,K,n) Ramsey graph is exactly a state of energy 0.
 * We start from a random graph and repeatedly flip single edges, accepting a flip
 * with probability 1 if it does not raise the energy and exp(-dE/T) otherwise,
 * cooling and reheating T.  This is essentially how Exoo found R(5,5)>=43 in 1989.
 *
 * The key to speed is the INCREMENTAL energy delta of flipping edge (i,j):
 *   red K_K through ij  = cliques of size K-2 among the common neighbours of i,j
 *   blue K_K through ij = independent (K-2)-sets among common non-neighbours
 * so one flip costs O(deg^(K-2)) work, not O(n^K).
 *
 *   cc -O3 -march=native -o localsearch localsearch.c -lm
 *   ./localsearch N K seed maxiters
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "../clique.h"

static int N, K;
static u64 FULL;
static u64 adj[64], cadj[64];   /* graph and its complement (no self loops) */
static u64 seedadj[64];         /* optional warm-start seed graph */
static int warm = 0, nflips = 0, traj_mode = 0;

static unsigned long S;
static inline unsigned long xr(void){ S^=S<<13; S^=S>>7; S^=S<<17; return S; }
static inline double ur(void){ return (xr()>>11)*(1.0/9007199254740992.0); }

/* number of `need`-cliques fully inside bitset P */
static long count_cliques(u64 P, int need, const u64 *a) {
    if (need == 0) return 1;
    if ((int)__builtin_popcountll(P) < need) return 0;
    if (need == 1) return __builtin_popcountll(P);
    long t = 0;
    while (P) { int v = __builtin_ctzll(P); P &= P - 1; t += count_cliques(P & a[v], need - 1, a); }
    return t;
}

static long energy(void) {
    return count_cliques(FULL, K, adj) + count_cliques(FULL, K, cadj);
}

static void random_graph(double p) {
    for (int i = 0; i < N; i++) { adj[i] = 0; cadj[i] = 0; }
    for (int i = 0; i < N; i++)
        for (int j = i + 1; j < N; j++)
            if (ur() < p) { adj[i] |= 1ULL << j; adj[j] |= 1ULL << i; }
    for (int i = 0; i < N; i++) cadj[i] = FULL & ~adj[i] & ~(1ULL << i);
}

/* energy change if edge (i,j) is flipped */
static long delta(int i, int j) {
    u64 C = adj[i] & adj[j];                 /* common neighbours (excludes i,j) */
    u64 D = cadj[i] & cadj[j];               /* common non-neighbours (excludes i,j) */
    long redc  = count_cliques(C, K - 2, adj);
    long bluec = count_cliques(D, K - 2, cadj);
    int present = (adj[i] >> j) & 1;
    return present ? (bluec - redc) : (redc - bluec);
}

static void flip(int i, int j) {
    u64 bi = 1ULL << j, bj = 1ULL << i;
    adj[i] ^= bi; adj[j] ^= bj;
    cadj[i] ^= bi; cadj[j] ^= bj;
}

static void load_seed(const char *path) {
    FILE *f = fopen(path, "r");
    char line[8192]; line[0] = 0;
    while (fgets(line, sizeof line, f)) if (line[0] != '>' && line[0] != '\n') break;
    fclose(f);
    int n = (unsigned char)line[0] - 63;
    for (int i = 0; i < n; i++) seedadj[i] = 0;
    const unsigned char *p = (const unsigned char *)line + 1;
    int bit = 0;
    for (int j = 1; j < n; j++)
        for (int i = 0; i < j; i++) {
            int e = (p[bit / 6] - 63) >> (5 - bit % 6) & 1; bit++;
            if (e) { seedadj[i] |= 1ULL << j; seedadj[j] |= 1ULL << i; }
        }
}

/* fresh starting state: a perturbed copy of the warm seed, or a random graph */
static void init_state(void) {
    if (warm) {
        for (int i = 0; i < N; i++) adj[i] = seedadj[i];
        for (int i = 0; i < N; i++) cadj[i] = FULL & ~adj[i] & ~(1ULL << i);
        for (int f = 0; f < nflips; f++) { int i = xr() % N, j = xr() % N; if (i != j) flip(i, j); }
    } else {
        random_graph(0.5);
    }
}

static void emit_g6(void) {
    putchar(N + 63);
    int bits = 0, val = 0;
    for (int j = 1; j < N; j++)
        for (int i = 0; i < j; i++) {
            val = (val << 1) | (int)((adj[i] >> j) & 1); bits++;
            if (bits == 6) { putchar(val + 63); bits = 0; val = 0; }
        }
    if (bits) { val <<= (6 - bits); putchar(val + 63); }
    putchar('\n');
}

int main(int argc, char **argv) {
    if (argc < 5) { fprintf(stderr, "usage: %s N K seed maxiters [selftest | warm <file> <nflips> | traj]\n", argv[0]); return 1; }
    N = atoi(argv[1]); K = atoi(argv[2]); S = strtoul(argv[3], 0, 10) | 1;
    unsigned long seed0 = S;
    long maxiter = atol(argv[4]);
    FULL = (N >= 64) ? ~0ULL : ((1ULL << N) - 1);
    if (argc > 7 && !strcmp(argv[5], "warm")) { load_seed(argv[6]); nflips = atoi(argv[7]); warm = 1; }
    if (argc > 5 && !strcmp(argv[5], "traj")) traj_mode = 1;   /* emit (state, flip, energy) trajectory */

    long best, e;
    init_state();
    e = energy();
    best = e;

    if (argc > 5 && !strcmp(argv[5], "selftest")) {
        long bad = 0;
        for (int t = 0; t < 2000; t++) {
            int i = xr() % N, j = xr() % N; if (i == j) continue;
            long before = energy();
            long dE = delta(i, j);
            flip(i, j);
            long after = energy();
            if (after - before != dE) {
                if (bad < 8) fprintf(stderr, "MISMATCH i=%d j=%d dE=%ld actual=%ld\n", i, j, dE, after - before);
                bad++;
            }
        }
        fprintf(stderr, "selftest: %ld mismatches in 2000 flips\n", bad);
        return 0;
    }
    if (traj_mode) { printf("START "); emit_g6(); }   /* trajectory header: the initial graph */
    /* simulated annealing: each epoch geometrically cools T from Thot to Tcold;
       if several epochs pass with no global improvement, restart from random. */
    const double Thot = 2.0, Tcold = 0.02;
    long L = 40L * N * N; if (L < 60000) L = 60000;     /* epoch length in iters */
    long epoch = 0, epoch_best = e, stale = 0;
    for (long it = 0; it < maxiter && e > 0; it++) {
        double frac = (double)((it - epoch) % L) / (double)L;
        double T = Thot * pow(Tcold / Thot, frac);
        int i = xr() % N, j = xr() % N;
        if (i == j) continue;
        long dE = delta(i, j);
        if (dE <= 0 || ur() < exp(-(double)dE / T)) { flip(i, j); e += dE; if (traj_mode) printf("%d %d %ld %ld\n", i, j, dE, e); }
        if (e < best) best = e;
        if (it - epoch >= L) {
            if (best < epoch_best) { epoch_best = best; stale = 0; }
            else if (++stale >= 3) { if (!traj_mode) { init_state(); e = energy(); } stale = 0; }
            epoch = it;
        }
        if ((it & 0xFFFFF) == 0 && it)
            fprintf(stderr, "  [seed %lu] %ldM iters  current=%ld best=%ld\n", seed0, it >> 20, e, best);
    }
    if (traj_mode) { printf("END reached0=%d final_energy=%ld\n", (e == 0), e); return (e == 0) ? 0 : 1; }
    if (e == 0) {
        fprintf(stderr, "FOUND (%d,%d,%d) by local search (seed %lu)\n", K, K, N, seed0);
        emit_g6();
        return 0;
    }
    fprintf(stderr, "no (%d,%d,%d) found (seed %lu); best energy reached = %ld\n", K, K, N, seed0, best);
    return 1;
}
