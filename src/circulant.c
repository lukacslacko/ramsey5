/* Exhaustive search over CIRCULANT (cyclic) graphs on Z_N for (K,K)-Ramsey graphs.
 *
 * A circulant graph is determined by a "connection set" S of differences:
 * vertices are 0..N-1, and i~j iff (i-j mod N) in (S union -S).  Such a graph
 * is vertex-transitive, so it contains a K_K iff it contains one through vertex
 * 0, i.e. iff the neighbourhood N(0) contains a (K-1)-clique.  The same trick
 * applied to the complement (also circulant) tests for an independent set of
 * size K.  A connection set passes iff the graph has NO K_K and NO independent
 * set of size K -- exactly a (K,K,N) Ramsey graph.
 *
 * There are floor(N/2) difference classes, so the whole space is 2^floor(N/2)
 * connection sets; we split it across threads.  Output: one passing connection
 * set per line (the differences present), summary on stderr.
 *
 *   cc -O3 -march=native -pthread -o circulant circulant.c
 *   ./circulant N K [NTHREADS]
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
#include "../clique.h"

static int N, K, HALF;
static u64 FULL;

/* adj rows for the circulant with neighbourhood-of-0 == base, written to adj[] */
static inline void build_rot(u64 base, u64 *adj) {
    for (int v = 0; v < N; v++)
        adj[v] = ((base << v) | (base >> (N - v))) & FULL;  /* circular left rotate by v */
}

/* Is the connection set encoded by bitmask m (bit b <-> difference b+1) a
 * (K,K,N) Ramsey graph?  If so, fill *out_base with its N(0) mask.            */
static inline int passes(unsigned m, u64 *out_base) {
    u64 base = 0;
    for (int b = 0; b < HALF; b++)
        if (m >> b & 1u) { int d = b + 1; base |= 1ULL << d; base |= 1ULL << (N - d); }
    base &= FULL & ~1ULL;                 /* never a self-loop on vertex 0 */
    *out_base = base;

    u64 adj[64];
    build_rot(base, adj);
    if (has_clique(adj[0], K - 1, adj)) return 0;        /* contains K_K  */

    u64 cbase = FULL & ~base & ~1ULL;     /* complement neighbourhood of 0 */
    u64 cadj[64];
    build_rot(cbase, cadj);
    if (has_clique(cadj[0], K - 1, cadj)) return 0;      /* independent K-set */
    return 1;
}

typedef struct {
    unsigned lo, hi;        /* half-open range of masks */
    unsigned *hits; int nhit, cap;
} Job;

static void *worker(void *arg) {
    Job *j = arg;
    j->cap = 1024; j->nhit = 0;
    j->hits = malloc(j->cap * sizeof(unsigned));
    for (unsigned m = j->lo; m < j->hi; m++) {
        u64 base;
        if (passes(m, &base)) {
            if (j->nhit == j->cap) { j->cap *= 2; j->hits = realloc(j->hits, j->cap * sizeof(unsigned)); }
            j->hits[j->nhit++] = m;
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s N K [nthreads]\n", argv[0]); return 1; }
    N = atoi(argv[1]); K = atoi(argv[2]);
    int nth = argc > 3 ? atoi(argv[3]) : 8;
    HALF = N / 2;
    FULL = (N >= 64) ? ~0ULL : ((1ULL << N) - 1);
    unsigned total = 1u << HALF;

    struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    pthread_t th[64]; Job jobs[64];
    if (nth > 64) nth = 64;
    unsigned chunk = (total + nth - 1) / nth;
    for (int i = 0; i < nth; i++) {
        jobs[i].lo = i * chunk;
        jobs[i].hi = (jobs[i].lo + chunk < total) ? jobs[i].lo + chunk : total;
        if (jobs[i].lo > total) jobs[i].lo = jobs[i].hi = total;
        pthread_create(&th[i], NULL, worker, &jobs[i]);
    }
    long passcnt = 0;
    for (int i = 0; i < nth; i++) {
        pthread_join(th[i], NULL);
        for (int h = 0; h < jobs[i].nhit; h++) {
            unsigned m = jobs[i].hits[h];
            for (int b = 0; b < HALF; b++) if (m >> b & 1u) printf("%d ", b + 1);
            printf("\n");
            passcnt++;
        }
        free(jobs[i].hits);
    }
    clock_gettime(CLOCK_MONOTONIC, &t1);
    double secs = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
    fprintf(stderr, "N=%d K=%d: searched %u circulants on %d threads in %.2fs; %ld passed\n",
            N, K, total, nth, secs, passcnt);
    return 0;
}
