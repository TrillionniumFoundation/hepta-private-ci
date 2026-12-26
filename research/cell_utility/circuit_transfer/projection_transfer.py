"""Evaluate verified low-rank sums and local model averaging on exactly the same panel."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

import numpy as np
from projection_select import HERE, PROTECT, p, tr
from projection_passages import TRANSFER
from projection_check import check_all, decode_matrix, expand, rebuild, w
from projection_score import stats
from tiny_verify import build, compare


def score(scenes, results, cases, tmp):
    original = json.loads((HERE/"projection_score.json").read_bytes())
    verified = json.loads((HERE/"projection_fleet.json").read_bytes())
    w.check(cases == verified["cases"], "different worker result")
    out = {}
    for name, s in scenes.items():
        enc = s.enc
        m = enc.net
        protect, lang = (p.language(m, enc.tok, t) for t in (PROTECT, TRANSFER))
        singles = [decode_matrix(rebuild(s, [j])[1], s)/w.Q for j in range(4)]
        for i, target in enumerate(tr.NAMES):
            slot = name+"_"+str(i)
            key = name+"_"+target
            merged = results[(i+1) % 4][slot]
            held = s.study.collect(target, 2)
            b = enc.batch(held)
            scores = {}
            for mode in ("full", "removed", "mean"):
                source = cases[slot]["removed" if mode == "removed" else "full"]
                keep = source["keep"]
                train = [r for j in keep for r in s.banks[j][0]]
                if mode == "mean":
                    update = np.mean([singles[j] for j in keep], axis=0)
                else:
                    update = decode_matrix(merged[mode], s)/w.Q
                d = expand(s, update)
                if mode != "mean":
                    w.check(p.digest(d) == source["delta"], "activated model mismatch")
                a = enc.batch(train)
                val = stats(s.study, train, held, enc, a, b, m.unembed, lang, d)
                val["training"] = len(train)
                val["protect"] = p.movement(protect, m.unembed, d)
                val["reference"] = compare(m, enc.tok, tmp, TRANSFER[1], d)
                scores[mode] = val
            base = original[key]["direct"]
            scores["gates"] = dict(quality=scores["full"]["macro"] >= base["macro"])
            for tag in ("protect", "language"):
                report = scores["full"][tag]
                scores["gates"][tag] = report["changed"]*20 <= report["tokens"]
            out[key] = scores
    return out


def main(root, raw, folder=None):
    scenes, results, cases, _ = check_all(root, raw, Path(folder) if folder else None)
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        build(root, tmp)
        print(json.dumps(score(scenes, results, cases, tmp), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
