# Build the C tools.  Requires clang or gcc.
CC ?= clang
CFLAGS ?= -O3

all: src/circulant src/verify src/localsearch

src/circulant: src/circulant.c clique.h
	$(CC) $(CFLAGS) -pthread -o $@ src/circulant.c

src/verify: src/verify.c clique.h
	$(CC) $(CFLAGS) -o $@ src/verify.c

src/localsearch: src/localsearch.c clique.h
	$(CC) $(CFLAGS) -o $@ src/localsearch.c -lm

clean:
	rm -f src/circulant src/verify src/localsearch

.PHONY: all clean
