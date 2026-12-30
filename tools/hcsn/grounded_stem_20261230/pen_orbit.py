"""Geometry and protected score edits. No human data inputs are accepted here."""
import json
from pathlib import Path
import struct

import numpy as np

from tools.hcsn.grounded_stem_20261230 import pen_repair as m
from tools.hcsn.grounded_stem_20261230 import pen_repair_eval as repair


HERE = Path(__file__).resolve().parent
REF = repair.HERE
SLOT = struct.Struct("<B16sII")
Q = 1 << 16
ALL = 15
METRICS = ("h", "arc", "frechet", "area", "joint")
PRIMARY = "joint_pair_margin"


def legacy():
    repair.verify()
    source = json.loads((REF / "pen_repair_weights.json").read_bytes())
    rows = m.decode(b"".join(bytes.fromhex(s["added_hex"]) for s in source["lineages"]["h"]))
    if len(rows)!=32:
        raise ValueError("expected fixed 32 command failure centers")
    return rows, source


def arc(points):
    # Canonical arclength traversal of the observed normalized polygon.
    result = []
    for p in points:
        d = np.linalg.norm(np.diff(p, axis=0), axis=1)
        moving = np.r_[True, d>0]
        x = np.r_[0., d.cumsum()][moving]
        t = np.linspace(0., x[-1], 32)
        result.append(np.column_stack([np.interp(t, x, v[moving]) for v in p.T]))
    return np.array(result)


def area(points):
    # Unit oriented Pluecker coordinates. Rank-one traces use the projector
    # of their one time-domain column. Zero rank has a separate flag.
    p = points - points.mean(1, keepdims=True)
    a, b = p[:, :, 0], p[:, :, 1]
    w = a[:, :, None]*b[:, None, :] - b[:, :, None]*a[:, None, :]
    rows, cols = np.triu_indices(8, 1)
    wedge = w[:, rows, cols]
    magnitude = np.linalg.norm(wedge, axis=1)
    gram = p @ p.transpose(0,2,1)
    size = np.trace(gram, axis1=1, axis2=2)
    rank2 = magnitude > 1e-12 * size
    rank1 = ~rank2 & (size>0.)
    out = np.zeros((len(p), 28+64+1))
    out[rank2, :28] = wedge[rank2]/magnitude[rank2, None]
    out[rank1, 28:92] = gram[rank1].reshape(-1, 64)/size[rank1, None]
    out[size==0., -1] = 1.
    return out


def frechet(a, b):
    """Discrete bottleneck matching with endpoints fixed and no reversals."""
    prev = []
    for i in range(8):
        row = []
        for j in range(8):
            d = 2*m.mse(a[:, i], b[:, j])
            if not i and not j:
                row.append(d)
                continue
            ancestor = np.minimum(prev[j] if i else np.inf, row[-1] if j else np.inf)
            if i and j:
                ancestor = np.minimum(ancestor, prev[j-1])
            row.append(np.maximum(ancestor,d))
        prev = row
    return prev[-1]


def metric_tables(feat, centers):
    other = m.features(centers)
    a, b = feat[0], other[0]
    ar = m.mse(arc(a), arc(b)) / 4.
    fr = frechet(a, b) / 8.
    wa, wb = area(a), area(b)
    orient = np.maximum(0., 1-wa @ wb.T) / 2.
    # All three geometric costs are in [0,1]. Equal weights are fixed.
    geometric = dict(arc=ar, frechet=fr, area=orient, joint=(ar+fr+orient)/3)
    values = {k: np.rint(65536*d).astype("i8") for k,d in geometric.items()}
    values["h"] = m.distances(feat, other) @ m.WEIGHT["h"]
    if any(np.min(v)<0 or np.max(v)>10**7 for v in values.values()):
        raise ValueError("distance budget")
    return values


def pack(label, route, center, gain, scale):
    if not (0 <= label < 10 and (0<=route<=10 or route==ALL) and len(center)==16
            and max(center)<=100 and 0 <= gain < 1<<30 and 0 <= scale < 1<<32):
        raise ValueError("row budget")
    return SLOT.pack(int(label+16*route), center, int(gain), int(scale))


def unpack(data):
    if len(data)%SLOT.size or len(data)>800:
        raise ValueError("edit length")
    for tag, center, gain, scale in SLOT.iter_unpack(data):
        label, route = tag%16, tag//16
        pack(label, route, center, gain, scale)
        yield label, route, center, gain, scale


