"""Post hoc diagnosis of three no-label pen edits through frozen optical transfer."""
import argparse
from dataclasses import dataclass
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse.linalg import splu

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/"optical_balance"))
import external as e
import balance as b
from decode import digest, recover, rasterize, PenHead
from pen_cell import encode
from pen_spectral import replay

T = b.t
FILES = {
    "pen_spectral.py": "284371bcc6b216132f25b114fbe2816ebdbf0e8efab1259cc2c5373ef3afff3a",
    "optical_balance/EXTERNAL.json": "66c2c0fd064e169c72439841f44aecfd31ea32bf8db22a3de52ed9551cd07ee0",
    "optical_lineage/PROTOCOL_ZH.md": "01959befe60d123ee75d8d700b465f9bf622822f6aed4d5a641d00c98c9c8454",
}
EDGES = ((0, 1), (1, 2), (2, 3), (0, 3))
SEEDS = (17, 41, 131)
VISIBLE = np.isin(np.arange(192) % 24, (8, 9))
SCENARIOS = ("optdigits_raw", "optdigits_balanced", "semeion_raw", "semeion_balanced")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path):
    return json.loads((ROOT/path).read_text())


def counts(y):
    return np.bincount(y.astype(int), minlength=10)


def rounded(x):
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    if isinstance(x, float):
        return float(f"{x:.10g}")
    return x


def authored(root):
    raw = (root/"fit_inputs.bin").read_bytes()
    check(digest(raw) == "02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b", "pen source")
    check(int.from_bytes(raw[8:12], "big") == 5999, "pen count")
    # Restrict to the coordinate tensor. The trailing class bytes are never parsed.
    pts = np.frombuffer(raw, "<f4", 5999*40, 20).reshape(5999, 8, 5)[:, :, :2]
    p = np.rint(50*(pts.astype(float)+1))/50-1
    h = encode(p, "paired")
    chain, proof = replay(p, h)
    for parent, step in zip(chain, proof):
        scores = h @ parent.w.T + parent.b
        win = scores.argmax(1)
        rival = np.where(parent.labels[None, :] != parent.labels[win, None], scores, -np.inf).max(1)
        distance = ((h-parent.w[win]/2)**2).sum(1)
        take = scores[np.arange(len(p)), win] - rival > distance/4
        check(int(take.sum()) == step["eligible"], "admission count")
        step["eligible_by_template_class"] = counts(parent.labels[win[take]]).tolist()
    return chain, proof


@dataclass
class RawScores:
    fit: np.ndarray
    query: np.ndarray


@dataclass
class Paths:
    bias: np.ndarray
    votes: dict
    field_sha: str


class Engine:
    def __init__(self, root, labels):
        self.labels = labels
        fit, opt = b.data(root)
        raw = (root/"semeion.data").read_bytes()
        check(digest(raw) == load("optical_balance/EXTERNAL.json")["source_digest"], "semeion data")
        sem = 16*(e.overlap(8) @ e.sample(raw) @ e.overlap(5).T)
        self.fit = T.embed(fit, "clock")
        self.query = np.concatenate([T.embed(opt, "clock"), T.embed(sem, "clock")])
        self.nbr, self.alpha = b.neighbors(self.query, self.fit)
        self.solver = splu(T.graph(self.fit))

    def scores(self, rasters):
        centers = T.embed(rasters, "clock")
        ids = np.repeat(self.labels, 2)
        return RawScores(T.scores(self.fit, centers, ids), T.scores(self.query, centers, ids))

    def propagate(self, table):
        return (self.alpha[:, :, None]*table[self.nbr]).sum(1)

    def infer(self, scores):
        bias, adjusted, _, _ = b.project(scores.fit)
        seeds = np.column_stack([T.probability(scores.fit), adjusted])
        values = self.solver.solve(seeds).astype("<f4")
        votes = {}
        for k, offset in enumerate((0, bias)):
            local = T.probability(scores.query+offset)
            remote = self.propagate(values[:, k*10:(k+1)*10])
            votes[k] = {
                "local": local.argmax(1), "remote": remote.argmax(1),
                "total": (.25*local+.75*remote).argmax(1),
            }
        return Paths(bias, votes, digest(values[:, 10:].tobytes()))

    def mixes(self, before, after, first, last):
        # Factor bits 1/2/4 select query scores, source scores, and shared class bias.
        rows = (before, after)
        votes = {}
        for k in (0, 1):
            corners = {}
            for ib, bias in enumerate((first.bias, last.bias)):
                off = bias if k else 0
                local = [T.probability(z.query+off) for z in rows]
                v = self.solver.solve(np.column_stack([T.probability(z.fit+off) for z in rows]))
                v = v.astype("<f4")
                remote = [self.propagate(v[:, j*10:(j+1)*10]) for j in (0, 1)]
                for iq, ix in itertools.product((0, 1), repeat=2):
                    score = .25*local[iq]+.75*remote[ix]
                    corners[iq+2*ix+4*ib] = score.argmax(1)
            check(np.array_equal(corners[0], first.votes[k]["total"]), "old corner")
            check(np.array_equal(corners[7], last.votes[k]["total"]), "new corner")
            votes[k] = corners
        return votes


