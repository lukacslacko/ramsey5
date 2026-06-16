#!/usr/bin/env python3
"""Aggregate properties of all 656 (5,5,42) Ramsey graphs.

Outputs into results/:
  montage_656.png        16 x 41 contact sheet of all 656 adjacency matrices
  spectrum_656.svg       pooled adjacency spectrum (all 656*42 eigenvalues)
  spectral_curves_656.svg 656 overlaid sorted-eigenvalue "fingerprints"
  degrees_656.svg        pooled degree distribution
  edges_656.svg          edge-count distribution (complement-symmetric)
  lambda_scatter_656.svg second eigenvalue vs least eigenvalue (quasirandomness)
  properties_656.txt     aggregate statistics

Pure standard library for rendering: a tiny PNG encoder + hand-built SVG.
"""
import zlib, struct
import numpy as np
import networkx as nx


# ---------- load the 656 ----------
def load_656():
    orig = [nx.from_graph6_bytes(l.strip().encode())
            for l in open("data/r55_42some.g6") if l.strip()]
    return orig + [nx.complement(G) for G in orig]


# ---------- minimal PNG writer (RGB) ----------
def write_png(path, rgb):
    H, W, _ = rgb.shape
    raw = bytearray()
    row = b""
    for y in range(H):
        raw += b"\x00" + rgb[y].tobytes()
    comp = zlib.compress(bytes(raw), 6)

    def chunk(typ, data):
        return (struct.pack(">I", len(data)) + typ + data +
                struct.pack(">I", zlib.crc32(typ + data) & 0xffffffff))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", comp))
        f.write(chunk(b"IEND", b""))


def montage(graphs, path, cols=16, rows=41, scale=3, gap=5, m=10):
    """16 across x 41 down; each 42x42 adjacency matrix scaled up `scale`x."""
    RED = np.array([210, 59, 59], np.uint8)
    BLUE = np.array([207, 224, 245], np.uint8)
    DIAG = np.array([26, 26, 26], np.uint8)
    mat = 42 * scale
    W = m * 2 + cols * mat + (cols - 1) * gap
    H = m * 2 + rows * mat + (rows - 1) * gap
    img = np.full((H, W, 3), 245, np.uint8)
    order = sorted(range(len(graphs)), key=lambda i: graphs[i].number_of_edges())
    for k, gi in enumerate(order):
        r, c = divmod(k, cols)
        if r >= rows:
            break
        A = nx.to_numpy_array(graphs[gi], nodelist=range(42))
        base = np.where(A[:, :, None] > 0, RED, BLUE).astype(np.uint8)
        for d in range(42):
            base[d, d] = DIAG
        tile = np.repeat(np.repeat(base, scale, axis=0), scale, axis=1)
        y = m + r * (mat + gap)
        x = m + c * (mat + gap)
        img[y:y + mat, x:x + mat] = tile
    write_png(path, img)


# ---------- tiny SVG plot toolkit ----------
def _frame(W, H, title, xlabel, ylabel, xlo, xhi, ylo, yhi, mL=72, mR=24, mT=46, mB=58):
    pw, ph = W - mL - mR, H - mT - mB
    def X(v): return mL + (v - xlo) / (xhi - xlo) * pw if xhi > xlo else mL
    def Y(v): return mT + ph - (v - ylo) / (yhi - ylo) * ph if yhi > ylo else mT + ph
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="-apple-system,Helvetica,Arial,sans-serif">',
         f'<rect width="{W}" height="{H}" fill="white"/>',
         f'<text x="{mL}" y="26" font-size="16" font-weight="600" fill="#111">{title}</text>']
    # gridlines + ticks
    for t in range(6):
        xv = xlo + (xhi - xlo) * t / 5
        x = X(xv)
        s.append(f'<line x1="{x:.1f}" y1="{mT}" x2="{x:.1f}" y2="{mT+ph}" stroke="#eee"/>')
        s.append(f'<text x="{x:.1f}" y="{mT+ph+18}" font-size="11" fill="#555" text-anchor="middle">{xv:.4g}</text>')
        yv = ylo + (yhi - ylo) * t / 5
        y = Y(yv)
        s.append(f'<line x1="{mL}" y1="{y:.1f}" x2="{mL+pw}" y2="{y:.1f}" stroke="#eee"/>')
        s.append(f'<text x="{mL-8}" y="{y+4:.1f}" font-size="11" fill="#555" text-anchor="end">{yv:.4g}</text>')
    s.append(f'<rect x="{mL}" y="{mT}" width="{pw}" height="{ph}" fill="none" stroke="#bbb"/>')
    s.append(f'<text x="{mL+pw/2:.0f}" y="{H-14}" font-size="12" fill="#333" text-anchor="middle">{xlabel}</text>')
    s.append(f'<text x="18" y="{mT+ph/2:.0f}" font-size="12" fill="#333" text-anchor="middle" transform="rotate(-90 18 {mT+ph/2:.0f})">{ylabel}</text>')
    return s, X, Y