def route_ids(base):
    chosen = m.decide(base)
    return np.where(chosen < 0, 10, chosen)


def bonus(cost, gain, scale, margin):
    if margin:
        return np.maximum(0, gain-((cost*scale+Q-1)//Q))
    # Nearest protected opposing point, no use of its winning score.
    return gain*np.maximum(0,scale-cost)//max(1,scale)


def apply(scores, base, routes, cost, row, margin):
    label, route, _, gain, scale = row
    u = bonus(cost, gain, scale, margin)
    if route != ALL:
        u = np.where(routes == route, u, 0)
    scores[:,label] = np.maximum(scores[:,label], base[:,label]+u)


def coefficient(cost, allowed, gain, margin):
    if not len(cost):
        return (0 if margin else 1<<20), False
    if not margin:
        radius = int(cost.min())
        return radius, radius == 0
    need = np.maximum(gain-allowed, 0)
    if np.any((cost==0) & (need>0)):
        return 0, True
    d = np.maximum(1, cost)
    slope = int(np.max((need*Q+d-1)//d))
    return slope, slope >= 1<<32


def score(base, rows, metric, margin, count=32):
    out = base.copy()
    routes = route_ids(base)
    for index, row in enumerate(unpack(rows)):
        if index == count:
            break
        apply(out, base, routes, metric[:, index], row, margin)
    return out


def edit(base, y, archive, old, table, pair, margin):
    scores = base.copy()
    routes = route_ids(base)
    raw = bytearray()
    skipped = 0
    history = []
    n0 = len(m.BASE)
    for j, item in enumerate(old):
        g = j//8
        start, end = n0+720*g, n0+720*(g+1)
        idx = archive.index((item.label,item.center), start, end)
        label = item.label
        route = int(routes[idx]) if pair else ALL
        if j%8==0:
            beginning = m.decide(scores[:end]) == y[:end]
        correct = m.decide(scores[:end]) == y[:end]
        opposing = correct & (y[:end] != label)
        if pair:
            opposing &= routes[:end] == route
        gain = int(max(0, scores[idx].max()-base[idx,label])+256)
        available = scores[:end].max(1)[opposing]-base[:end,label][opposing]-1
        slope, reject = coefficient(table[:end,j][opposing], available, gain, margin)
        if reject:
            # Keeping the position inactive preserves the common 32-center budget.
            gain, slope, skipped = 0, 0, skipped+1
        new = pack(label, route, item.center, gain, slope)
        raw.extend(new)
        apply(scores, base, routes, table[:,j], next(unpack(new)), margin)
        updated = m.decide(scores[:end]) == y[:end]
        if np.any(correct & ~updated):
            raise ArithmeticError("protection violated")
        if (j+1)%8==0:
            history.append(dict(protected=int(beginning.sum()), fixed=int((updated & ~beginning).sum())))
    if len(raw) != 800 or not np.array_equal(score(base, raw, table, margin), scores):
        raise ValueError("replay")
    return dict(rows_hex=raw.hex(), bytes=len(raw), sha256=m.digest(raw), inactive=skipped,
                rehearsal=history)


def build():
    old, locked = legacy()
    episodes = [m.render(g,211237) for g in range(4)]
    if locked["episodes"] != [m.digest(b"".join(bytes([d])+p for d,p in rows)) for rows in episodes]:
        raise ValueError("wrong synthetic commands")
    archive = m.initial_anchors()+sum(episodes,[])
    target = np.array([c for c,_ in archive])
    f = m.features([p for _,p in archive])
    base = -(m.nearest(f) @ m.WEIGHT["h"])
    tables = metric_tables(f, [r.center for r in old])
    treatments = {}
    for metric in METRICS:
        for pair in (False,True):
            for margin in (False, True):
                name = metric+("_pair" if pair else "_all")+("_margin" if margin else "_nearest")
                treatments[name] = edit(base,target,archive,old,tables[metric],pair,margin)
    raw = bytes.fromhex(treatments["h_all_nearest"]["rows_hex"])
    replay = tuple(m.Row(c, p, s, b) for c,_,p,b,s in unpack(raw))
    if replay != old:
        raise ValueError("original row set not reproduced")
    return dict(primary=PRIMARY, treatments=treatments, commands=locked["episodes"],
                original_sha256=m.digest(m.encode(old)))


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, allow_nan=False))
