"""Offline audit of Takehi et al., experiment 8. Prints aggregates, writes no weights.

Usage: python verify_sparks.py /path/to/lm_understand-logs/exp8_math [--base model.safetensors]
Required: Python >= 3.10, NumPy >= 1.24. See reproduction/README.md for provenance.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np

REPO = "https://github.com/RikiyaT/lm_understand-logs"
REVISION = "4d09ba6d6a7e891dd8063974dfe81b3d78e3494f"
BASE_REVISION = "2fc06364715b967f1860aea9cf38778875588b17"
BUNDLE = "e5bc919c70c0712aec973945d43fcf4af95726aeac66f35cd40f8f398e4c5673"
P = "runs/p50c/"
RUNS = ("unedited", "p10c", "p25c", "p50c")
SEED = 20261226


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def part(run, i):
    return f"eval/{run}/parts/math500_s{i}of10/math500_per_problem.json"


def load_release(root):
    names = [P + s for s in ("edit/edit.npz", "edit/manifest.json",
                              "work_notes/frozen_weights_manifest.json")]
    for run in RUNS:
        names += [f"eval/{run}/merged.json", *(part(run, i) for i in range(10))]
    data = {}
    digest = hashlib.sha256()
    for name in sorted(names):
        with (root / name).open("rb") as f:
            payload = f.read(1_000_001)
        require(len(payload) <= 1_000_000, f"unexpected file size: {name}")
        digest.update(name.encode() + b"\0" + hashlib.sha256(payload).digest())
        data[name] = payload
    require(digest.hexdigest() == BUNDLE, "release digest mismatch; check checkout and line endings")
    return data


def compare(data):
    """Pair by problem ID. Keep all four within-item samples together."""
    result = {}
    for run in RUNS:
        records = {}
        for i in range(10):
            for item in json.loads(data[part(run, i)]):
                k, y = item["id"], item["correct"]
                require(k not in records, "duplicate question")
                require(len(y) == 4 and set(y) <= {0, 1}, "bad judgment")
                records[k] = sum(y)
        require(len(records) == 500, "missing questions")
        ids = sorted(records)
        correct = np.array([records[k] for k in ids])
        saved = json.loads(data[f"eval/{run}/merged.json"])["math500"]
        acc = float(correct.mean() / 4)
        require(saved["complete"] and saved["problems"] == len(ids)
                and abs(acc - saved["acc"]) < 1e-12, "aggregate mismatch")
        entry = {"accuracy": acc, "correct_of_2000": int(correct.sum()),
                 "reported_cut_share": saved["cut_share"],
                 "reported_mean_tokens": saved["mean_tokens"]}
        if run == RUNS[0]:
            parent_ids, parent = ids, correct
        else:
            require(ids == parent_ids, "problem IDs differ")
            delta = (correct - parent) / 4.0
            rng = np.random.default_rng(SEED)
            means = np.concatenate([
                delta[rng.integers(500, size=(500, 500))].mean(axis=1)
                for _ in range(40)
            ])
            entry.update(delta_vs_base=round(float(delta.mean()), 8),
                         paired_95pct_percentile=np.quantile(means, [.025, .975]).round(8).tolist(),
                         better=int((delta > 0).sum()), tied=int((delta == 0).sum()),
                         worse=int((delta < 0).sum()))
        result[run] = entry
    return result


def read_bf16(path, meta):
    """Read only the named BF16 bytes from a local single-file safetensors release."""
    expected = int(np.prod(meta["shape"])) * 2
    with path.open("rb") as f:
        n = int.from_bytes(f.read(8), "little")
        require(1 < n <= 16_000_000, "bad header length")
        info = json.loads(f.read(n))[meta["name"]]
        start, end = info["data_offsets"]
        require(info["dtype"] == "BF16" and info["shape"] == meta["shape"]
                and 0 <= start <= end and end - start == expected, "base metadata mismatch")
        f.seek(8 + n + start)
        payload = f.read(expected)
    require(len(payload) == expected and hashlib.sha256(payload).hexdigest() == meta["base_sha256"],
            "wrong base tensor")
    return np.frombuffer(payload, dtype="<u2")


def replay_and_revert(source, idx, values, meta):
    working = source.copy()
    before = working[idx].copy()
    require(np.all(before != values), "source already contains patched entries")
    try:
        working[idx] = values
        require(hashlib.sha256(working.tobytes()).hexdigest() == meta["edited_sha256"],
                "wrong edited tensor")
    finally:
        working[idx] = before
        require(np.array_equal(working, source), "restore mismatch")


def audit_patch(data, base):
    manifest = json.loads(data[P + "edit/manifest.json"])
    frozen = json.loads(data[P + "work_notes/frozen_weights_manifest.json"])
    require(len(manifest["tensors"]) == manifest["changed_tensors"] == 2, "unexpected support")
    summary = {}
    with np.load(io.BytesIO(data[P + "edit/edit.npz"]), allow_pickle=False) as patch:
        require(sorted(patch.files) == ["t0_idx", "t0_val", "t1_idx", "t1_val"], "unexpected keys")
        for j, layer in enumerate(("15", "19")):
            meta = manifest["tensors"][j]
            require(meta["name"] == frozen[layer]["name"] ==
                    f"model.language_model.layers.{layer}.mlp.down_proj.weight"
                    and meta["dtype"] == "bfloat16" and meta["form"] == "sparse"
                    and meta["shape"] == frozen[layer]["shape"] == [1024, 3584],
                    "bad tensor specification")
            n, m = meta["shape"]
            idx, values = patch[f"t{j}_idx"], patch[f"t{j}_val"]
            require(idx.dtype == "<i4" and values.dtype == "<u2"
                    and idx.shape == values.shape == (meta["changed_entries"],),
                    "bad sparse array")
            require(idx.min() >= 0 and idx.max() < n * m and np.unique(idx).size == idx.size,
                    "invalid or overlapping entries")
            require(np.all((values & 0x7F80) != 0x7F80), "nonfinite bfloat16")
            rows, cols = np.unique(idx // m), np.unique(idx % m)
            require(cols.tolist() == sorted(frozen[layer]["selected_neurons"])
                    and len(cols) == meta["changed_columns"] == 64
                    and len(rows) == meta["changed_rows"], "support mismatch")
            slots = n * len(cols)
            require(slots == frozen[layer]["changed_values"], "unexpected slot count")
            if base is not None:
                replay_and_revert(read_bf16(base, meta), idx, values, meta)
            summary[layer] = {"rows": len(rows), "columns": len(cols), "selected_slots": slots,
                              "unique_bf16_writes": int(idx.size), "unwritten_slots": slots - int(idx.size)}
    total = sum(x["unique_bf16_writes"] for x in summary.values())
    require(total == manifest["changed_entries_total"], "wrong patch size")
    return summary


def sparse_direction_edit(weight, direction, columns, alpha):
    """Reimplement the unrounded p50c update, assuming column IDs and direction are known."""
    w = np.asarray(weight, dtype=np.float64).copy()
    u = np.asarray(direction, dtype=np.float64)
    selected = np.asarray(columns)
    require(w.ndim == 2 and u.shape == (w.shape[0],) and np.isfinite(w).all()
            and np.isfinite(u).all() and abs(np.linalg.norm(u) - 1.0) < 1e-10
            and np.isfinite(alpha), "invalid direction, scale or matrix")
    require(selected.ndim == 1 and selected.dtype.kind in "iu" and selected.size > 0
            and selected.min() >= 0 and selected.max() < w.shape[1]
            and len(np.unique(selected)) == selected.size, "invalid columns")
    w[:, selected] -= alpha * np.outer(u, u @ w[:, selected])
    require(np.isfinite(w).all(), "nonfinite update")
    return w


def check_formula(data):
    """Algebra check with synthetic W,u and the published column IDs. No model inference."""
    rng = np.random.default_rng(SEED)
    frozen = json.loads(data[P + "work_notes/frozen_weights_manifest.json"])
    for target in frozen.values():
        n, m = target["shape"]
        w = rng.standard_normal((n, m))
        u = rng.standard_normal(n)
        u /= np.linalg.norm(u)
        s = target["selected_neurons"]
        x = rng.standard_normal(m)
        for alpha in (0., 1., 6.):
            edited = sparse_direction_edit(w, u, s, alpha)
            change = edited - w
            require(np.count_nonzero(change) == np.count_nonzero(change[:, s]), "leakage")
            expected = -alpha * u * ((u @ w[:, s]) @ x[s])
            np.testing.assert_allclose(change @ x, expected, rtol=1e-10, atol=1e-10)
            np.testing.assert_allclose(u @ edited[:, s], (1-alpha) * (u @ w[:, s]),
                                       rtol=1e-10, atol=1e-10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exp8_math", type=Path)
    parser.add_argument("--base", type=Path, help="optional Qwen3.5-0.8B model.safetensors")
    args = parser.parse_args()
    data = load_release(args.exp8_math)
    patch = audit_patch(data, args.base)
    scores = compare(data)
    check_formula(data)
    print(json.dumps({
        "source": f"{REPO}/tree/{REVISION}/exp8_math", "files": len(data),
        "bundle_sha256": BUNDLE, "qwen_base_revision": BASE_REVISION,
        "p50c_patch": patch,
        "replayed_and_restored_two_real_base_tensors": args.base is not None,
        "direction_formula_check": "synthetic W,u; published column masks; alpha 0,1,6 passed",
        "inference_rerun": False, "editor_search_rerun": False,
        "math500_recount": scores,
        "paired_bootstrap": {"unit": "problem", "draws": 20000, "seed": SEED,
                            "scope": "pointwise, conditional on the four released runs and saved judgments"}
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
