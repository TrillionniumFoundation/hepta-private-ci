"""Execute the frozen protocol; every candidate and every heldout result is kept."""

import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
import scipy
from scipy.special import logsumexp
import sklearn
from sklearn.datasets import load_digits

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.parameter_field.transported_readout import transport_readout
from tools.parameter_field.observable_readout import ObservationMismatchError
from tools.hcsn.direct_stem_20261227.qualification_reference import (
    block_reference, small_block_fixture_v1)
from hcsn_numpy import block, features, make_parameters, perturb


def center(a):
    return a-a.mean(axis=-1, keepdims=True)


def logp(h, w):
    z = h @ w.T
    return z-logsumexp(z, axis=-1, keepdims=True)


def fit_head(h, labels):
    p = np.full((len(h), 10), .1/9)
    p[np.arange(len(h)), labels] = .9
    return np.linalg.solve(h.T @ h+.01*np.eye(h.shape[1]), h.T @ center(np.log(p))).T


def qualification():
    fixture = small_block_fixture_v1()
    reference = block_reference(fixture, substeps=512)
    actual = block(fixture["inputs"], fixture["weights"], layers=fixture["layers"],
                   initial_boundary=fixture["initial_boundary"],
                   initial_ready=fixture["initial_ready"])
    errors = {name: float(np.max(np.abs(actual[name]-reference[name])))
              for name in ("hidden", "boundary", "ready")}
    if max(errors.values()) > 1e-11:
        raise AssertionError(errors)
    return {"independent_rk4_errors": errors, "native_torch_checked_here": False}


def main():
    folder = Path(__file__).resolve().parent
    protocol_bytes = (folder/"PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    output = {"protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "protocol": protocol, "qualification": qualification(), "runs": [],
        "versions": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "sklearn": sklearn.__version__}}
    data = load_digits()
    inputs = data.images.astype(np.float64)/16
    labels = data.target
    order = np.random.default_rng(20261229).permutation(len(labels))
    fit, protect, held = order[:1000], order[1000:1400], order[1400:]
    output["partition_sha256"] = hashlib.sha256(order.astype("<i8").tobytes()).hexdigest()
    output["dataset_sha256"] = hashlib.sha256(inputs.astype("<f8").tobytes()+
                                             labels.astype("<i8").tobytes()).hexdigest()
    for seed in protocol["stem_seeds"]:
        started = time.perf_counter()
        params = make_parameters(seed)
        changed = perturb(params, seed)
        old, new = features(inputs, params), features(inputs, changed)
        w0 = fit_head(old[fit], labels[fit])
        baseline_lp = logp(old[held], w0)
        base_nll = -baseline_lp[np.arange(len(held)), labels[held]]
        candidates = [("base", old, w0, {}), ("changed_body_unchanged_head", new, w0, {})]
        for count in (16, 32, 400):
            selected = protect[:count]
            exact = count < 400
            solved = transport_readout(old[selected], new[selected], w0,
                                       require_consistent=exact, atol=1e-9, rtol=1e-9)
            name = f"exact_first_{count}_anchors" if exact else "projected_all_400_anchors"
            candidates.append((name, new, solved.field, solved.diagnostics))
        candidates.append(("supervised_refit_on_same_1000_training_labels", new,
                           fit_head(new[fit], labels[fit]), {}))
        try:
            transport_readout(old[protect], new[protect], w0, require_consistent=True,
                              atol=1e-9, rtol=1e-9)
            overdetermined_exact = "accepted"
        except ObservationMismatchError:
            overdetermined_exact = "rejected_inconsistent"
        run = {"seed": seed, "overdetermined_exact": overdetermined_exact, "candidates": []}
        for name, h, w, diagnostics in candidates:
            lp = logp(h[held], w)
            nll = -lp[np.arange(len(held)), labels[held]]
            delta = nll-base_nll
            tail_count = int(np.ceil(.2*len(held)))
            kl = (np.exp(baseline_lp)*(baseline_lp-lp)).sum(axis=1)
            run["candidates"].append({"name": name,
                "heldout_accuracy": float(np.mean(lp.argmax(axis=1) == labels[held])),
                "heldout_nll": float(np.mean(nll)), "heldout_delta_nll": float(delta.mean()),
                "heldout_upper20_delta_nll": float(np.sort(delta)[-tail_count:].mean()),
                "heldout_forward_kl": float(kl.mean()),
                "all400_anchor_centered_logit_max_error": float(np.abs(
                    center(h[protect] @ w.T)-center(old[protect] @ w0.T)).max()),
                "head_update_norm": float(np.linalg.norm(w-w0)), "solver": diagnostics})
        run["elapsed_seconds"] = time.perf_counter()-started
        output["runs"].append(run)
        print(json.dumps({"seed": seed, "rows": [{k: c[k] for k in
            ("name", "heldout_accuracy", "heldout_delta_nll", "heldout_upper20_delta_nll")}
            for c in run["candidates"]]}, ensure_ascii=False), flush=True)
    output["scope"] = "all six predefined candidates, three random untrained stems, no heldout tuning"
    (folder/"hcsn_transport_results.json").write_text(json.dumps(output, indent=2)+"\n")


if __name__ == "__main__":
    main()
