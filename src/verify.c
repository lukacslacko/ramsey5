/* Rigorous (K,K)-Ramsey verifier for arbitrary graphs given in graph6 format.
 * Reads graph6 lines from stdin; for each, checks that the graph contains
 * NO clique of size K and NO independent set of size K (a clique of size K in
 * the complement).  This makes NO structural assumption -- it is the ground
 * truth used to check the output of every search method, and McKay's data.
 *
 *   cc -O3 -march=native -o verify verify.c
 *   ./verify K < graphs.g6
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../clique.h"

/* decode one graph6 line into n and adjacency rows adj[0..n-1] (vertices<64) */
static int decode_g6(const char *s, u64 *adj) {
    int n = (unsigned char)s[0] - 63;
    if (n < 0 || n > 63) return -1;
    for (int i = 0; i < n; i++) adj[i] = 0;
    const unsigned char *p = (const unsigned char *)s + 1;
    int bit = 0;
    for (int j = 1; j < n; j++)
        for (int i = 0; i < j; i++) {
            int byte = bit / 6, off = 5 - (bit % 6);
            int e = (p[byte] - 63) >> off & 1;
            bit++;
            if (e) { adj[i] |= 1ULL << j; adj[j] |= 1ULL << i; }
        }
    return n;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: %s K < graphs.g6\n", argv[0]); return 1; }
    int K = atoi(argv[1]);
    char line[4096];
    long total = 0, ok = 0, hasK = 0, hasI = 0;
    while (fgets(line, sizeof line, stdin)) {
        if (line[0] == '\n' || line[0] == '\0' || line[0] == '>') continue;
        size_t L = strlen(line); while (L && (line[L-1]=='\n'||line[L-1]=='\r')) line[--L]=0;
        if (!L) continue;
        u64 adj[64];
        int n = decode_g6(line, adj);
        if (n < 0) { fprintf(stderr, "line %ld: bad graph6\n", total+1); total++; continue; }
        u64 full = (n >= 64) ? ~0ULL : ((1ULL << n) - 1);
        u64 cadj[64];
        for (int i = 0; i < n; i++) cadj[i] = full & ~adj[i] & ~(1ULL << i);
        int bK = has_clique(full, K, adj);
        int bI = has_clique(full, K, cadj);
        total++;
        if (bK) hasK++;
        if (bI) hasI++;
        if (!bK && !bI) ok++;
    }
    fprintf(stderr, "verify K=%d: %ld graphs, %ld are (%d,%d)-Ramsey, %ld contain K_%d, %ld contain independent-%d\n",
            K, total, ok, K, K, hasK, K, hasI, K);
    printf("%ld/%ld ok\n", ok, total);
    return ok == total ? 0 : 2;
}
