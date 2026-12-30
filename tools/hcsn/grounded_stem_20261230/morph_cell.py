"""Direct morphology weights on source pixels, a second view and the original reader."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
from scipy import ndimage
import nine_cell as old
from hia_action import choose_receipt

oc = old.oc
P = json.loads((Path(__file__).resolve().parent/"morph_weights.json").read_bytes())
HEADS = (oc.MAIN, "without_theta", "static")
MODES = ("base", "frame", "clean", "shear", "two_views", "pooled", "native", "full")
MAIN = oc.MAIN+".full"
KEYS = [head+"."+arm for head in HEADS for arm in MODES]+["cautious"]
TYPES = tuple(P["observation_cost_percent"])


def canvas(x):
    if x.ndim != 2 or x.shape not in ((8, 8), (16, 16), (28, 28)) or x.dtype != np.uint8:
        raise ValueError("8, 16 or 28 square, white ink uint8")
    return np.pad(x, (28-len(x))//2)


def remove_dust(x):
    b = x >= P["ink"]
    labels, n = ndimage.label(b, np.ones((3, 3), bool))
    if n <= 1:
        return x
    sizes = np.bincount(labels.ravel())[1:]
    keep = np.r_[False, P["retain_ratio"]*sizes >= sizes.max()]
    support = ndimage.binary_dilation(keep[labels], structure=np.ones((3, 3), bool))
    return np.where(support, x, 0).astype("u1")


def shear(x):
    a = x.astype(float)
    y, z = np.indices(x.shape)
    if not a.any():
        return x.copy()
    dy = y-(a*y).sum()/a.sum()
    slope = -(a*dy*z).sum()/max(1., (a*dy*dy).sum())
    shift = np.clip(slope*P["slant_gain"], -P["slant_max"], P["slant_max"])
    b = ndimage.map_coordinates(a, (y, z-shift*dy), order=1, mode="grid-constant")
    return np.clip(np.rint(b), 0, 255).astype("u1")


def features(x):
    y, z = np.nonzero(x >= P["ink"])
    if not len(y):
        return np.zeros(len(TYPES)+2, dtype="i8")
    span = np.ptp(y)+1
    w = np.ptp(z)+1
    side = max(span, w)
    out = np.zeros(len(TYPES)+2, dtype="i8")
    for t in P["thresholds"]:
        ink = x >= t
        holes = ndimage.binary_fill_holes(ink) & ~ink
        comp, n = ndimage.label(holes)
        ys = []
        for k in range(1, n+1):
            rows = np.nonzero(comp == k)[0]
            if len(rows) >= P["min_hole_fraction"]*side*side:
                ys.append((rows.mean()+.5-y.min())/span)
        up = any(v < P["upper_centroid"] for v in ys)
        low = any(v > P["lower_centroid"] for v in ys)
        kind = ("double" if up and low else "upper" if up else "lower" if low
                else "center" if ys else "open")
        out[TYPES.index(kind)] += 1
    out[-2:] = (w < P["narrow_ratio"]*span, w > P["wide_ratio"]*span)
    return out


def factors(f):
    weights = np.array([P["observation_cost_percent"][k] for k in TYPES], dtype="i8")
    v = f[:, :-2] @ weights
    v[v.sum(1) == 0] = 300
    v[f[:, -2] > 0, 1] = 3*P["narrow_cost_percent"]
    v[f[:, -1] > 0, 1] = 3*P["wide_cost_percent"]
    return v


def ink8(q):
    return ((255*q.astype("i8")+8)//16).astype("u1")


def prepare(x):
    # Keep the exact count tile for the 8 x 8 native UCI input via round trip.
    a = canvas(x)
    c = remove_dust(a)
    base = (((x.astype("i8")*16+127)//255).astype("u1") if len(x) == 8 else old.tile(a))
    k = len(x)//8
    den = 255*k*k
    fixed = ((16*x.astype("i8").reshape(8,k,8,k).sum((1,3))+den//2)//den).astype("u1") if len(x) != 28 else frame28(x)
    return base, fixed, old.tile(c), old.tile(shear(c)), features(c), features(ink8(base))


def frame28(x):
    # Full-canvas pooling, no crop or additional padding.
    a = np.arange(9)[:, None]*7
    b = np.arange(29)[None, :]*2
    m = np.maximum(0, np.minimum(a[1:], b[:, 1:])-np.maximum(a[:-1], b[:, :-1]))
    return ((16*(m @ x.astype("i8") @ m.T)+6247)//12495).astype("u1")


def verify(costs, predictions):
    """Integer hi/lo readout for HIA, with exact reconstruction."""
    obs, prog = sha256(), None
    if costs.min() < 0 or costs.max() >= 2**32:
        raise ArithmeticError("outside two-limb readout")
    for cost, expected in zip(costs, predictions, strict=True):
        rows = [list(divmod(int(v), 65536)) for v in cost]
        receipt = choose_receipt(rows, [-65536, -1], -2**32, 1)
        if receipt["values"] != [int(expected), *(-cost).tolist()]:
            raise ArithmeticError("VM mismatch")
        if prog is not None and prog != receipt["program_sha256"]:
            raise ArithmeticError("inconsistent HIA program")
        prog = receipt["program_sha256"]
        obs.update(bytes.fromhex(receipt["input_sha256"]))
        obs.update(np.array(receipt["values"], dtype="<i8").tobytes())
    return dict(calls=len(costs), program=prog, outputs_sha256=obs.hexdigest())


def run(block):
    if not 0 < len(block) <= 48:
        raise ValueError("block size")
    b, f, c, s, raw, low = map(np.stack, zip(*(prepare(x) for x in block), strict=True))
    views = {key: oc.classify_block(x)[1] for key, x in
             (("base", b), ("frame", f), ("clean", c), ("shear", s))}
    native, pooled = factors(raw), factors(low)
    out, full = {}, {}
    for h in HEADS:
        costs = {k: v[h] for k, v in views.items()}
        pair = costs["base"]+costs["shear"]
        costs.update(two_views=pair, native=costs["base"]*native,
                     pooled=costs["base"]*pooled, full=pair*native)
        full[h] = costs["full"]
        for k, z in costs.items():
            out[h+"."+k] = oc.decisions(z)
    vm = verify(full[oc.MAIN], out[MAIN])
    z1, z2 = np.sort(full[oc.MAIN], axis=1)[:, :2].T
    margin = 100*(z2-z1) >= P["safe_gap_percent"]*z2
    same = (out[MAIN] == out["static.full"]) & (out[MAIN] == out["scan_theta.native"])
    out["cautious"] = np.where(margin & same, out[MAIN], -1)
    for key, v in out.items():
        view = {"frame": f, "clean": c, "shear": s}.get(key.split(".")[-1], b)
        v[view.max((1, 2)) == view.min((1, 2))] = -1
    return out, np.stack([raw, low], axis=1), vm


def predict(image, *, cautious=False):
    return int(run([np.asarray(image)])[0]["cautious" if cautious else MAIN][0])
