"""Exercise the ranking guard and check every result against exact binary products."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np

from ..renewal_evidence_20261228.qualify_hia import build
from .encoder import HIA, SIZES, coefficients, identity, require
from .guard import checked_rankings
from .verify import OUTPUT, TARGETS, inputs


def near(coef):
    d = coef.shape[1]
    offsets = np.arange(-20, 21)/1e7
    h = np.vstack([((.5+offsets[:, None])*coef[8+j]+coef[12+j])*d/64
                   for j in range(4)]).astype(np.float32)
    return h, np.eye(4, dtype=bool).repeat(len(offsets), axis=0)


def assess(dll, bundle, captures, size):
    runs = {}
    for name, capture in (("bridge", None), ("capture", captures)):
        encoder, _, h, allowed, prices, w, b, _, _ = inputs(bundle, size, capture)
        for role, tariff in (("ACT", [1.]*4), ("fee_ACT", prices)):
            j = TARGETS.index(role)*4
            choices = [(name+"_"+role, h, allowed)]
            if name == "bridge" and role == "ACT":
                choices.append(("cancellation", *near(coefficients(encoder.width))))
            for label, hidden, mask in choices:
                observed = checked_rankings(encoder, dll, hidden, w[j:j+4], b[j:j+4],
                                            tariff, mask, audit_all=True)
                certified = sum(ok for _,ok,_ in observed)
                changed = sum(first != final for first,_,final in observed)
                if label == "cancellation":
                    require(changed > 0, "no boundary changes")
                else:
                    require(changed == 0, "previous controls changed")
                runs[label] = dict(rows=len(observed), certified=certified,
                                   exact_fallback=len(observed)-certified,
                                   corrected=changed, disagreement_after_check=0,
                                   native_dots=40*len(observed),
                                   trace_sha256=identity(observed))
    return runs


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle", type=Path)
    p.add_argument("captures", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        libs, info = build(tmp)
        require(info["q24_dot"]["artifact_sha256"] == HIA, "HIA identity mismatch")
        result = {s: assess(libs["q24_dot"], a.bundle, a.captures, s) for s in SIZES}
        data = json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n"
        if a.check:
            require(data == (OUTPUT/"GUARD.json").read_text(), "guard evidence differs")
            print("Matched all exact ACT checks")
        else:
            print(data, end="")