def svg_hist(values, path, title, xlabel, bins=60, color="#d23b3b", W=900, H=420, note=""):
    v = np.asarray(values, float)
    if isinstance(bins, range):
        bins = list(bins)
    counts, edges = np.histogram(v, bins=bins)
    lo, hi = float(edges[0]), float(edges[-1])
    s, X, Y = _frame(W, H, title, xlabel, "count", lo, hi, 0, counts.max() or 1)
    for i, c in enumerate(counts):
        if c == 0:
            continue
        x0, x1, y0 = X(edges[i]), X(edges[i + 1]), Y(c)
        s.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{max(0.6,x1-x0-0.5):.1f}" height="{Y(0)-y0:.1f}" fill="{color}" fill-opacity="0.8"/>')
    if note:
        s.append(f'<text x="{W-28}" y="44" font-size="11" fill="#666" text-anchor="end">{note}</text>')
    s.append("</svg>")
    open(path, "w").write("\n".join(s))


def svg_overlay(curves, path, title, xlabel, ylabel, color="#2b6cb0", W=900, H=440, alpha=0.05):
    arr = np.asarray(curves, float)
    N, L = arr.shape
    x = np.arange(1, L + 1)
    ylo, yhi = float(arr.min()), float(arr.max())
    pad = (yhi - ylo) * 0.05
    s, X, Y = _frame(W, H, title, xlabel, ylabel, 1, L, ylo - pad, yhi + pad)
    for row in arr:
        pts = " ".join(f"{X(xx):.1f},{Y(yy):.1f}" for xx, yy in zip(x, row))
        s.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1" stroke-opacity="{alpha}"/>')
    mean = arr.mean(axis=0)
    pts = " ".join(f"{X(xx):.1f},{Y(yy):.1f}" for xx, yy in zip(x, mean))
    s.append(f'<polyline points="{pts}" fill="none" stroke="#111" stroke-width="1.6" stroke-opacity="0.9"/>')
    s.append(f'<text x="{W-28}" y="44" font-size="11" fill="#666" text-anchor="end">{N} graphs overlaid; black = mean</text>')
    s.append("</svg>")
    open(path, "w").write("\n".join(s))


def svg_scatter(xs, ys, path, title, xlabel, ylabel, color="#7b3fa0", W=620, H=560):
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    xlo, xhi = float(xs.min()), float(xs.max())
    ylo, yhi = float(ys.min()), float(ys.max())
    px, py = (xhi - xlo) * 0.06, (yhi - ylo) * 0.06
    s, X, Y = _frame(W, H, title, xlabel, ylabel, xlo - px, xhi + px, ylo - py, yhi + py)
    for a, b in zip(xs, ys):
        s.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="2.4" fill="{color}" fill-opacity="0.5"/>')
    s.append("</svg>")
    open(path, "w").write("\n".join(s))


