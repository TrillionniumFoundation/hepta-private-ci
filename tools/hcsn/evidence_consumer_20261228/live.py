"""Additional live numerical readback. No production authority is granted."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np

from .prepare import Cell, FAMILIES, Reader, expect_refusal, require
from .consume import bind, c, diagnose, identity, materialize


def run(args, size):
    t0 = perf_counter()
    report, z, _ = materialize(args.capture / size)
    record = json.loads((args.checked / size / "consumer.json").read_bytes())
    table = record["synthetic_calibration"]
    require(identity(table) == record["calibration_digest"] and table["parent"] == report["parent"],
            "calibration and model mismatch")
    source = "fresh-simulated-7942208-4"
    x = z["x"][4, :, :16]
    patch = args.patches / size / "sequential.npz"
    actions, stages = [], []
    with Reader(args.models / size) as model:
        cell = Cell(model, report["parent"], source)
        for g, (begin, end) in enumerate(((0, 6), (6, 18), (18, 24))):
            if g == 1:
                cell.adopt(0, patch, report["patch"])
            if g == 2:
                cell.adopt(1)
            if g:
                expect_refusal(lambda: cell.run(x[begin:end], source, begin, g-1))
                require(cell.cursor == begin, "stale input changed session")
            current = cell.run(x[begin:end], source, begin, g)
            require(current["policy"] == (report["patch"] if g == 1 else "base") and
                    current["generation"] == cell.generation == g, "wrong live policy")
            port, head = bind(report, g+1, identity(table), False)
            signals = {k: np.asarray(v) for k, v in current["signals"].items()}
            with np.load(args.checked / size / f"g{g+1}.npz", allow_pickle=False) as archive:
                wanted = archive["choices"][begin:end]
                reference = archive["scores"][begin:end] / c.Q24
            max_error = 0.
            for j, tick in enumerate(range(begin, end)):
                actual = np.stack([signals[role][j] for role in FAMILIES])
                max_error = max(max_error, float(abs(actual - reference[j]).max()))
                picked, candidate, result = diagnose(
                    signals["ACT"][j], signals["CTRL"][j], signals["PRED"][j],
                    x[tick,12:16], head, port, table)
                require(candidate == current["proposal"][j] and picked == wanted[j],
                        "active generation readback")
                actions.append(picked)
            require(max_error < 2e-5, "unacceptable readout discrepancy")
            stages.append(dict(session_generation=g, contract_generation=g+1, begin=begin, end=end,
                               policy=current["policy"], max_error=max_error))
        require(model.used == set(model.tensors), "incomplete live body")
    out = dict(size=size, actions=actions, stages=stages, stale_rejections=2,
               real_world_actions=0, elapsed_seconds=perf_counter()-t0)
    print(size, stages, flush=True)
    (args.out/(size+".json")).write_text(json.dumps(out, allow_nan=False)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("models", "patches", "capture", "checked", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("sizes", nargs="+")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for name in args.sizes:
        run(args, name)
