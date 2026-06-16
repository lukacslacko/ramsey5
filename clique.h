#ifndef CLIQUE_H
#define CLIQUE_H
#include <stdint.h>
typedef uint64_t u64;

/* Does there exist a clique of size `need`, all of whose vertices lie in the
 * bitset P, in the graph whose adjacency rows are adj[]?  Vertices are 0..63.
 * Standard "pick the lowest candidate, recurse into its neighbourhood" clique
 * enumeration: every clique is found exactly once with its minimum vertex.   */
static inline int has_clique(u64 P, int need, const u64 *adj) {
    if (need == 0) return 1;
    if ((int)__builtin_popcountll(P) < need) return 0;
    if (need == 1) return 1;                 /* P already non-empty here */
    while (P) {
        int v = __builtin_ctzll(P);          /* lowest candidate */
        P &= P - 1;                           /* drop v from the candidate set */
        if (has_clique(P & adj[v], need - 1, adj)) return 1;
    }
    return 0;
}

#endif