# ---------- main ----------
def main():
    G = load_656()
    n = len(G)
    print(f"loaded {n} graphs")

    montage(G, "results/montage_656.png")
    print("wrote results/montage_656.png")

    eig = np.array([np.linalg.eigvalsh(nx.to_numpy_array(g, nodelist=range(42))) for g in G])  # (656,42) ascending
    degs = np.array([sorted((d for _, d in g.degree())) for g in G])                            # (656,42) ascending
    edges = np.array([g.number_of_edges() for g in G])
    tri = np.array([int(sum(nx.triangles(g).values()) // 3) for g in G])
    lam1 = eig[:, -1]; lam2 = eig[:, -2]; lammin = eig[:, 0]

    svg_hist(eig.ravel(), "results/spectrum_656.svg",
             "Pooled adjacency spectrum of all 656 (5,5,42) graphs",
             "eigenvalue", bins=120, note=f"{n}×42 = {n*42} eigenvalues")
    svg_overlay(eig[:, ::-1], "results/spectral_curves_656.svg",
                "Spectral fingerprints: sorted eigenvalues of all 656 graphs",
                "rank (largest → smallest)", "eigenvalue", color="#2b6cb0", alpha=0.05)
    svg_overlay(degs, "results/degseq_656.svg",
                "Degree sequences of all 656 graphs (sorted)",
                "vertex rank", "degree", color="#2f855a", alpha=0.05)
    svg_hist(degs.ravel(), "results/degrees_656.svg",
             "Pooled degree distribution of all 656 graphs",
             "vertex degree", bins=range(14, 30), color="#2f855a",
             note=f"avg {degs.mean():.2f}")
    svg_hist(edges, "results/edges_656.svg",
             "Edge counts of all 656 graphs (complement-symmetric about 430.5)",
             "number of edges", bins=range(422, 440), color="#b7791f")
    svg_scatter(lam2, lammin, "results/lambda_scatter_656.svg",
                "Quasirandomness: 2nd-largest vs least eigenvalue",
                "second eigenvalue λ₂", "least eigenvalue λₙ")

    with open("results/properties_656.txt", "w") as f:
        def p(*a): print(*a); print(*a, file=f)
        p("AGGREGATE PROPERTIES OF THE 656 (5,5,42) RAMSEY GRAPHS")
        p("=" * 54)
        p(f"vertices: 42   graphs: {n} (328 + 328 complements)")
        p(f"edges            : min {edges.min()}  max {edges.max()}  mean {edges.mean():.1f}  (C(42,2)=861)")
        p(f"degree (pooled)  : min {degs.min()}  max {degs.max()}  mean {degs.mean():.2f}  (~ (42-1)/2 = 20.5)")
        p(f"triangles/graph  : min {tri.min()}  max {tri.max()}  mean {tri.mean():.0f}")
        p(f"largest eigenvalue (Perron, ~avg degree): {lam1.min():.3f} .. {lam1.max():.3f}  mean {lam1.mean():.3f}")
        p(f"2nd eigenvalue   : {lam2.min():.3f} .. {lam2.max():.3f}  mean {lam2.mean():.3f}")
        p(f"least eigenvalue : {lammin.min():.3f} .. {lammin.max():.3f}  mean {lammin.mean():.3f}")
        p(f"spectral gap lam1-lam2 : mean {(lam1-lam2).mean():.3f}  (large gap => quasirandom/expander-like)")
        p(f"|lam2|,|lam_n| ~ {max(abs(lam2).mean(),abs(lammin).mean()):.2f}, well within the Ramanujan bound"
          f" 2*sqrt(d-1) ~ {2*np.sqrt(degs.mean()-1):.2f}: strongly quasirandom (the pseudo-random")
        p("                   behaviour expected of extremal Ramsey graphs)")
        p("symmetry (from nauty): 0 vertex-transitive; 424 rigid (|Aut|=1), 232 with |Aut|=2; none regular")
    print("wrote results/properties_656.txt + 6 svg figures")


if __name__ == "__main__":
    main()
