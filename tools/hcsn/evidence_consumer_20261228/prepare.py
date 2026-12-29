"""Capture and bind one full-body execution per scale. This code grants no authority."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np

from ..renewal_evidence_20261228.program import encode
from ..renewal_evidence_20261228.runtime import Reader, FAMILIES
from ..renewal_evidence_20261228.session import Cell
from ..renewal_evidence_20261228.transfer import contexts, ROOT


def digest(data):
    return sha256(data).hexdigest()


def require(condition, name):
    if not condition:
        raise ValueError(name)


def expect_refusal(fn):
    try:
        fn()
    except ValueError:
        return
    raise ValueError("expected typed refusal")


def make_inputs():
    rng = np.random.default_rng(7942208)
    probs = rng.uniform(.05, .95, (8, 1, 4))
    events = (rng.random((8, 25, 4)) < probs).astype(np.float32)
    signed = 2 * events[:, :-1] - 1
    price = rng.uniform(.05, .95, signed.shape).astype(np.float32)
    allowed = rng.random(signed.shape) > .25
    synthetic = encode(signed, abs(signed), price, allowed)
    series, real, _, _ = contexts()
    require(len(series) == 3, "wrong real input inventory")
    return np.concatenate([synthetic, real[:, :24]]), events[:, 1:], series


def capture(model_root, patches, size, destination):
    t0 = time.perf_counter()
    x, truth, series = make_inputs()
    version = json.loads((ROOT / "session" / (size + ".json")).read_bytes())
    patch = patches / size / "sequential.npz"
    with Reader(model_root / size) as model:
        cell = Cell(model, version["parent"], "research-hcsn-cell")
        parent = model.identity
        expected_patch = version["patch"]
        require(digest(patch.read_bytes()) == expected_patch, "wrong patch pin")
        h, signals, _ = model.forward(x)
        require(model.used == set(model.tensors), "incomplete body")
        weights = {}
        for role in FAMILIES:
            w, b = model.pair("heads." + role)
            weights[role + "_w"], weights[role + "_b"] = w, b
        expect_refusal(lambda: cell.adopt(0, patch, "0" * 64))
        require(cell.generation == 0 and not cell.heads, "changed after bad pin")
        cell.adopt(0, patch, expected_patch)
        expect_refusal(lambda: cell.adopt(0))
        require(cell.generation == 1 and cell.policy == expected_patch, "stale writer")
        for name, (w, b) in cell.heads.items():
            require(name in ("CTRL", "ACT") and np.array_equal(b, weights[name + "_b"]),
                    "edit changed a protected tensor")
            require(not np.array_equal(w, weights[name + "_w"]), "inactive edit")
            weights["edit_" + name] = w
        cell.adopt(1)
        require(cell.generation == 2 and cell.policy == "base" and not cell.heads, "rollback")
        for role in FAMILIES:
            require(all(np.array_equal(a, weights[role + k]) for a, k in
                        zip(model.pair("heads." + role), ("_w", "_b"))), "base mutation")
        with np.load(patch, allow_pickle=False) as archive:
            prices = archive["prices"].copy()
        require(np.array_equal(prices, [.5, 1.5, 1.25, .75]), "wrong prices")
        require(float(abs(h).max()) <= 8., "raw shared latent violates Q24 range")
        destination.mkdir(parents=True, exist_ok=False)
        payload = destination / "capture.npz"
        np.savez(payload, x=x, truth=truth, hidden=h, prices=prices, **weights, **signals)
        report = dict(size=size, parent=parent, patch=expected_patch, body_calls=1,
                      positions=int(np.prod(h.shape[:2])), width=h.shape[-1],
                      full_tensor_count=len(model.tensors), maximum_hidden=float(abs(h).max()),
                      capture_sha256=digest(payload.read_bytes()),
                      pure_source_sha256=digest(Path(__file__).read_bytes()),
                      real_panel_sha256=digest((ROOT/"transfer_panel.json").read_bytes()),
                      controls=["patch pin", "stale writer", "unchanged parent", "rollback"],
                      elapsed_seconds=time.perf_counter()-t0)
        (destination / "capture.json").write_text(json.dumps(report, indent=2)+"\n")
        print(report, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("models", "patches", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("sizes", nargs="+")
    args = parser.parse_args()
    for size in args.sizes:
        capture(args.models, args.patches, size, args.out/size)
