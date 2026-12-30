"""Compare FP64 field, interpolation, and Q24 gate on fixed direct and Adam models."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from direct_export import HERE, SHA, TASKS, flow, load
from export import WEIGHTS
import experiment
from hia.check_network import integer_pair


def observe(p, x, kernel):
    z, _, _, info = flow.run("hx", p, x, kernel=kernel)
    wire = info["wire"]
    old = np.concatenate((np.zeros_like(wire[:, :1]), wire[:, :-1]), axis=1)
    margin = flow.D + (wire - (1-flow.RHO)*old)*(flow.SCALE/flow.RHO)
    prev = np.concatenate((np.full_like(margin[:, :1], flow.D), margin[:, :-1]), axis=1)
    hits = (prev > 0) & (margin <= 0)
    if (abs(float(hits.mean()) - info["down_per_cell_step"]) > 1e-14
            or abs(float((hits.sum(1) >= 2).mean()) - info["repeat"]) > 1e-14):
        raise ArithmeticError("crossings reconstructed from boundary disagree with cell")
    return dict(z=z, pred=z.argmax(1), wire=wire, x=margin, hits=hits)


def errors(a, b, ix):
    return dict(logits_max_abs=float(np.max(abs(a["z"][ix]-b["z"][ix]))),
                wire_max_abs=float(np.max(abs(a["wire"][ix]-b["wire"][ix]))),
                margin_max_abs=float(np.max(abs(a["x"][ix]-b["x"][ix]))),
                changed_classes=int(np.sum(a["pred"][ix] != b["pred"][ix])),
                changed_events=int(np.count_nonzero(a["hits"][ix] ^ b["hits"][ix])))


def counts(result, y, ix):
    hits = result["hits"][ix]
    ranked = np.sort(result["z"][ix], axis=1)
    return dict(min_gap=float(np.min(ranked[:, -1] - ranked[:, -2])),
                correct=int(np.sum(result["pred"][ix] == y[ix])),
                downward=int(hits.sum()), sequences_crossing=int(hits.any((1, 2)).sum()),
                repeated_cells=int(np.sum(hits.sum(1) >= 2)),
                cell_steps=int(hits.size), down_per_cell_step=float(hits.mean()),
                min_abs_margin=float(np.min(abs(result["x"][ix]))))


def evaluate(p, x, y, reference=None):
    table = observe(p, x, flow.forces)
    exact = observe(p, x, flow.exact)
    fixed = observe(p, x, integer_pair)
    if reference is not None:
        bits = np.packbits(table["pred"] == y).tobytes().hex()
        if any(b["direct"]["test"]["correct"] != bits for b in reference["blocks"]):
            raise ValueError("saved direct weights do not reproduce recorded classifications")
        expected = reference["controls"]["test"]
        if abs(expected["cell_step"] - table["hits"].mean()) > 1e-14:
            raise ValueError("saved direct weights do not reproduce recorded event count")

    def report(ix):
        return dict(n=int(ix.sum()), float64=counts(exact, y, ix), q24=counts(fixed, y, ix),
                    q24_vs_exact=errors(fixed, exact, ix),
                    table_vs_exact=errors(table, exact, ix), q24_vs_table=errors(fixed, table, ix))

    if set(y.tolist()) != set(range(10)):
        raise ValueError("expected all ten classes")
    return dict(all=report(np.ones(len(y), dtype=bool)),
                by_true_class={i: report(y == i) for i in range(10)})


def run(audio):
    result = dict(active_edit_sha256=SHA, q24_method="NumPy integer gate emulation", tasks={})
    for name in TASKS:
        x, y, _ = experiment.load_data(name, audio)[-1]
        p, binary, data = load(name)
        src = HERE.parent / "checkpoints" / f"{name}_13_hx.npz"
        if sha256(src.read_bytes()).hexdigest() != WEIGHTS[name]:
            raise ValueError("original BP checkpoint digest mismatch")
        with np.load(src, allow_pickle=False) as f:
            adam = dict(f)
        result["tasks"][name] = dict(direct_sha256=sha256(binary).hexdigest(),
                                     adam_npz_sha256=WEIGHTS[name],
                                     direct=evaluate(p, x, y, data), adam13=evaluate(adam, x, y))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, default=HERE.parent.parent / "audio")
    print(json.dumps(run(parser.parse_args().audio), indent=2, allow_nan=False))
