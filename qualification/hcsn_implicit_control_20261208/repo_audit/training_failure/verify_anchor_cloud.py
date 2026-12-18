"""Read-only verification of the frozen cloud pilot; official test is absent.

This verifies saved checkpoints with the source-matched local FP64 forward.
It does not rerun training, alter the selection rule, or claim a new oracle.
"""
from pathlib import Path
import hashlib
import json
import sys
import time
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = HERE / "anchored_model"
CLOUD = ROOT / "cloud_results/anchored_validation/anchored_validation"
sys.path.insert(0, str(SOURCE))
import model
import sealed_classifier as original


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checkpoint(path):
    with np.load(path, allow_pickle=False) as values:
        return {key: values[key].copy() for key in values.files}


def convert(rows):
    xy = rows[:, :16].astype(np.float64).reshape(-1, 8, 2)/50.-1.
    changes = np.concatenate((np.zeros_like(xy[:, :1]), np.diff(xy, axis=1)), axis=1)
    clock = np.broadcast_to(np.linspace(-1., 1., 8)[None, :, None], (*xy.shape[:2], 1))
    x = np.repeat(np.concatenate((xy, changes, clock), axis=-1), 2, axis=1)
    return x, rows[:, -1].astype(int)


def evaluate(net, params, x, labels):
    logits, mass = [], 0.
    for start in range(0, len(x), 256):
        value = net.forward(params, x[start:start+256])
        logits.append(value["prediction"])
        mass = max(mass, value["mass_error"])
    logits = np.concatenate(logits)
    ce = np.mean(np.logaddexp.reduce(logits, axis=1)-logits[np.arange(len(labels)), labels])
    correct = int(np.sum(logits.argmax(axis=1) == labels))
    return dict(cross_entropy=float(ce), correct=correct, total=len(labels),
                accuracy=correct/len(labels), maximum_mass_error=mass), logits


