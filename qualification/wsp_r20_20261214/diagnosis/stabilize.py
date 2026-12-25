"""Reduce coordinate stretch only when measured F32 accumulation fails the product gate."""
import argparse
import json
from transport import (HERE, Path, States, T, basis, effective, metrics, np, transfer)

WEIGHTS = [1., .875, .75, .5, .25, 0.]


def stabilize(data, model, source, target):
    tests = []
    original = data.models[source]
    donor = data.models[target]
    for exponent in WEIGHTS:
        if exponent == 1.:
            candidate = transfer(model, original, donor, ["H", "R"], "linear")
        else:
            candidate = {}
            for layer in ["1", "3"]:
                a, b = layer + ".A", layer + ".B"
                g = basis(model[a], original[a])
                u, s, vt = np.linalg.svd(g)
                t = (u * (s ** exponent)) @ vt
                candidate[a] = t @ donor[a]
                candidate[b] = np.linalg.solve(t.T, donor[b].T).T
        stored = {key: mat.astype("<f4").astype(float) for key, mat in candidate.items()}
        drift = max(metrics(effective(stored, i), effective(donor, i))[0] for i in (1, 3))
        tests.append(dict(exponent=exponent, product_error=drift))
        if drift <= T:
            reloaded, path = data.preview(stored)
            score = data.evaluate(reloaded, path, target)
            return dict(status="candidate" if score["accepted"] else "rollback",
                        tests=tests, score=score)
    return dict(status="rollback", tests=tests)


def main(folder):
    data = States(folder)
    checks = []
    for direction in ["XY", "YX"]:
        for mode in ("plain", "stretch", "rotate", "balanced", "mild", "hard", "severe", "extreme"):
            src, dst = direction
            model, path = data.case(src * 2, mode)
            d = max(metrics(effective(model, i), effective(data.models[src], i))[0] for i in [1, 3])
            detail = (stabilize(data, model, src, dst) if d <= T
                      else dict(status="invalid_source", tests=[]))
            checks.append(dict(direction=direction, mode=mode, initial_error=d, **detail))
    counts = {name: sum(r["status"] == name for r in checks)
              for name in ["candidate", "rollback", "invalid_source"]}
    out = dict(method="F32 product gate then chart contraction", summary=counts,
               trials=checks, scratch_restores=data.g.restored)
    (HERE / "stabilized.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    print(counts, [c["tests"] for c in checks if len(c["tests"]) > 1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    main(parser.parse_args().archive)
