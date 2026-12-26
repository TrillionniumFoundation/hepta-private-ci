"""用连续输出校准两层 tanh 网络。仅返回唯一、可验证的单点修复。"""

import numpy as np


_STEP = 2.0 ** -20


def _increments(num, den):
    """把最小二乘估计投到已知的增量网格，保留可行的列。"""
    estimate = np.divide(num, den, out=np.zeros_like(num), where=den > 0)
    delta = np.rint(estimate / _STEP) * _STEP
    # 允许区间端点在生成时向最近的格点舍入。
    indices = np.flatnonzero((abs(delta) >= 0.04 - _STEP) &
                             (abs(delta) <= 0.12 + _STEP))
    return indices, delta[indices]


def solve(params, X, reference):
    p = {k: np.asarray(params[k], dtype=np.float64) for k in ("w1", "b1", "w2", "b2")}
    X = np.asarray(X, dtype=np.float64)
    ref = np.asarray(reference, dtype=np.float64)
    u = X @ p["w1"].T + p["b1"]
    h = np.tanh(u)
    w = p["w2"]
    r = ref - (h @ w.T + p["b2"])
    tol = 256 * np.finfo(float).eps * (1 + np.max(np.sum(abs(w), axis=1)))
    peaks = np.max(abs(r), axis=0)
    k = int(np.argmax(peaks))
    if not np.all(np.isfinite(peaks)) or peaks[k] <= 8 * tol:
        return None

    hits = []
    # 输出层改动只影响一列。把偏置视为常数特征。
    if np.count_nonzero(peaks > tol) == 1:
        f = np.column_stack((h, np.ones(len(h))))
        cols, d = _increments(r[:, k] @ f, np.sum(f * f, axis=0))
        errors = np.max(abs(f[:, cols] * d - r[:, k, None]), axis=0)
        for i in np.flatnonzero(errors <= tol):
            j = int(cols[i])
            if np.max(abs(f[:, j])) * _STEP <= 8 * tol:
                return None
            key, index = ("w2", (k, j)) if j < h.shape[1] else ("b2", (k,))
            hits.append((key, index, d[i]))

    # 隐层单点改动产生外积 Δh[:, j] * w[:, j]。投影筛选方向一致的单元。
    norms = np.sum(w * w, axis=0)
    dh = np.divide(r @ w, norms, out=np.zeros_like(h), where=norms > 0)
    err = np.max(abs(dh[:, :, None] * w.T - r[:, None, :]), axis=(0, 2))
    features = np.column_stack((X, np.ones(len(X))))
    for unit in np.flatnonzero(err <= 4 * tol):
        j = int(unit)
        target = np.clip(h[:, j] + dh[:, j], -1., 1.)
        # 逆 tanh 把问题化成单列线性回归。导数平方加权抑制饱和点的舍入误差。
        weights = (1 - target**2)**2
        du = np.arctanh(np.where(weights > 0, target, 0.)) - u[:, j]
        cols, d = _increments((weights * du) @ features, weights @ (features**2))
        f = features[:, cols]
        new_h = np.tanh(u[:, j, None] + f * d)
        predicted = (new_h - h[:, j, None])[:, :, None] * w[:, j]
        errors = np.max(abs(predicted - r[:, None, :]), axis=(0, 2))
        for i in np.flatnonzero(errors <= tol):
            sensitivity = np.max(abs(f[:, i]) * (1 - new_h[:, i]**2))
            if sensitivity * np.max(abs(w[:, j])) * _STEP <= 8 * tol:
                return None
            a = int(cols[i])
            key, index = ("w1", (j, a)) if a < X.shape[1] else ("b1", (j,))
            hits.append((key, index, d[i]))

    if len(hits) != 1:
        return None

    # 以原始矩阵运算顺序复核全部输出，只复制待修复张量。
    key, index, delta = hits[0]
    p[key] = p[key].copy()
    p[key][index] += delta
    restored = np.tanh(X @ p["w1"].T + p["b1"]) @ p["w2"].T + p["b2"]
    if np.max(abs(restored - ref)) <= tol:
        return key, index, float(p[key][index])
    return None
