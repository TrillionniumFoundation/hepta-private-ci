"""Recheck every signed objective and every paired prediction from the CPU records."""

from hashlib import sha256
from pathlib import Path
import sys, json
import numpy as np
from relation_results import read, check
from soft_record import decode


def run(folder):
    info = read("shd_rev_index.json")
    sp = decode(info["people"])
    y = decode(info["labels"])
    keep = (sp == 4) | (sp == 5)
    assert int(keep.sum()) == 1840
    origin = {"sign_results.py": sha256(Path(__file__).read_bytes()).hexdigest()}
    rows = {}
    for start in ["pca", "weighted"]:
        for arm in ["warm", "lowpass", "sigmoid"]:
            k = start + "_" + arm
            f = f"sign_{k}.json"
            path = folder / f
            origin[f] = sha256(path.read_bytes()).hexdigest()
            obj = read(path)
            check(obj["source"])
            assert (
                obj["start"] == start
                and obj["mode"] == arm
                and max(obj["fixture"]) < 1e-9
            )
            old = read(f"orbit_{k}.json")["record"]["history"]
            r = obj["record"]
            u, v = map(decode, [r["values"], r["reference"]])
            assert (
                u.shape == v.shape == (4096,)
                and np.isfinite(u).all()
                and np.isfinite(v).all()
            )
            winner = int(u.argmin())
            assert winner == r["winner"] == int(v.argmin())
            err = float(abs(u - v).max())
            margin = float(np.sort(u)[1] - u[winner])
            assert (
                err == r["max_difference"]
                and margin == r["runner_margin"]
                and margin > 2 * err
            )
            assert abs(u[0] - old[0]["loss"]) < 1e-8
            sol = r["arms"]
            assert abs(sol["first"]["objective"] - u[0]) < 1e-8
            assert (
                abs(sol["best"]["objective"] - u[winner]) < 1e-8
                and sol["both"]["objective"] <= u[winner] + 1e-9
            )
            assert sol["first"]["test"] == old[0]["test"]
            pred = {}
            arms = {}
            for name, row in dict(**sol, rotated=old[-1]).items():
                z = decode(row["test"]["pred"])
                assert z.shape == y.shape and z.max() < 20
                hit = z == y
                counts = [int((hit & (sp == q)).sum()) for q in (4, 5)]
                assert row["test"]["held"] == counts and row["test"]["all"] == int(
                    hit.sum()
                )
                pred[name] = hit
                arms[name] = dict(
                    by_speaker=counts,
                    held=sum(counts),
                    official=int(hit.sum()),
                    valid=row["valid"],
                )
            changes = {}
            for left, right in [
                ("best", "first"),
                ("best", "rotated"),
                ("both", "best"),
            ]:
                a, b = pred[left], pred[right]
                changes[left + "_" + right] = [
                    int((keep & a & ~b).sum()),
                    int((keep & ~a & b).sum()),
                ]
            clock = r["clock"]
            times = {a: b["cpu"] for a, b in clock.items()}
            rows[k] = dict(
                mask=f"{winner:012b}",
                gap=margin,
                error=err,
                bounds=[float(u.min()), float(u.max())],
                time=times,
                ratio=times["direct"] / times["tree"],
                bytes=[r["table_bytes"], r["system_bytes"]],
                arms=arms,
                changes=changes,
            )
    return dict(source=origin, rows=rows)


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
