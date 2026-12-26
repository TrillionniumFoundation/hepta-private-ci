"""只用本例参数推断单处修复。没有足够的定位证据时返回 None。"""

import numpy as np


_STEP = 1 << 20
_LO, _HI = 41944, 125829  # ceil(.04 * 2**20), floor(.12 * 2**20)
_LIMIT = {"w1": .59, "b1": .20, "w2": .41, "b2": .14}
_MARGIN = .005001  # 给近似上界留出舍入余量
_GRIDS = tuple(sorted({2**i for i in range(20)} | {10**i for i in range(1, 11)}))


def _on_grid(x, q):
    if q == -1:
        return x.astype(np.float32).astype(np.float64) == x
    v = x * q
    return np.abs(v - np.rint(v)) <= 2e-10 + q * 6e-16


def _lattice(a):
    """查找仅有一个例外的公共格点或 float32 精度。短向量须有其他张量佐证。"""
    found = {}
    for q in (*_GRIDS, -1):
        missed = {k: np.flatnonzero(~_on_grid(x, q)) for k, x in a.items()}
        for k, idx in missed.items():
            if k in found or idx.size != 1:
                continue
            if k == "b2" and sum(t.size <= 1 for t in missed.values()) < 3:
                continue
            found[k] = (int(idx[0]), q)
    return found


def _rank_repair(x, cap):
    """若原矩阵低秩，单点扰动通常会把两个坐标轴分别加入列空间、行空间。
    通过投影对角元找坐标，再由降秩条件 delta * pinv(x)[j,i] = 1 求扰动。
    """
    u, s, vt = np.linalg.svd(x, full_matrices=False)
    r = int(np.count_nonzero(s > max(2e-5, s[0] * 1e-9)))
    if not r:
        return None
    cols = []
    for basis in (u[:, :r], vt[:r].T):
        lev = np.sum(basis * basis, axis=1)
        ids = np.flatnonzero(lev > 1 - 1e-6)
        if ids.size == 0 or (r < len(lev) and ids.size != 1):
            return None
        cols.append(ids)
    if r == min(x.shape) and x.shape[0] == x.shape[1]:
        return None
    proposals = []
    for i in cols[0]:
        for j in cols[1]:
            inv = np.dot(u[i, :r] / s[:r], vt[:r, j])
            if abs(inv) < 8:
                continue
            d = 1. / inv
            if not .03995 <= abs(d) <= .12005 or abs(x[i, j] - d) > cap:
                continue
            g = np.sign(d) * np.clip(np.rint(abs(d) * _STEP), _LO, _HI) / _STEP
            proposals.append((int(i), int(j), float(x[i, j] - g), abs(d - g)))
    # 满行秩或满列秩时，一个轴上的所有位置都可能，要求网格精确消歧。
    if r == min(x.shape):
        proposals = [p for p in proposals if p[3] < 1e-10]
    if len(proposals) == 1:
        return proposals[0][:3]
    return None


def _outlier(x):
    """在全张量、行、列中比较去掉最大项后的均方根。符号与隐藏层顺序无关。"""
    z = np.abs(x)
    groups = [z.reshape(1, -1)]
    if z.ndim == 2:
        groups.extend((z, z.T))
    hits = set()
    for g in groups:
        n = g.shape[1]
        if n < 32:
            continue
        j = g.argmax(axis=1)
        v = g[np.arange(len(g)), j]
        other = np.maximum(0., np.sum(g * g, axis=1) - v * v)
        error = np.sqrt(other / (n - 1))
        for i in np.flatnonzero((v > 10 * error) & (v >= .032)):
            if g is groups[0]:
                hits.add(int(j[i]))
            elif g is z:
                hits.add(int(i * n + j[i]))
            else:
                hits.add(int(j[i] * z.shape[1] + i))
    if len(hits) == 1:
        return hits.pop()
    return None


def _estimate(x, key, flat, cap, q, rare):
    """在合法增量上用零均值正态先验，取使期望绝对误差最小的加权中位数。"""
    y = float(x.flat[flat])
    grid = np.arange(_LO, _HI + 1, dtype=float) / _STEP
    old = np.concatenate((y - grid[::-1], y + grid))
    old = old[np.abs(old) <= cap]
    if q is not None:
        old = old[_on_grid(old, q)]
    if not old.size:
        return None
    if old.size == 1:
        return float(old[0]), 1.
    if key == "b2":
        sigma = .55 * cap
    else:
        groups = [x.ravel()]
        if x.ndim == 2:
            i, j = divmod(flat, x.shape[1])
            groups.extend(v for v in (x[i], x[:, j]) if v.size >= 32)
        rms = [np.sqrt(max(0., np.sum(g * g) - y*y) / (g.size - 1)) for g in groups]
        sigma = min(rms) if rare else np.mean(rms)
    sigma = max(sigma, 1e-5)
    w = -.5 * (old / sigma)**2
    w = np.exp(w - w.max())
    w /= w.sum()
    best = old[np.searchsorted(np.cumsum(w), .5)]
    gain = 1. - np.sum(w * np.abs(old - best)) / np.sum(w * np.abs(old - y))
    if gain >= .35:
        return float(best), float(gain)
    return None


def solve(params):
    """返回 (张量名, C 顺序的坐标元组, 新绝对值)，不改写传入的参数。"""
    a = {k: np.asarray(params[k], dtype=np.float64) for k in _LIMIT}
    grids = _lattice(a)
    candidates = []
    for key, x in a.items():
        cap = _LIMIT[key] + _MARGIN
        beyond = np.flatnonzero(np.abs(x) > cap)
        if len(beyond) > 1:
            continue
        rare = _outlier(x)
        idx, q = grids.get(key, (None, None))
        if beyond.size:
            if idx is not None and idx != beyond[0]:
                continue
            idx = int(beyond[0])
        if x.ndim == 2:
            rank = _rank_repair(x, cap)
            if rank is not None:
                i, j, v = rank
                if (idx is None or idx == i * x.shape[1] + j) and (
                        q is None or _on_grid(np.float64(v), q)):
                    candidates.append((5, 1., key, (i, j), v))
                    continue
        if idx is None:
            idx = rare
        if idx is None:
            continue
        est = _estimate(x, key, idx, cap, q, rare == idx)
        if est is None:
            continue
        val, gain = est
        if q is not None:
            strength = 4 if gain == 1. else 3
        else:
            strength = 2 if beyond.size else 1
        coord = tuple(int(i) for i in np.unravel_index(idx, x.shape))
        candidates.append((strength, gain, key, coord, val))
    if not candidates:
        return None
    # 两个张量同时有证据时优先确定性约束，再按相对误差改善排序。
    return max(candidates)[2:]