def shift(points):
    return points.mean(1, keepdims=True)


def raster(points, labels):
    a, ids = rasterize(points, labels)
    check(np.array_equal(ids, np.repeat(labels, 2)), "template addresses")
    return a


def permutation(labels, active, seed, within):
    ordered = sorted(np.flatnonzero(active),
                     key=lambda i: digest(f"lineage-v1:{seed}:{i}".encode()))
    groups = [np.array([i for i in ordered if labels[i] == c], dtype=int) for c in range(10)]
    p = np.arange(len(labels))
    if within:
        for group in groups:
            p[group] = np.roll(group, 1)
    else:
        all_rows = np.concatenate(groups)
        p[all_rows] = np.roll(all_rows, max(map(len, groups)))
    check(np.array_equal(np.sort(p), np.arange(len(p))) and np.array_equal(active[p], active), "permutation")
    return p


def matched_mix(d, other, alpha):
    out = (1-alpha)*d+alpha*other
    for mask in (VISIBLE, ~VISIBLE):
        out[:, mask] *= np.linalg.norm(d[:, mask])/np.linalg.norm(out[:, mask])
    return out


def norms(d):
    return [float(np.linalg.norm(d)), float(np.linalg.norm(d[:, VISIBLE]))]


def control_paths(machine, old, new, p, q, r0, r1):
    labels = old.labels
    c, m = old.w/2, new.w/2
    d = m-c
    active = np.any(d != 0, axis=1)
    times = shift(q-p)
    shape = q-p-times
    scale = float(np.linalg.norm(shape))
    results = {}
    def candidate(key, delta, matched=True, cross=None):
        if matched:
            check(np.allclose(norms(delta), norms(d), atol=1e-10, rtol=0), "update length " + key)
        alt = PenHead("paired", c+delta, labels)
        z, report = recover(alt)
        pixels = raster(z, labels)
        results[key] = (machine.infer(machine.scores(pixels)),
                        {"delta_norms": norms(alt.w/2-c),
                         "shape_norm": float(np.linalg.norm((z-p)-shift(z-p))),
                         "clipped": report["clipped"], "cross_class_rows": cross})
    def geometry(key, z, matched=True):
        mass = float(np.linalg.norm((z-p)-shift(z-p)))
        if matched:
            check(abs(mass-scale) < 1e-10, "shape length")
        a = raster(z, labels)
        results[key] = (machine.infer(machine.scores(a)),
                        {"shape_norm": mass, "outside_unit": int((abs(z)>1+1e-12).sum()),
                         "different_old_pixels": int((a != r0).sum()),
                         "different_new_pixels": int((a != r1).sum())})
    # Unused columns cannot change decoded points. Recheck by actual extraction.
    for mask, ref, key in ((VISIBLE, q, "visible_only"), (~VISIBLE, p, "hidden_only")):
        temp = c.copy()
        temp[:, mask] = m[:, mask]
        z, _ = recover(PenHead("paired", temp, labels))
        check(np.array_equal(z, ref), key)
    geometry("translation", p+times, False)
    geometry("shape", p+shape)
    candidate("half", .5*d, False)
    candidate("reverse", -d)
    for seed in SEEDS:
        for within, prefix in ((True, "same"), (False, "cross")):
            idx = permutation(labels, active, seed, within)
            swapped = int(np.count_nonzero(labels[idx] != labels))
            candidate(prefix+"_"+str(seed), d[idx], cross=swapped)
            if seed == SEEDS[0]:
                geometry("shape_"+prefix, p+shape[idx])
                if not within:
                    for k in (1, 2, 3):
                        candidate(f"mix_{k}", matched_mix(d, d[idx], k/4))
    return results


