"""在同一英文提示上的外部生成物中，选择一张图和一段视频。"""
from pathlib import Path
import hashlib
import itertools
import json
import sys
import urllib.request

import numpy as np
from human_law import ce, paired


SOURCES = {
    "image": ("BaiqiL/GenAI-Bench-1600", "e51e8a8070fadfbfe1f160436bf14e7664e87247",
              "a7e15e46786b64f5d3518d3450b2b5a86438f2b946e8d093dcaf0d5c5c094b1e"),
    "video": ("zhiqiulin/GenAI-Bench-800", "22bb97341224f58e0b080111b9c2f775999ffdaa",
              "8d32edb95da63ceef4c0db618770f50cbd5f69b2ff0f08fb9fe841de0c8d9558")
}
ETA = 1.5
PRIOR = 20.


def fetch(root, kind, allow):
    ds, revision, expected = SOURCES[kind]
    path = root / ("genai_" + kind + ".json")
    if not path.exists() and allow:
        url = f"https://huggingface.co/datasets/{ds}/resolve/{revision}/{path.name}"
        with urllib.request.urlopen(url, timeout=40) as r:
            raw = r.read(4_000_000)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("下载的评分表与锁定版本不同")
        root.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("评分表校验失败")
    rows = json.loads(raw)
    models = sorted(next(iter(rows.values()))["models"])
    out = {r["prompt"]: [r["models"][m] for m in models] for r in rows.values()}
    if len(out) != len(rows) or any(sorted(r["models"]) != models for r in rows.values()):
        raise ValueError("提示有重复或模型集合有变化")
    return models, out


def fold(text):
    return int.from_bytes(hashlib.sha256(("v10-genai|" + text).encode()).digest(), "big") % 5


def clean(row):
    return all(len(x) == 3 and all(type(t) is int and 1 <= t <= 5 for t in x) for x in row)


def read(root, allow=False):
    (images, im), (videos, vi) = (fetch(root, k, allow) for k in ("image", "video"))
    overlap = sorted(im.keys() & vi.keys())
    common = [x for x in overlap if clean(im[x]) and clean(vi[x])]
    folds = np.array([fold(x) for x in common])
    arrays = tuple(np.array([table[x] for x in common]) for table in (im, vi))
    stats = dict(image=images, video=videos, image_rows=len(im), video_rows=len(vi),
                 overlap=len(overlap), complete=len(common), folds=np.bincount(folds).tolist(),
                 train=int((folds < 3).sum()), test=int((folds >= 3).sum()),
                 votes_used=int(sum(x.size for x in arrays)))
    return tuple(z[folds < 3] for z in arrays), tuple(z[folds >= 3] for z in arrays), stats


def joint(z):
    """返回 J[提示, 先导模型, 先导回答, 交付模型, 最终回答]，末位先导模型代表未查。"""
    if z.ndim != 3 or z.shape[2] != 3 or z.dtype.kind not in "iu" or z.min() < 1 or z.max() > 5:
        raise ValueError("每个候选需要三条 1–5 整数评分")
    n, m, _ = z.shape
    count = np.eye(5)[z - 1].sum(2)
    freq = count / 3
    out = np.zeros((n, m + 1, 5, m, 5))
    out[:, m, 0] = freq
    out[:, :m] = freq[:, :, :, None, None] * freq[:, None, None, :, :]
    for f in range(m):
        second = (count[:, f, None] - np.eye(5)[None]) / 2
        out[:, f, :, f] = freq[:, f, :, None] * second
    assert out.min() >= 0
    assert np.max(abs(out.sum(-1) - out.sum(-1)[:, :, :, :1])) < 1.e-12
    return out


def loss(eta=ETA, scores=None):
    penalty = (4. - np.arange(5)) / 4. if scores is None else np.asarray(scores)
    a, b = penalty[:, None], penalty[None, :]
    l = (a + b) / 4 + np.maximum(a, b) / 2
    return np.expm1(eta * l) / eta if eta else l


def estimate(image, video, cost, prior=PRIOR):
    """每种历史和交付下的联合变换损失。零先验时等于训练组精确结算。"""
    n = len(image)
    m, k = image.shape[3], video.shape[3]
    if len(video) != n or not n or not np.isfinite(prior) or prior < 0:
        raise ValueError("样本数不匹配或先验有误")
    # 提示间混合必须晚于两模态的乘积。先分开求均值将丢失提示难度的相关性。
    left = (image @ cost).transpose(1, 2, 3, 0, 4).reshape(-1, n * 5)
    right = video.transpose(1, 2, 3, 0, 4).reshape(-1, n * 5)
    moments = (left @ right.T).reshape(m + 1, 5, m, k + 1, 5, k).transpose(0, 1, 3, 4, 2, 5) / n
    hidden = moments[m, 0, k, 0]
    if not prior:
        return moments
    def uniform(s):
        p = np.full((s + 1, 5), .2)
        p[s] = [1., 0., 0., 0., 0.]
        return p
    pseudo = uniform(m)[:, :, None, None] * uniform(k)[None, None]
    return (n * moments + prior * pseudo[..., None, None] * hidden) / (n + prior)