def main():
    started = time.perf_counter()
    run = CLOUD / "validation_pilot"
    saved = json.loads((run / "RESULT.json").read_text())
    manifest = json.loads((CLOUD / "MANIFEST.json").read_text())
    manifest_errors = [name for name, item in manifest.items()
                       if digest(CLOUD/name) != item["sha256"]
                       or (CLOUD/name).stat().st_size != item["bytes"]]
    qualification = json.loads((CLOUD / "qualification/RESULT.json").read_text())
    source_hashes = saved["protocol"]["source_sha256"]
    source_errors = [name for name, expected in source_hashes.items()
                     if digest(CLOUD/name) != expected or digest(SOURCE/name) != expected]
    assert not manifest_errors and not source_errors
    assert qualification["success"] and qualification["source_sha256"] == source_hashes
    assert digest(CLOUD/"qualification/RESULT.json") == saved["protocol"]["qualification_sha256"]
    with np.load(CLOUD/"data/pendigits_train_only.npz", allow_pickle=False) as values:
        assert values.files == ["train"]
        raw = values["train"].copy()
    rng = np.random.default_rng(20261208851)
    fit, val = [], []
    for label in range(10):
        ids = rng.permutation(np.flatnonzero(raw[:, -1] == label))
        n = len(ids)//5
        val.extend(ids[:n]); fit.extend(ids[n:])
    fit, val = np.sort(fit), np.sort(val)
    with np.load(run/"split.npz", allow_pickle=False) as values:
        assert np.array_equal(values["fit"], fit) and np.array_equal(values["validation"], val)
    assert len(fit) == 5999 and len(val) == 1495
    assert not np.intersect1d(fit, val).size
    assert np.array_equal(np.sort(np.r_[fit, val]), np.arange(len(raw)))
    xfit, yfit = convert(raw[fit]); xval, yval = convert(raw[val])
    first_ids = np.random.default_rng(85101+1000000).permutation(len(fit))[:256]
    checks, pairs = [], []
    for pricing in ("live", "frozen"):
        initial_old = checkpoint(run/f"{pricing}_original_initial.npz")
        initial_new = checkpoint(run/f"{pricing}_anchored_initial.npz")
        anchored = model.Network(pricing=pricing)
        mapped = anchored.to_anchored(initial_old)
        map_error = max(float(np.max(abs(mapped[k]-initial_new[k]))) for k in mapped)
        with np.load(run/f"{pricing}_original_initial_validation.npz", allow_pickle=False) as values:
            old_logits = values["logits"].copy()
        with np.load(run/f"{pricing}_anchored_initial_validation.npz", allow_pickle=False) as values:
            new_logits = values["logits"].copy()
        pairs.append(dict(pricing=pricing, parameter_map_maximum_error=map_error,
                          saved_initial_logit_maximum_difference=float(np.max(abs(old_logits-new_logits)))))
    for row in saved["rows"]:
        pricing, coordinates = row["pricing"], row["coordinates"]
        stem = pricing+"_"+coordinates
        net = original.Network(pricing=pricing) if coordinates == "original" else model.Network(pricing=pricing)
        keys = model.trainable_keys(pricing)
        initial = checkpoint(run/f"{stem}_initial.npz")
        selected = checkpoint(run/f"{stem}_selected.npz")
        final = checkpoint(run/f"{stem}_final.npz")
        winner = min(row["history"], key=lambda item: item["cross_entropy"])
        assert row["selected_epoch"] == winner["epoch"]
        assert digest(run/f"{stem}_selected.npz") == row["selected_sha256"]
        assert digest(run/f"{stem}_final.npz") == row["final_sha256"]
        epoch = checkpoint(run/f"{stem}_epoch{winner['epoch']}.npz")
        assert all(np.array_equal(selected[k], epoch[k]) for k in selected)
        assert sum(selected[k].size for k in keys) == row["trainable_parameters"]
        for step in range(6):
            state = checkpoint(run/f"{stem}_epoch{step}.npz")
            assert np.array_equal(state["scale"], initial["scale"])
            assert np.array_equal(state["center"], initial["center"])
            if pricing == "frozen":
                assert np.array_equal(state["initial_control"], initial["initial_control"])
        selected_metrics, selected_logits = evaluate(net, selected, xval, yval)
        if row["selected_epoch"] == 5:
            final_metrics = selected_metrics
        else:
            final_metrics, _ = evaluate(net, final, xval, yval)
        target = np.eye(10)[yfit[first_ids]]
        first = net.forward(initial, xfit[first_ids], target, gradient=True)
        grads = {k:first["gradient"][k] for k in keys}
        norm = float(np.sqrt(sum(np.sum(g*g) for g in grads.values())))
        factor = min(1., 5./norm)
        updated = {k:v.copy() for k,v in initial.items()}
        for k, value in grads.items():
            g = value*factor
            updated[k] -= .01*g/(np.sqrt(g*g)+1e-8)
        after = net.forward(updated, xfit[first_ids], target)["loss"]
        coordinate_error = None
        if coordinates == "anchored":
            converted = net.to_original(selected)
            old_logits = original.Network(pricing=pricing).forward(converted, xval[:64])["prediction"]
            coordinate_error = float(np.max(abs(old_logits-selected_logits[:64])))
        item = dict(arm=stem, parameters=row["trainable_parameters"], steps=row["optimizer_steps"],
                    clipped_steps=row["gradient_clipped_steps"], selected_epoch=winner["epoch"],
                    selected_metrics=selected_metrics, final_metrics=final_metrics,
                    selected_ce_error=abs(selected_metrics["cross_entropy"]-winner["cross_entropy"]),
                    final_ce_error=abs(final_metrics["cross_entropy"]-row["history"][-1]["cross_entropy"]),
                    accuracy_matches=(selected_metrics["accuracy"]==winner["accuracy"]
                                      and final_metrics["accuracy"]==row["history"][-1]["accuracy"]),
                    first_step_replay=dict(before_ce=first["loss"], after_ce=after, gradient_norm=norm,
                        before_ce_error=abs(first["loss"]-row["first_step"]["before_ce"]),
                        after_ce_error=abs(after-row["first_step"]["after_ce"]),
                        gradient_norm_error=abs(norm-row["first_step"]["gradient_norm"])),
                    trained_anchor_to_original_logit_maximum_error_64=coordinate_error)
        assert item["accuracy_matches"]
        assert item["selected_ce_error"] < 1e-6 and item["final_ce_error"] < 1e-6
        assert item["first_step_replay"]["after_ce_error"] < 1e-7*(1+abs(after))
        checks.append(item)
    result = dict(schema="hcsn.anchored-cloud-independent-replay.v1", success=True,
                  scope="Source/manifest audit, checkpoint forward and first-step replay only; no training or official test.",
                  verified_cloud_files=len(manifest), source_files_checked=len(source_hashes),
                  manifest_errors=manifest_errors, source_errors=source_errors,
                  cloud_result_sha256=digest(run/"RESULT.json"),
                  cloud_qualification_sha256=digest(CLOUD/"qualification/RESULT.json"),
                  train_only_data_sha256=digest(CLOUD/"data/pendigits_train_only.npz"),
                  fit_rows=len(fit), validation_rows=len(val), initial_pairs=pairs, arms=checks,
                  official_test_accessed=False, training_rerun=False,
                  elapsed_seconds=time.perf_counter()-started,
                  verification_source_sha256=digest(Path(__file__)))
    target = HERE/"ANCHOR_CLOUD_REPLAY.json"
    if target.exists():
        raise RuntimeError("Refusing to overwrite independent verification")
    target.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
