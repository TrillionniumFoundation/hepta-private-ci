"""Execute the pinned original WSP4VLA solver on preregistered mechanism cases."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import platform
import resource
import sys
import time
from pathlib import Path

import numpy as np
import torch


SOURCE_SHA256 = None  # populated from the separately frozen source manifest
COMMIT = "d3696207de5e49d9a8e63f15f443beb96e433306"


def digest(t):
    return hashlib.sha256(t.contiguous().numpy().tobytes()).hexdigest()


def maxabs(x):
    return float(np.max(np.abs(x)))


def independent_lstsq(weight, groups, references, target, protection, ridge):
    q = len(groups[0].changed)
    w = weight.numpy()
    xs, rs, keep = [], [], []
    for group in groups:
        c = group.clean.numpy()
        keep.append(c.reshape(-1, c.shape[-1]))
        if group.wrist is not None:
            keep.append(group.wrist.numpy().reshape(-1, c.shape[-1]))
        for change in group.changed:
            x = change.numpy()
            goal = np.broadcast_to(c.mean(axis=0, keepdims=True), c.shape) if target == "mean_reference" else c
            residual = (goal - x) @ w.T
            if target == "mean_residual":
                residual = np.broadcast_to(residual.mean(axis=0, keepdims=True), residual.shape)
            xs.append(x.reshape(-1, x.shape[-1]))
            rs.append(residual.reshape(-1, w.shape[0]))
    if references is not None:
        for v in [references.scene, references.wrist]:
            if v is not None:
                keep.append(v.numpy().reshape(-1, w.shape[1]))
    x, r, k = np.concatenate(xs), np.concatenate(rs), np.concatenate(keep)
    eye = np.eye(w.shape[1])
    a = np.concatenate([x / np.sqrt(q), np.sqrt(protection) * k, np.sqrt(ridge) * eye])
    b = np.concatenate([r / np.sqrt(q), np.zeros((len(k) + len(eye), len(w)))])
    delta = np.linalg.lstsq(a, b, rcond=None)[0].T
    return delta, a, b


def decisions(weight, clean, changed):
    target = (clean[:, 0] < 0).to(torch.int64)
    return target, (clean @ weight.T).argmax(1), (changed @ weight.T).argmax(1)


def transition_metrics(w, delta, clean, changed, labels=None):
    target, original_clean, original_changed = decisions(w, clean, changed)
    if labels is not None:
        target = labels
    child = w + delta
    edited_clean = (clean @ child.T).argmax(1)
    edited_changed = (changed @ child.T).argmax(1)
    old = original_clean == target
    new = edited_clean == target
    failed = old & (original_changed != target)
    return {
        "examples": len(target),
        "original_clean_correct": int(old.sum()),
        "edited_clean_correct": int(new.sum()),
        "original_changed_correct": int((original_changed == target).sum()),
        "edited_changed_correct": int((edited_changed == target).sum()),
        "retained": int((old & new).sum()),
        "lost": int((old & ~new).sum()),
        "recovered": int((failed & (edited_changed == target)).sum()),
        "changed_mse_before": float(((changed @ w.T - clean @ w.T) ** 2).mean()),
        "changed_mse_after": float(((changed @ child.T - clean @ w.T) ** 2).mean()),
        "clean_mse_after": float(((clean @ child.T - clean @ w.T) ** 2).mean()),
        "delta_l2": float(torch.linalg.vector_norm(delta)),
        "delta_nonzero": int(torch.count_nonzero(delta)),
        "clean_decisions_before": original_clean.tolist(),
        "clean_decisions_after": edited_clean.tolist(),
        "changed_decisions_before": original_changed.tolist(),
        "changed_decisions_after": edited_changed.tolist(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    source = args.source_root / "wsp4vla/edit.py"
    manifest = json.loads(args.manifest.read_text())
    entry = next(f for f in manifest["files"] if f["path"] == "wsp4vla/edit.py")
    actual_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    assert manifest["commit"] == COMMIT and actual_hash == entry["sha256"]
    spec = importlib.util.spec_from_file_location("pinned_wsp4vla_edit", source)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    Calibration, References = mod.Calibration, mod.References
    calls = []

    def fit(name, w, groups, **kwargs):
        before = digest(w)
        start = time.perf_counter()
        out = mod.fit(w, groups, **kwargs)
        calls.append({"name": name, "seconds": time.perf_counter() - start, "parent_unchanged": digest(w) == before,
                      "output_sha256": digest(out), "requires_grad": out.requires_grad})
        assert digest(w) == before and not out.requires_grad
        return out

    start_wall, start_cpu = time.perf_counter(), time.process_time()
    rng = torch.Generator().manual_seed(20261226)

    def draw(n):
        return torch.randn(n, 3, 5, dtype=torch.float64, generator=rng)

    w = torch.randn(4, 5, dtype=torch.float64, generator=rng)
    groups = [Calibration(draw(n), [draw(n), draw(n)], draw(n)) for n in [4, 7]]
    ref = References(draw(3), draw(3))
    least_squares = []
    for target in ["matched", "mean_reference", "mean_residual"]:
        for protection in [0.0, 2.0]:
            delta = fit(f"lstsq_{target}_{protection}", w, groups, references=ref, target=target, protection=protection, ridge=0.75)
            expected, a, b = independent_lstsq(w, groups, ref, target, protection, 0.75)
            error = maxabs(delta.numpy() - expected)
            residual = maxabs(a.T @ (a @ delta.numpy().T - b))
            assert error < 1e-10 and residual < 1e-9
            least_squares.append({"target": target, "protection": protection, "max_absolute_error": error, "normal_equation_residual": residual})

    train_values = torch.tensor([-4., -3., -2., -1., 1., 2., 3., 4.], dtype=torch.float64)
    c = torch.stack([train_values, torch.zeros_like(train_values)], 1).unsqueeze(1)
    x = c.flip(-1)
    w2 = torch.tensor([[1., 0.], [-1., 0.]], dtype=torch.float64)
    identities = []
    for target in ["matched", "mean_reference", "mean_residual"]:
        d = fit("identity_" + target, w2, [Calibration(c, [c])], target=target)
        nz = int(torch.count_nonzero(d))
        assert (nz == 0) == (target != "mean_reference")
        identities.append({"target": target, "delta_nonzero": nz, "delta_l2": float(torch.linalg.vector_norm(d))})

    held_values = torch.tensor([-3.5, -0.5, 0.5, 3.5], dtype=torch.float64)
    held_clean = torch.stack([held_values, torch.zeros_like(held_values)], 1)
    held_changed = held_clean.flip(-1)
    recoverable = []
    for name, clean, target, protection in [
        ("matched", c, "matched", 2.0),
        ("false_pairing", -c, "matched", 2.0),
        ("mean_reference", c, "mean_reference", 2.0),
        ("mean_residual", c, "mean_residual", 2.0),
        ("no_protection", c, "matched", 0.0),
    ]:
        d = fit("recoverable_" + name, w2, [Calibration(clean, [x])], target=target, protection=protection)
        record = {"method": name, **transition_metrics(w2, d, held_clean, held_changed)}
        recoverable.append(record)
    assert recoverable[0]["edited_changed_correct"] == 4 and recoverable[0]["lost"] == 0
    assert recoverable[1]["edited_changed_correct"] == 0
    assert recoverable[2]["edited_changed_correct"] == 2 and recoverable[3]["edited_changed_correct"] == 2

    wc = torch.tensor([[1.], [0.]], dtype=torch.float64)
    cc = torch.ones(16, 1, 1, dtype=torch.float64)
    dc = fit("conflicting_representation", wc, [Calibration(cc, [-4 * cc])])
    expected_child = torch.tensor([[-1 / 19], [0.]], dtype=torch.float64)
    assert maxabs((wc + dc - expected_child).numpy()) < 1e-12
    hc = torch.tensor([[0.5], [1.], [2.], [3.]], dtype=torch.float64)
    collision = transition_metrics(wc, dc, hc, -4 * hc, torch.zeros(4, dtype=torch.int64))
    collision["child_weight"] = (wc + dc).tolist()
    collision["exact_child_first_row"] = "-1/19"
    assert collision["recovered"] == 4 and collision["lost"] == 4
    assert collision["changed_mse_after"] < collision["changed_mse_before"]

    pooled = fit("pooled", w, groups, references=ref, ridge=0.75)
    reordered = fit("reordered", w, list(reversed(groups)), references=ref, ridge=0.75)
    separate = [fit("separate_" + str(i), w, [group], references=ref, ridge=0.75) for i, group in enumerate(groups)]
    averaged = sum(separate) / len(separate)
    # Exact orthogonal Hadamard block with a fifth unchanged coordinate.
    q = torch.eye(5, dtype=torch.float64)
    q[:4, :4] = torch.tensor([[1, 1, 1, 1], [1, -1, 1, -1], [1, 1, -1, -1], [1, -1, -1, 1]], dtype=torch.float64) / 2
    rotate = lambda group: Calibration(group.clean @ q, [v @ q for v in group.changed], group.wrist @ q)
    rotated = fit("rotated", w @ q, [rotate(group) for group in groups], references=References(ref.scene @ q, ref.wrist @ q), ridge=0.75)
    pooling = {"task_order_max_absolute_error": maxabs((pooled - reordered).numpy()),
               "separate_average_max_absolute_difference": maxabs((pooled - averaged).numpy()),
               "orthogonal_equivariance_max_absolute_error": maxabs((rotated - pooled @ q).numpy())}
    assert pooling["task_order_max_absolute_error"] < 1e-10
    assert pooling["orthogonal_equivariance_max_absolute_error"] < 1e-10
    assert pooling["separate_average_max_absolute_difference"] > 1e-6
    assert len(calls) == 20
    assert hashlib.sha256(source.read_bytes()).hexdigest() == actual_hash
    result = {"status": "passed", "scope": "Pinned official solver on synthetic mechanism cases; not fresh robot or trading results",
              "repository": "DSBA-Lab/WSP4VLA", "commit": COMMIT, "source_sha256": actual_hash,
              "python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__, "device": "cpu", "threads": 1,
              "least_squares": least_squares, "identity": identities, "recoverable": recoverable,
              "conflicting_representation": collision, "pooling": pooling, "fit_calls": calls,
              "fit_call_count": len(calls), "autograd_calls": 0, "optimizer_updates": 0, "external_llm_calls": 0,
              "robot_rollouts": 0, "trading_checkpoint_reads": 0, "production_writes": 0,
              "wall_seconds": time.perf_counter() - start_wall, "cpu_seconds": time.process_time() - start_cpu,
              "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ["status", "fit_call_count", "wall_seconds", "cpu_seconds", "pooling"]}))
    print(json.dumps({"recoverable": [{k: r[k] for k in ["method", "edited_changed_correct", "retained", "lost"]} for r in recoverable], "collision": collision}))


if __name__ == "__main__":
    main()