def threshold_menu(size):
    # 低于阈值时换到另一候选。0 与 5 分别对应全留与全换，索引从零开始。
    return [(i, np.where(np.arange(5) < t, a, i))
            for i, a, t in itertools.product(range(size), range(size), range(6))]


def threshold(table):
    m, k = table.shape[-2:]
    opts_i = threshold_menu(m)
    opts_v = threshold_menu(k)
    i, a = map(np.array, zip(*opts_i))
    j, b = map(np.array, zip(*opts_v))
    scores = np.zeros((len(i), len(j)))
    for s, t in itertools.product(range(5), repeat=2):
        scores += table[i[:, None], s, j, t, a[:, s, None], b[:, t]]
    u, w = np.unravel_index(scores.argmin(), scores.shape)
    return [(i[u], s, j[w], t, a[u, s], b[w, t]) for s, t in itertools.product(range(5), repeat=2)]


def solve(table):
    """穷举首检，对第二次检查与终端分别逆推。树以一组互斥完备的叶子表示。"""
    m, k = table.shape[-2:]
    index = table.reshape(*table.shape[:-2], m * k).argmin(-1)
    best = table.min((-1, -2))
    def leaf(i, s, j, t):
        a, b = divmod(index[i, s, j, t], k)
        return (i, s, j, t, a, b)
    def winner(plans):
        return min(plans, key=lambda tree: sum(table[r] for r in tree))
    fixed = [leaf(m, 0, k, 0)]
    single = winner([fixed] + [[leaf(i, s, k, 0) for s in range(5)] for i in range(m)]
                    + [[leaf(m, 0, j, t) for t in range(5)] for j in range(k)])
    both = winner([[leaf(i, s, j, t) for s, t in itertools.product(range(5), repeat=2)]
                   for i in range(m) for j in range(k)])
    second_v = best[:m, :, :k].sum(axis=3).argmin(axis=2)
    second_i = best[:m, :, :k].sum(axis=1).argmin(axis=0)
    adaptive = winner([[leaf(i, s, second_v[i, s], t) for s in range(5) for t in range(5)]
                       for i in range(m)] +
                      [[leaf(second_i[j, t], s, j, t) for t in range(5) for s in range(5)]
                       for j in range(k)])
    return dict(fixed=fixed, single=single, both=both, adaptive=adaptive, threshold=threshold(table))


def outcomes(image, video, tree, cost):
    """给定策略树，逐提示精确积分，只在观察分支求和。"""
    i, s, j, t, a, b = np.array(tree).T
    x = image[:, i, s, a]
    y = video[:, j, t, b]
    mass = x.sum(-1) * y.sum(-1)
    assert np.max(abs(mass.sum(-1) - 1.)) < 1.e-12
    shares = dict(image_seen=float((mass * (i == a)).sum(1).mean()),
                  video_seen=float((mass * (j == b)).sum(1).mean()),
                  both_seen=float((mass * ((i == a) & (j == b))).sum(1).mean()))
    return ((x @ cost) * y).sum((1, 2)), shares


def fit(train, prior=PRIOR, scores=None):
    image, video = map(joint, train)
    table = estimate(image, video, loss(ETA, scores), prior)
    neutral = estimate(image, video, loss(0., scores), prior)
    plans = solve(table)
    plans["neutral"] = solve(neutral)["adaptive"]
    fit_ce = {name: float(ce(sum(table[r] for r in tree), ETA)) for name, tree in plans.items()}
    assert fit_ce["adaptive"] <= min(fit_ce.values()) + 1.e-12
    return plans, fit_ce


def collect(root, fetch_files=False):
    train, test, coverage = read(root, fetch_files)
    plans, training = fit(train)
    image, video = map(joint, test)
    result = dict(coverage=coverage, training_ce=training,
                  trees={name: np.array(tree).tolist() for name, tree in plans.items()})
    for eta in (0., ETA):
        test_scores, shares = {}, {}
        for name, tree in plans.items():
            test_scores[name], shares[name] = outcomes(image, video, tree, loss(eta))
        result[str(eta)] = paired(test_scores, np.arange(len(image)), eta,
                                  [("adaptive", v) for v in plans if v != "adaptive"]
                                  + [("single", "fixed"), ("threshold", "fixed")], seed=761205)
        result["shares"] = shares
    return result


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1]), "--fetch" in sys.argv[2:]), allow_nan=False))
