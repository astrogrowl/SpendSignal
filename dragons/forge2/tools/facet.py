"""Plate pass: variational shape approximation (VSA) -> flatten -> merge coplanar faces.
Turns a smooth/lumpy AI mesh into chunky flat plates with crisp edges between them.
Operates on the active mesh object in a running Blender session (imported by prep.py)."""
import heapq
import numpy as np


def face_data(V, F):
    e1 = V[F[:, 1]] - V[F[:, 0]]
    e2 = V[F[:, 2]] - V[F[:, 0]]
    cr = np.cross(e1, e2)
    A = np.linalg.norm(cr, axis=1) / 2 + 1e-15
    N = cr / (2 * A[:, None])
    C = V[F].mean(1)
    return A, N, C


def adjacency(F):
    edges = {}
    for f, tri in enumerate(F):
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            edges.setdefault((min(a, b), max(a, b)), []).append(f)
    nb = [[] for _ in range(len(F))]
    for fs in edges.values():
        if len(fs) == 2:
            nb[fs[0]].append(fs[1])
            nb[fs[1]].append(fs[0])
    return nb


def vsa(V, F, K, iters=10, seed=0):
    A, N, C = face_data(V, F)
    nb = adjacency(F)
    rng = np.random.default_rng(seed)
    seeds = rng.choice(len(F), K, replace=False, p=A / A.sum())
    prox = N[seeds].copy()
    lab = np.full(len(F), -1)
    for it in range(iters):
        lab[:] = -1
        heap = []
        for k, s in enumerate(seeds):
            lab[s] = k
            for g in nb[s]:
                heapq.heappush(heap, (A[g] * np.sum((N[g] - prox[k]) ** 2), g, k))
        while heap:
            d, f, k = heapq.heappop(heap)
            if lab[f] >= 0:
                continue
            lab[f] = k
            for g in nb[f]:
                if lab[g] < 0:
                    heapq.heappush(heap, (A[g] * np.sum((N[g] - prox[k]) ** 2), g, k))
        # unreachable components: give them their own nearest-normal proxy
        miss = np.where(lab < 0)[0]
        if len(miss):
            lab[miss] = np.argmax(N[miss] @ prox.T, 1)
        # update proxies and pick new seeds (min-distortion face in each region)
        acc = np.zeros((K, 3))
        np.add.at(acc, lab, N * A[:, None])
        nrm = np.linalg.norm(acc, axis=1)
        ok = nrm > 1e-12
        prox[ok] = acc[ok] / nrm[ok, None]
        dist = A * np.sum((N - prox[lab]) ** 2, 1)
        order = np.lexsort((dist, lab))
        first = np.ones(len(order), bool)
        first[1:] = lab[order][1:] != lab[order][:-1]
        new_seeds = seeds.copy()
        new_seeds[lab[order][first]] = order[first]
        seeds = new_seeds
    # plane offsets
    pt = np.zeros((K, 3))
    wsum = np.zeros(K)
    np.add.at(pt, lab, C * A[:, None])
    np.add.at(wsum, lab, A)
    pt /= np.maximum(wsum, 1e-15)[:, None]
    d = np.sum(prox * pt, 1)
    return lab, prox, d


def flatten(V, F, lab, prox, d, lam=0.02, max_move=0.015, rounds=3):
    """Move each vertex onto the planes of the regions around it (least squares, regularised)."""
    V = V.copy()
    vf = [[] for _ in range(len(V))]
    for f, tri in enumerate(F):
        for v in tri:
            vf[v].append(lab[f])
    regs = [np.unique(r) for r in vf]
    for _ in range(rounds):
        V0 = V.copy()
        for v, rs in enumerate(regs):
            if len(rs) == 0:
                continue
            n = prox[rs]
            M = n.T @ n + lam * np.eye(3)
            b = n.T @ d[rs] + lam * V0[v]
            x = np.linalg.solve(M, b)
            mv = x - V0[v]
            L = np.linalg.norm(mv)
            if L > max_move:
                x = V0[v] + mv * (max_move / L)
            V[v] = x
    return V