def geometry_stats(old, new, p, q, a, b):
    d = (new.w-old.w)/2
    shape = q-p-shift(q-p)
    labels = old.labels
    diff = (a != b).reshape(810, 2, 8, 8)
    moved = np.any(d != 0, axis=1)
    def stats(mask):
        return {"templates": int(mask.sum()), "edited": int(moved[mask].sum()),
                "delta_norms": norms(d[mask]), "shape_norm": float(np.linalg.norm(shape[mask])),
                "total_xy_norm": float(np.linalg.norm(q[mask]-p[mask])),
                "changed_templates": int(np.any(diff[mask], axis=(1, 2, 3)).sum()),
                "changed_pixels": int(diff[mask].sum())}
    return {"all": stats(np.ones(len(d), bool)),
            "by_template_class": [stats(labels == k) for k in range(10)],
            "visible_energy_fraction": float(np.sum(d[:, VISIBLE]**2)/np.sum(d*d)),
            "visible_only_exact": True, "hidden_only_exact": True}


def generate(root):
    for name, expected in FILES.items():
        check(digest((ROOT/name).read_bytes()) == expected, "source "+name)
    check(e.identity() == load("optical_balance/LOCK.json"), "external lock")
    chain, proof = authored(root)
    machine = Engine(root, chain[0].labels)
    refs = load("optical_balance/DIAGNOSTIC.json")["arms"]
    points, rasters, scores, paths, recovery = [], [], [], [], []
    for g, head in enumerate(chain):
        p, stats = recover(head)
        a = raster(p, head.labels)
        s = machine.scores(a)
        bundle = machine.infer(s)
        if g in (0, 3):
            source = refs["literal_clock" if g == 0 else "inherited_clock"]
            check(bundle.field_sha == source["v_sha256"], "balanced field")
        points.append(p)
        rasters.append(a)
        scores.append(s)
        paths.append(bundle)
        recovery.append({**stats, "balanced_field": bundle.field_sha, "bias": bundle.bias.tolist()})
    effects = {}
    for i, j in EDGES:
        mixes = machine.mixes(scores[i], scores[j], paths[i], paths[j])
        leave = []
        for k in range(10):
            s = RawScores(scores[j].fit.copy(), scores[j].query.copy())
            s.fit[:, k] = scores[i].fit[:, k]
            s.query[:, k] = scores[i].query[:, k]
            leave.append(machine.infer(s))
        endpoints = (chain[i], chain[j], points[i], points[j], rasters[i], rasters[j])
        controls = control_paths(machine, *endpoints)
        geom = geometry_stats(*endpoints)
        effects[(i, j)] = (mixes, leave, controls, geom)
        print("Generated alternatives", i, j, flush=True)
    return proof, recovery, paths, effects


def stats(y, pred):
    correct = pred == y
    return {"correct": int(correct.sum()), "by_class": counts(y[correct]).tolist(),
            "predicted": counts(pred).tolist(), "prediction_sha256": digest(pred.astype("u1").tobytes())}


def transition(y, old, new):
    good, now = old == y, new == y
    fix = counts(y[now & ~good])
    loss = counts(y[good & ~now])
    return {"net": int((fix-loss).sum()), "repairs": int(fix.sum()), "losses": int(loss.sum()),
            "changes": int((old != new).sum()), "repairs_by_class": fix.tolist(),
            "losses_by_class": loss.tolist(), "class_net": (fix-loss).tolist()}


def shapley6(counts_at):
    x = np.asarray(counts_at)
    out = []
    for bit in (1, 2, 4):
        total = np.zeros(10, dtype=int)
        for k in range(8):
            if not k & bit:
                total += (2 if k.bit_count() in (0, 2) else 1)*(x[k+bit]-x[k])
        out.append(total)
    check(np.array_equal(np.sum(out, axis=0), 6*(x[7]-x[0])), "attribution sum")
    return np.asarray(out)


