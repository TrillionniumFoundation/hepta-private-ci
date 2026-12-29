"""Offline public regression and mutation checks. No video input needed."""
import argparse
from copy import deepcopy
import itertools
import json
import math
from pathlib import Path

import audit
import pixels


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--docs", type=Path, default=Path(audit.DOC))
    ap.add_argument("--video-only", action="store_true")
    args = ap.parse_args()
    pins, items = audit.sources(args.repo, args.docs, args.video_only)
    proof = json.loads((args.docs/"PIXELS.json").read_bytes())
    expected = json.loads((args.docs/"AUDIT.json").read_bytes())
    current = audit.audit(pins, items, proof)
    if current != expected:
        raise ValueError("audit differs from the packaged result")
    js, _ = audit.bind(pins, items)
    total = 0

    def reject(fn):
        nonlocal total
        try:
            fn()
        except ValueError:
            total += 1
            return
        raise AssertionError("unexpected acceptance")

    for key in ("archive_sha256", "checked_frames"):
        reject(lambda: audit.baseline_check(js, dict(proof, **{key: 0})))
    for metric in ("windows", "mse", "psnr_from_global_mse_db", "per_window_p90_mse", "temporal_delta_mse"):
        mod = deepcopy(proof)
        mod["certificate"]["validation"][pixels.MEAN]["score"][metric] += .0001
        reject(lambda: audit.baseline_check(js, mod))
    for path in ("hcsn_state", "mlp"):
        q = js[audit.RESULTS+path+".qualification.json"]
        cfg = js[audit.RESULTS+path+".config.json"]
        for key in q["gates"]:
            alt = deepcopy(q)
            alt["gates"][key] = not q["gates"][key]
            reject(lambda: audit.assess_gates(alt, cfg))
    reject(lambda: pixels.archive_bytes(bytes(528164), js[audit.PREP], {}))
    reject(lambda: pixels.training_mean([0.]*67))
    if total != 35:
        raise AssertionError("mutation count")

    tested = 0
    root = math.sqrt(2)
    for seq in itertools.product(range(-3, 4), repeat=4):
        center = sum(seq)/4
        centered = sum((v-center)**2 for v in seq)/4
        d = sum((a-b)**2 for a, b in zip(seq, seq[1:]))/3
        if abs(center**2 + centered - sum(v*v for v in seq)/4) > 1e-12:
            raise AssertionError("orthogonality")
        if not 3*d/(4*(2+root))-1e-12 <= centered <= 3*d/(4*(2-root))+1e-12:
            raise AssertionError("spectral bound")
        tested += 1
    print(json.dumps(dict(public_replay=True, rejected=total, four_vectors=tested), sort_keys=True))


if __name__ == "__main__":
    main()
