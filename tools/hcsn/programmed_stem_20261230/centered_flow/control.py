"""Retrospective matched-sign controls. No new fitting or test inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from flow import GAIN, solve, tangent_matrix
from replay import BASE, DEV_SHA, PenHead, change, compile_head, development, encode, fingerprint


def length(x):
    return np.linalg.norm(x.reshape(len(x), -1), axis=1).reshape(-1, 1, 1)


def classification(scores, labels):
    return labels[scores.argmax(1)]


def inspect(head, z, n, data, linear=None, scalar=None):
    original = z[:n].reshape(n, -1)
    query = data[:n].reshape(n, -1)
    adjusted = PenHead("paired", data[n:].reshape(len(head.w), -1), head.labels)
    preds, stats = {}, {}
    for key, h in [("frozen", head), ("recompiled", adjusted)]:
        scores = query@h.w.T+h.b
        pred = classification(scores, h.labels)
        preds[key] = pred
        check = dict(predictions=fingerprint(pred), head=h.digest())
        if linear is not None:
            new_w = (linear.T@h.w.reshape(-1, 8, 24)).reshape(len(h.w), -1)
            compiled = original@new_w.T + h.b
            err = float(abs(compiled-scores).max())
            assert err < 1.e-10 and np.array_equal(pred, classification(compiled, h.labels))
            check.update(compiled_head=fingerprint(new_w, h.b, h.labels), max_logit_gap=err)
        if scalar is not None:
            if key == "frozen":
                bias = h.b/scalar
                manual = original@h.w.T+bias
                err = float(abs(scalar*manual-scores).max())
                assert err < 1.e-10 and np.array_equal(pred, classification(manual, h.labels))
                check.update(bias_only=fingerprint(bias), max_bias_only_logit_gap=err)
            else:
                baseline = original@head.w.T+head.b
                err = float(abs(scalar**2*baseline-scores).max())
                assert err < 1.e-10 and np.array_equal(pred, classification(baseline, h.labels))
                check.update(max_common_scale_logit_gap=err)
        stats[key] = check
    return preds, stats


def run(path):
    head = compile_head("paired", True)
    first = json.loads((BASE/"RESULTS.json").read_text())
    assert first["authored_head"] == head.digest()
    xy, reveal = development(path)
    n = len(xy)
    z = np.concatenate([encode(xy, "paired").reshape(n, 8, 24), (head.w/2).reshape(-1, 8, 24)])
    z_norm = length(z)
    assert z_norm.min() > 0
    pred, stats = {}, {}
    pred["bypass"], stats["bypass"] = inspect(head, z, n, z)
    tangent = tangent_matrix(8)
    summary = {}
    for sign, key in [(1, "flow"), (-1, "negative")]:
        raw = solve(z, key)[0]
        x_norm = length(raw)
        assert x_norm.min() > 0
        mat = np.linalg.solve(np.eye(8)-sign*GAIN*tangent, np.eye(8))
        lin = mat@z
        scale = 1/(1-sign*GAIN*tangent[0, 0])
        assert np.max(abs(np.diag(mat)-scale)) < 1.e-15
        assert length(lin).min() > 0
        ratio = x_norm/z_norm
        cos = (raw*z).sum(axis=(1, 2))/(x_norm*z_norm).reshape(-1)
        summary[key] = dict(transfer=mat.tolist(), scale=float(scale),
                            length_ratio_quantiles=np.quantile(ratio[:n], [0, .5, 1]).tolist(),
                            cos_quantiles=np.quantile(cos[:n], [0, .5, 1]).tolist())
        for arm, v, matrix, scalar in [
            ("nonlinear", raw, None, None),
            ("linear", lin, mat, None),
            ("scale", scale*z, scale*np.eye(8), scale),
            ("linear_direction", lin*z_norm/length(lin), None, None),
            ("nonlinear_direction", raw*z_norm/x_norm, None, None),
            ("nonlinear_length", z*ratio, None, None)]:
            k = key+"_"+arm
            pred[k], stats[k] = inspect(head, z, n, v, matrix, scalar)
            if arm == "nonlinear":
                for name in pred[k]:
                    assert first["results"][key]["heads"][name]["predictions_fingerprint"] == stats[k][name]["predictions"]
    y = reveal()
    for k, rows in stats.items():
        for head_type, row in rows.items():
            p = pred[k][head_type]
            row.update(correct=int((y == p).sum()), vs_bypass=change(y, p, pred["bypass"][head_type]))
            if k != "bypass":
                key = k.split("_")[0]
                for ref in ("nonlinear", "linear", "scale"):
                    row["vs_"+ref] = change(y, p, pred[key+"_"+ref][head_type])
    return dict(scope="same seen validation partition, readout controls", n=n, summary=summary,
                sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                        (BASE/"RESULTS.json", BASE/"CONTROL_PROTOCOL_ZH.md", BASE/"control.py")},
                validation_sha256=DEV_SHA, results=stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dev", type=Path, help="directory containing validation_inputs.bin")
    print(json.dumps(run(p.parse_args().dev), sort_keys=True, indent=2, allow_nan=False))
