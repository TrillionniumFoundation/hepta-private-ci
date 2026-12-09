"""Independent finite-population and confidence-price audit of the 410/150 gate."""

import csv
import hashlib
import io
import json
import math
import sys
import tarfile
import traceback
from collections import Counter
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
from pathlib import Path

BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
OWNER = BASE / "full-three-stage-156-v1/joint-head-control-v1"
STUDY = OWNER / "absolute-frozen-encoder-risk-560-v1"
GATE = STUDY / "strict410-plus-native150-v1"
STRICT = (
    BASE / "full-tree-edge-chords-93d03-v3/strict410-learned-codebook-evaluation-v1"
)
POST = Path(
    "/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/proper-learning-kaggle-qualification-readback-v1/retained/original-data/qualification/POSTERIOR.json"
)
PIN = "7c372fba287fa00fca283469a46fadbb5350de7e624c32b0143d4f3738c8bb64"
COLUMNS = ("R", "R_upper", "W", "W_upper")
METHODS = {
    b + "/" + a
    for b in ("train", "external64")
    for a in (
        "learned_atom",
        "learned_distribution",
        "constant_atom",
        "constant_distribution",
    )
}
getcontext().prec = 110
TOL = D("1e-78")
PAD = D("1e-23")


def need(cond, label):
    if not cond:
        raise ValueError(str(label))


def fileb(p, expected=None):
    need(p.resolve(strict=True) == p and p.is_file(), p)
    x = p.read_bytes()
    if expected is not None:
        need(hashlib.sha256(x).hexdigest() == expected, "hash " + p.name)
    return x


def rat(pair):
    return F(int(pair[0]), int(pair[1]))


def d(x):
    q = F(x)
    return D(q.numerator) / q.denominator


def split(l, h, x):
    need(l <= h, "support")
    return sorted((l, h, x))[1]


def near(a, b, label, tol=TOL):
    err = abs(a - D(b))
    need(err < tol, (label, str(err), str(a), str(b)))
    return err


def h(x, b):
    return 1 / (1 / x + b)


def tangent(x, a, b):
    return (x + b * a * a) / (1 + b * a) ** 2


def psi(y):
    # Positive power series for -log(1-y)-y, with geometric omitted-tail bound.
    need(0 < y <= D(".7") + D("1e-90"), "positive predictable price")
    p = y * y
    out = D(0)
    k = 2
    while True:
        out += p / k
        k += 1
        p *= y
        if p / (k * (1 - y)) < D("1e-102"):
            return out


def strict_scores(groups):
    raw = fileb(
        STRICT / "ALL_3280_SCORES.csv",
        "ae69ca57efa39716e39e5137c9527769d134ec04f6ca618e7dedc245761e75db",
    )
    reg = json.loads(
        fileb(
            STRICT / "RESULT.json",
            "ee9399852ea6718876ebc2a4654365671eb14c429b08bfc912851b63d2af37e1",
        )
    )
    entries = list(csv.DictReader(io.StringIO(raw.decode("utf8"))))
    need(len(entries) == 3280, "strict rows")
    acc = {k: [F(0)] * 4 for k in METHODS}
    sets = {k: set() for k in METHODS}
    folds = {}
    counts = Counter()
    for row in entries:
        ix = int(row["index"])
        key = row["codebook"] + "/" + row["arm"]
        gr = groups[ix]
        need(
            key in METHODS
            and 0 <= ix < 560
            and ix not in sets[key]
            and int(row["credits"]) == 140,
            "strict address",
        )
        fold = int(row["fold"])
        need(0 <= fold < 4 and folds.setdefault(ix, fold) == fold, "fold")
        need(
            gr["group_id"] == row["group"]
            and int(row["mask"]) == int(gr["group_id"].split("-")[1]),
            "fixed public group",
        )
        w = rat(gr["input_mass"])
        need(w == F(row["prior"]), "strict prior")
        vals = list(map(F, (row[c] for c in COLUMNS)))
        need(
            0 <= vals[0] <= vals[1] <= 2 and 0 < vals[2] <= vals[3] <= 1,
            "strict exact interval domain",
        )
        for j in range(4):
            acc[key][j] += w * vals[j]
        sets[key].add(ix)
    selected = next(iter(sets.values()))
    need(
        len(selected) == 410 and all(v == selected for v in sets.values()),
        "complete exact gate",
    )
    mass = sum(rat(groups[ix]["input_mass"]) for ix in selected)
    for name, x in acc.items():
        q = reg["all"][name + "/all"]
        need(
            q["groups"] == 410 and F(q["prior"]) == mass and q["credits"] == 140,
            "strict prior witness",
        )
        for j, (kind, end) in enumerate(
            [("R", "lower"), ("R", "upper"), ("W", "lower"), ("W", "upper")]
        ):
            need(x[j] == F(q[kind][end]) * mass, "strict interval aggregate")
    counts.update(folds.values())
    return selected, acc, mass, dict(counts)


