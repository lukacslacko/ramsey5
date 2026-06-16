#!/usr/bin/env python3
"""Render Ramsey graphs to SVG (no matplotlib dependency).

Produces, for a (5,5,42) graph and the symmetric circulant (5,5,41):
 - an adjacency-matrix picture (red = an edge / "red" colour, blue = "blue" colour)
 - a circular chord diagram
so you can literally SEE the structureless texture of a critical (5,5,42) graph
versus the rotational symmetry of the circulant that falls one vertex short.
"""
import math
import networkx as nx


def svg_matrix(G, path, title, order=None, cell=11):
    n = G.number_of_nodes()
    order = order if order is not None else list(G.nodes())
    A = nx.to_numpy_array(G, nodelist=order)
    pad = 30
    W = pad * 2 + n * cell
    H = pad + 26 + n * cell + pad
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="monospace">',
         f'<rect width="{W}" height="{H}" fill="white"/>',
         f'<text x="{pad}" y="20" font-size="15" fill="#111">{title}</text>']
    y0 = pad + 26
    for i in range(n):
        for j in range(n):
            c = "#1a1a1a" if i == j else ("#d23b3b" if A[i][j] else "#cfe0f5")
            s.append(f'<rect x="{pad + j*cell}" y="{y0 + i*cell}" width="{cell}" height="{cell}" fill="{c}"/>')
    s.append(f'<text x="{pad}" y="{y0 + n*cell + 20}" font-size="12" fill="#555">'
             f'red = "red" colour class ({G.number_of_edges()} edges), '
             f'light = "blue" colour class; no monochromatic K5 either way</text>')
    s.append('</svg>')
    open(path, "w").write("\n".join(s))


def svg_circular(G, path, title, R=320):
    n = G.number_of_nodes()
    cx = cy = R + 50
    P = [(cx + R * math.cos(2 * math.pi * i / n - math.pi / 2),
          cy + R * math.sin(2 * math.pi * i / n - math.pi / 2)) for i in range(n)]
    nodes = list(G.nodes())
    idx = {v: i for i, v in enumerate(nodes)}
    W = 2 * (R + 50)
    H = W + 26
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="monospace">',
         f'<rect width="{W}" height="{H}" fill="white"/>',
         f'<text x="20" y="20" font-size="15" fill="#111">{title}</text>',
         f'<g transform="translate(0,26)">']
    for u, v in G.edges():
        x1, y1 = P[idx[u]]; x2, y2 = P[idx[v]]
        s.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="#d23b3b" stroke-width="0.8" stroke-opacity="0.45"/>')
    for x, y in P:
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#1a1a1a"/>')
    s.append('</g></svg>')
    open(path, "w").write("\n".join(s))


if __name__ == "__main__":
    # a representative (5,5,42) graph from McKay's set
    g42 = nx.from_graph6_bytes(open("data/r55_42some.g6").readline().strip().encode())
    # the unique circulant (5,5,41), naturally ordered -> shows circulant band structure
    c41 = nx.circulant_graph(41, [1, 2, 3, 5, 10, 13, 15, 16, 17, 19])

    svg_matrix(g42, "results/viz_matrix_42.svg",
               "(5,5,42) Ramsey graph  -  one of the 656 (McKay), as adjacency matrix")
    svg_matrix(c41, "results/viz_matrix_circulant41.svg",
               "Circulant (5,5,41) Ramsey graph  -  note the diagonal band structure")
    svg_circular(g42, "results/viz_circular_42.svg",
                 "(5,5,42) Ramsey graph  -  chord diagram (no symmetry: a 'hairball')")
    svg_circular(c41, "results/viz_circular_circulant41.svg",
                 "Circulant (5,5,41) Ramsey graph  -  chord diagram (41-fold rotational symmetry)")
    print("wrote results/viz_matrix_42.svg, viz_matrix_circulant41.svg,"
          " viz_circular_42.svg, viz_circular_circulant41.svg")
