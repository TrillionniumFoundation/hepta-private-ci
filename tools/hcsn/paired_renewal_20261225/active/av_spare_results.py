"""Score the frozen predictions after reconstruction of all 870 planned XX slots."""

from pathlib import Path
from hashlib import sha256
import json, random
import numpy as np
from relation_results import read, check
from soft_record import decode
from av_group_results import KEYS, MAIN, CONTROLS

SCRIPTS = "DFA IOM ITH ITS IWL IWW TAI TSI".split()
LABELS = "ANG DIS FEA HAP NEU SAD".split()


def reconstruct():
    base = [i for i in range(1001, 1092) if i not in (1008, 1019, 1076)]
    random.Random(1224).shuffle(base)
    extra = set(range(1001, 1092)) - set(base[:80])
    names = []
    for a in sorted(extra | set(base[64:80])):
        if a in extra:
            exclude = "DFA IOM IWL IWW TAI TSI MTI TIE".split()
        else:
            i = base.index(a)
            exclude = [SCRIPTS[(i + d) % 8] for d in (0, 1, 3)] + ["WSI"]
        for s in SCRIPTS + ["MTI", "TIE", "WSI"]:
            if s not in exclude:
                names.extend(f"{a}_{s}_{y}_XX.flv" for y in LABELS)
    return names


def unpack():
    meta = read("av_spare_meta.json")
    root = read("av_spare_preds.json")
    check(root["fixed"]["source"])
    names = reconstruct()
    assert meta["slots"] == names and len(names) == len(set(names)) == 870
    assert (
        set(meta["missing"]) <= set(names)
        and list(meta["missing"].values()).count("absent") == 14
    )
    ids = decode(root["fixed"]["position"])
    assert ids.tolist() == [i for i, n in enumerate(names) if n not in meta["missing"]]
    assert (
        ids.size == meta["n"]
        and sha256(ids.tobytes()).hexdigest() == meta["digests"]["position"]
    )
    d = np.array([n.split("_")[:3] for n in names])
    actors, index = np.unique(d[:, 0], return_inverse=True)
    assert len(actors) == 27
    familiar = np.isin(d[:, 1], SCRIPTS)
    assert familiar.sum() == 612
    truth = np.array([LABELS.index(y) for y in d[:, 2]])
    seen = np.zeros(len(names), dtype=bool)
    seen[ids] = True
    return (
        root,
        ids,
        index,
        truth,
        seen,
        {"all": np.ones_like(seen), "familiar": familiar, "novel": ~familiar},
    )


def run():
    root, ids, index, truth, seen, part = unpack()
    assert set(root["methods"]) == {
        k + "_" + a for k in KEYS for a in ("plain", "group")
    }
    rng = np.random.default_rng(51917)
    draws = rng.integers(0, 27, (10000, 27))
    results = {}
    for p, mask in part.items():
        den = np.bincount(index[mask], minlength=27)
        actual = np.bincount(index[mask & seen], minlength=27)
        assert den.min() > 0
        rates = {}
        rows = {}
        for label, z in root["methods"].items():
            k = label.rsplit("_", 1)[0]
            old = read(f"av_cohort_{k}.json")["results"][label]["fit"]
            assert z["weight"] == old["weights"]
            pred = decode(z["output"])
            assert pred.shape == ids.shape and pred.dtype == np.uint8 and pred.max() < 6
            ok = np.zeros_like(seen)
            ok[ids] = pred == truth[ids]
            hits = np.bincount(index[mask & ok], minlength=27)
            rate = hits / den
            rates[label] = rate
            avail = actual > 0
            obs = (hits[avail] / actual[avail]).mean()
            rows[label] = dict(
                hits=hits.tolist(),
                actor=float(rate.mean()),
                actor_observed=float(obs),
                correct=int(hits.sum()),
                micro=float(hits.sum() / den.sum()),
                micro_observed=float(hits.sum() / actual.sum()),
            )
        paired = {}
        for ref in CONTROLS:
            d = rates[MAIN] - rates[ref]
            limits = np.quantile(d[draws].mean(1), [0.025, 0.975])
            paired[ref] = dict(
                gap=float(d.mean()),
                interval=limits.tolist(),
                wins=int((d > 0).sum()),
                ties=int((d == 0).sum()),
                losses=int((d < 0).sum()),
            )
        results[p] = dict(
            planned=den.tolist(), actual=actual.tolist(), models=rows, contrasts=paired
        )
    src = [
        "av_spare_results.py",
        "av_spare_meta.json",
        "av_spare_preds.json",
        "av_group_results.py",
        "soft_record.py",
        "relation_results.py",
    ]
    return dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in src},
        passed=all(
            results["all"]["contrasts"][k]["interval"][0] > 0 for k in CONTROLS[:2]
        ),
        parts=results,
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