def go():
    arc = GATE / "WHOLE-560-GATED-PORTFOLIO.tar.xz"
    initial = fileb(arc, PIN)
    names = {"PLAN.json", "combine.py", "reader-0.py", "HYBRID-RESULT.json"} | {
        f"RESULT-{i}.json" for i in range(4)
    }
    sheets = {}
    pins = {}
    with tarfile.open(fileobj=io.BytesIO(initial), mode="r:xz") as tf:
        for m in tf:
            need(
                m.isreg() and m.name in names and m.name not in sheets,
                "unique included witness",
            )
            z = tf.extractfile(m).read()
            need(z == fileb(GATE / m.name), "original/archive " + m.name)
            sheets[m.name] = z
            pins[m.name] = hashlib.sha256(z).hexdigest()
    need(set(sheets) == names, "archive contents")
    orig = json.loads(sheets["HYBRID-RESULT.json"])
    groups = json.loads(
        fileb(POST, "c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23")
    )["groups"]
    need(
        len(groups) == 560
        and len({g["group_id"] for g in groups}) == 560
        and sum(rat(g["input_mass"]) for g in groups) == 1,
        "560 priors",
    )
    strict, strictvals, sm, folds = strict_scores(groups)
    sem = json.loads(
        fileb(
            OWNER
            / "encoder-trained-across-inputs-v1/trained/FROZEN-560-PREDICTIONS.json"
        )
    )
    seen = set()
    fallback_cost = F()
    mass = F()
    cluster_n = 0
    widths = []
    risk_error = F()
    # Each row contains weighted mean, normalized quadratic variation, maximum jump.
    channel = [[] for _ in range(4)]
    max_z_width = F()
    n_bounds = 0
    raw_sizes = Counter()
    for shard in range(4):
        sheet = json.loads(sheets[f"RESULT-{shard}.json"])
        need(sheet["shard"] == shard, "shard address")
        errs = {i: (n, F(e)) for i, n, e in sheet["group_errors"]}
        ns = 0
        for rec in sheet["records"]:
            i = rec["i"]
            need(0 <= i < 560 and i not in seen | strict, "disjoint gate")
            seen.add(i)
            group = groups[i]
            p = rat(group["input_mass"])
            n = math.ceil(4096 * p)
            native = json.loads(fileb(STUDY / f"shard-{shard}/group-{i:03d}.json"))
            old = json.loads(
                fileb(
                    OWNER
                    / f"encoder-trained-across-inputs-v1/fresh-deployed/group-{i:03d}.json"
                )
            )
            option = rec["option"]
            need(
                option
                == native["option"]
                == sem[i]["choices"]["encoder"]
                == old["choices"]["encoder"]
                and 0 <= option < 9,
                "old fixed encoder choice",
            )
            need(
                i == native["index"] == old["id"]
                and rat(rec["mass"]) == rat(native["prior"]) == rat(old["prior"]) == p,
                "fallback prior",
            )
            need(
                group["public_sha256"]
                == native["public_sha256"]
                == rec["public_sha256"]
                and old["group"] == group["group_id"],
                "fallback public input",
            )
            need(
                rec["archive_sha256"] == native["archive"]["sha256"]
                and rec["old_encoder_scores"] == old["scores"]["encoder"],
                "raw identity / predictable frozen centers",
            )
            depth, credits = ((0, 65), (3, 140), (3, 155))[option // 3]
            need(
                old["scores"]["encoder"]["credits"] == credits
                and rec["risk_center"]
                == native["center"]
                == old["scores"]["encoder"]["R_RB"],
                "frozen risk center or cost",
            )
            b = F(depth, 16)
            fee = F(190 - credits, 760)
            zl = 1 / (F(2) + fee)
            zh = 1 / (F(1) + fee)
            # solve G(anchor)=1/U and project to the terminal z range
            anchor = split(zl, zh, 1 / (F(old["scores"]["encoder"]["U_RB_plugin"]) - b))
            ranges = [(F("-0.5000000001"), F("2.0000000001"))] * 2 + [
                (h(zl, b), h(zh, b)),
                (tangent(zl, anchor, b), tangent(zh, anchor, b)),
            ]
            centers = [
                split(*ranges[j], F(native["center"]) if j < 2 else h(anchor, b))
                for j in range(4)
            ]
            weight = p / n
            need(
                len(rec["data"])
                == len(native["scores"])
                == n
                == native["n"]
                == errs[i][0],
                "paired cluster population",
            )
            sums = [F() for _ in range(4)]
            variation = [F() for _ in range(4)]
            group_error = F()
            for j, ((idx, r, z), (idx2, ro, _)) in enumerate(
                zip(rec["data"], native["scores"], strict=True)
            ):
                need(
                    idx == j == idx2 and len(z) == 2 and len(r) == 2,
                    "cluster addresses",
                )
                rr = tuple(map(F, r))
                zz = [tuple(map(F, v)) for v in z]
                need(all(zl <= x <= y <= zh for x, y in zz), "two z supports")
                max_z_width = max(max_z_width, *(v[1] - v[0] for v in zz))
                widths.append(rr[1] - rr[0])
                group_error = max(group_error, abs(F(ro) - rr[0]), abs(F(ro) - rr[1]))
                lo = [sum(h(v[k], b) for v in zz) / 2 for k in (0, 1)]
                hi = [sum(tangent(v[k], anchor, b) for v in zz) / 2 for k in (0, 1)]
                need(lo[0] <= hi[0] and lo[1] <= hi[1], "Jensen <= frozen tangent")
                for k, (left, right) in enumerate((rr, rr, lo, hi)):
                    low, high = ranges[k]
                    need(low <= left <= right <= high, "bounded observation")
                    sums[k] += (left, right)[k % 2]
                    variation[k] += (
                        max(abs(left - centers[k]), abs(right - centers[k])) ** 2
                        / (high - low) ** 2
                    )
                n_bounds += 3
            need(errs[i][1] == group_error, "all native scalar vs interval errors")
            for k, (low, high) in enumerate(ranges):
                channel[k].append(
                    (weight * sums[k], variation[k], weight * (high - low))
                )
            mass += p
            fallback_cost += p * credits
            ns += n
            raw_sizes[credits] += 1
            risk_error = max(risk_error, group_error)
        need(
            ns == sheet["clusters"]
            and sheet["decoded_media"] == 8 * ns
            and set(errs) == {r["i"] for r in sheet["records"]},
            "complete per-shard",
        )
        cluster_n += ns
    need(
        seen == set(range(560)) - strict
        and sm == F(2617, 6000)
        and mass == F(3383, 6000)
        and cluster_n == 2407,
        "all observed routing",
    )
    need(
        tuple(
            map(F, [orig[k] for k in ("covered_cost", "fallback_cost", "whole_cost")])
        )
        == (140 * sm, fallback_cost, 140 * sm + fallback_cost),
        "three exact costs",
    )
    need(
        [
            orig[k]
            for k in (
                "all_conditions",
                "strict_conditions",
                "fallback_conditions",
                "fallback_clusters",
                "fallback_paths",
                "fallback_media",
            )
        ]
        == [560, 410, 150, 2407, 4814, 19256],
        "source population",
    )
    wager_values = []
    ends = []
    err = D(0)
    for k, stratum in enumerate(channel):
        mean = d(sum(x[0] for x in stratum))
        scale = max(x[2] for x in stratum)
        org = orig["endpoints"][k]
        err = max(err, near(mean, org["mean"], "pre-price statistic"))
        wagers = []
        for j, frac in enumerate([F(1, 20), F(1, 10), F(1, 5), F(2, 5), F(7, 10)]):
            lam = frac / scale
            # Different arithmetic. Group repeated jumps and apply the convergent series only once per distinct jump.
            buckets = {}
            for _, v, cap in stratum:
                buckets[cap] = buckets.get(cap, F(0)) + v
            penalty = sum(d(v) * psi(d(lam * cap)) for cap, v in buckets.items())
            rad = (D(400).ln() + penalty) / d(lam) + PAD
            ref = org["wagers"][j]
            need(F(ref["fraction"]) == frac, "registered candidate wager")
            err = max(
                err,
                near(d(lam), ref["lambda"], "actual price"),
                near(rad, ref["radius"], "whole radius"),
            )
            wagers.append(rad)
        chosen = min(range(5), key=wagers.__getitem__)
        val = mean + (-1 if k % 2 == 0 else 1) * wagers[chosen]
        err = max(err, near(val, org["endpoint"], "confidence endpoint"))
        ends.append(val)
        wager_values.append(
            {
                "selected_fraction": [".05", ".1", ".2", ".4", ".7"][chosen],
                "mean": str(mean),
                "radius": str(wagers[chosen]),
                "endpoint": str(val),
            }
        )
    for observed, reported in zip(
        ends,
        orig["fallback_R_contribution"] + orig["fallback_W_contribution"],
        strict=True,
    ):
        err = max(err, near(observed, reported, "original four fallback limits"))
    policies = {}
    need(set(orig["policies"]) == METHODS, "eight policies")
    for key, pieces in strictvals.items():
        x = [ends[j] + d(pieces[j]) + (-PAD if j % 2 == 0 else PAD) for j in range(4)]
        y = [D(1) / x[3] - PAD, D(1) / x[2] + PAD]
        ref = orig["policies"][key]
        cap = {
            name: (
                "passes"
                if x[1] <= D(name)
                else "fails"
                if x[0] > D(name)
                else "unresolved"
            )
            for name in ("0.65", "0.70")
        }
        need(ref["caps"] == cap, "two cap decisions")
        for list1, list2 in (
            (x[:2], ref["whole_R"]),
            (x[2:], ref["whole_W"]),
            (y, ref["whole_U"]),
            (
                [d(pieces[j]) + (-PAD if j % 2 == 0 else PAD) for j in (0, 1)],
                ref["strict_R_contribution"],
            ),
            (
                [d(pieces[j]) + (-PAD if j % 2 == 0 else PAD) for j in (2, 3)],
                ref["strict_W_contribution"],
            ),
        ):
            for sample, reported in zip(list1, list2, strict=True):
                err = max(err, near(sample, reported, "router policy arithmetic"))
        policies[key] = {
            "R": list(map(str, x[:2])),
            "U": list(map(str, y)),
            "W": list(map(str, x[2:])),
            "caps": cap,
        }
    need(fileb(arc, PIN) == initial, "final source bytes")
    return {
        "status": "passed_complete_independent_gate_and_prices",
        "archive_sha256": PIN,
        "archive_members": pins,
        "strict_rows": 3280,
        "fixed_posterior_sha256": "c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23",
        "strict_csv_sha256": "ae69ca57efa39716e39e5137c9527769d134ec04f6ca618e7dedc245761e75db",
        "strict_covered_mass": str(sm),
        "native_fallback_mass": str(mass),
        "strict_conditional_folds": folds,
        "fallback_groups_by_cost": dict(raw_sizes),
        "clusters": cluster_n,
        "original_input_intervals_checked": n_bounds,
        "original_native_R_reference_max_difference": str(risk_error),
        "maximum_terminal_z_interval_width": str(max_z_width),
        "maximum_cluster_R_interval_width": str(max(widths)),
        "whole_cost": str(140 * sm + fallback_cost),
        "strict_cost": str(140 * sm),
        "native_cost": str(fallback_cost),
        "four_endpoints_twenty_prices": wager_values,
        "eight_policies": policies,
        "largest_difference_from_original": str(err),
        "threshold": str(TOL),
        "input_read_scope": "From exact prepared prior, original strict table, original frozen head choices, paired group scalar scores, and the four original detailed per-cluster R and z enclosures. The 19,256 media and raw decoder tensors were previously decoded by the original reader; this arithmetic audit performs no new media decode or model execution.",
        "zero_new_model_calls": True,
    }


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(mode=0o700, exist_ok=False)
    try:
        answer = go()
    except BaseException:
        (out / "FAILED.json").write_text(
            json.dumps({"traceback": traceback.format_exc()}, indent=2) + "\n"
        )
        raise
    (out / "REVIEW.json").write_text(
        json.dumps(answer, sort_keys=True, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "status": answer["status"],
                "clusters": answer["clusters"],
                "max_difference": answer["largest_difference_from_original"],
                "whole_cost": answer["whole_cost"],
            }
        )
    )