def component_scores(y, edge, k, sl):
    mixes, leave, _, _ = edge
    corners = []
    for idx in range(8):
        hit = mixes[k][idx][sl] == y
        corners.append(counts(y[hit]))
    parts = shapley6(corners)
    delta = []
    for scenario in leave:
        hit = scenario.votes[k]["total"][sl] == y
        delta.append(corners[-1]-counts(y[hit]))
    return {"corner_correct": [int(c.sum()) for c in corners],
            "shapley_numerator": parts.sum(1).tolist(),
            "shapley_numerator_by_class": parts.tolist(),
            "class_withdrawal_net": np.array(delta).sum(1).tolist(),
            "class_withdrawal_by_truth": np.array(delta).tolist()}


def scores(root, generated):
    proof, recovery, paths, edges = generated
    # All model variants are constructed before parsing either test-label column.
    optical = T.labels((root/"optdigits.tes").read_bytes(), 1797)
    semeion = e.truth((root/"semeion.data").read_bytes())
    refs = load("optical_balance/DIAGNOSTIC.json")["arms"]
    held = load("optical_balance/EXTERNAL.json")["models"]["clock"]
    report = {"source_sha256": {**FILES, "lineage.py": digest((HERE/"lineage.py").read_bytes())},
              "diagnostic_only": True, "trace": proof, "recovered": recovery, "panels": {}}
    mechanisms = {"shapley_denominator": 6, "factor_order": ["query", "source", "offset"],
                  "motion": {f"{i}{j}": entry[3] for (i,j), entry in edges.items()}, "panels": {}}
    controls = {"scenario_order": list(SCENARIOS), "seeds": list(SEEDS), "edges": {}}
    for (i, j), (_, _, variants, _) in edges.items():
        controls["edges"][f"{i}{j}"] = {
            name: {**params, "correct": [], "changed_vs_child": [], "net_by_class_vs_old": []}
            for name, (_, params) in variants.items()}
    for pos, name in enumerate(SCENARIOS):
        k = pos % 2
        y, sl = ((optical, slice(0, 1797)) if pos < 2 else (semeion, slice(1797, None)))
        entry = {"support": counts(y).tolist(), "generations": [], "changes": {}}
        for g, bundle in enumerate(paths):
            values = {layer: stats(y, pred[sl]) for layer, pred in bundle.votes[k].items()}
            if g in (0, 3):
                if pos < 2:
                    record = refs["literal_clock" if g == 0 else "inherited_clock"]["graph"]
                else:
                    record = held["literal" if g == 0 else "source"]
                check(values["total"]["correct"] == record["after" if k else "before"], "endpoint count")
                check(values["total"]["by_class"] == record["new_by_class" if k else "old_by_class"],
                      "endpoint class count")
                if k:
                    check(values["total"]["prediction_sha256"] == record["predictions"], "balanced labels")
            entry["generations"].append(values)
        components = {}
        for (i, j), edge in edges.items():
            key = f"{i}{j}"
            old = paths[i].votes[k]["total"][sl]
            new = paths[j].votes[k]["total"][sl]
            entry["changes"][key] = transition(y, old, new)
            components[key] = component_scores(y, edge, k, sl)
            for key2, (model, _) in edge[2].items():
                z = model.votes[k]["total"][sl]
                item = controls["edges"][key][key2]
                item["correct"].append(int((z == y).sum()))
                item["changed_vs_child"].append(int((z != new).sum()))
                item["net_by_class_vs_old"].append(transition(y, old, z)["class_net"])
        report["panels"][name] = entry
        mechanisms["panels"][name] = components
    return {"RESULTS.json": report, "MECHANISMS.json": mechanisms, "CONTROLS.json": controls}


def output(reports, dest):
    if dest:
        dest.mkdir()
    for name, report in reports.items():
        raw = (json.dumps(rounded(report), sort_keys=True, indent=1, allow_nan=False)+"\n").encode()
        if dest:
            with (dest/name).open("xb") as f:
                f.write(raw)
        else:
            check(raw == (HERE/name).read_bytes(), "unexpected results "+name)
    print("Verified lineage, optical replay, interventions and attribution identities.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--new-dir", type=Path)
    args = parser.parse_args()
    output(scores(args.data, generate(args.data)), args.new_dir)
