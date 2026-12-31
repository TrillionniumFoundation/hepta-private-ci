"""Real supervised fixed-feature speech fitting; private tensors stay private.

The ridge arm uses no backward/GD. It does not solve the original tanh/NDU
objective in closed form. Execution requires the operator's frozen protocol.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time

BOOT_WALL, BOOT_CPU = time.perf_counter(), time.process_time()
import numpy as np
import torch

MANIFEST_SHA = "9b986220869f21e3cbdda99636c55c928f42d582808f363cda7a1883c6c3b9da"
CACHE_SHA = "107cdf99d7271091256b23d65f25c85cd44422311078da270e82d5f079552a5c"
PARENT_SHA = "712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed"
GENERATION = "a3e1fdbfd7f1e237f2f8f4ef669ac5c727904311a5b8ca42bc3442215cfe0707"
COMMIT = "82655405824dbd8bd56d55fd86ae0d11ae35d849"
THEORY_SHA = "45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7"
MACHINE_PROTOCOL_SHA = "d8e3c5002c889a2c29373edc47b57c5140a3ebba9049f33cd9c0d3347c80cb40"
SOURCES = {
    "training_implicit_ndu": "b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f",
    "training_cotangents": "5b34805ecb0f59b5dff313c3ac183d7a8d51b65c53b425848ad47bef8f18b205",
    "training_law": "ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f",
}
B_SAFE, B_CONVEX = .5 * math.log(2) - 2.**-20, .5 * math.log(2)
GRID = sorted({k / 16 for k in range(17)} | {2.**-k for k in range(5, 13)})
ZERO, ACCEPT = 2.**-40, 8e-12
SPLITS = ("train", "val", "test")
PARAMETER_KEYS = ["models.speech.model.decoder.2.weight", "models.speech.model.decoder.2.bias"]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(array):
    a = np.ascontiguousarray(array)
    return {"shape": list(a.shape), "dtype": str(a.dtype), "bytes": a.nbytes,
            "sha256": hashlib.sha256(a.tobytes()).hexdigest()}


def parameter_identity(w, b):
    values = {"W": identity(w.detach().numpy()), "b": identity(b.detach().numpy())}
    return {"arrays": values, "sha256": hashlib.sha256(canonical(values)).hexdigest()}


class Meter:
    def __init__(self):
        self.counts = dict.fromkeys(("training_runs", "supervised_fit_calls", "closed_form_fit_calls", "SVD_calls",
            "linear_system_rhs_solved", "gradient_attempts", "gradient_evaluations", "gradient_completed", "backward_calls",
            "original_F_calls", "implicit_root_calls", "implicit_scalar_iterations", "trial_points_considered",
            "zero_step_score_cache_hits", "candidate_parameter_sets_constructed", "accepted_updates",
            "head_batch_forward_calls", "head_batch_forward_completed", "head_examples_forwarded",
            "in_memory_head_serializations", "private_candidate_serializations"), 0)
        self.phases = {}

    def add(self, name, amount=1):
        self.counts[name] = self.counts.get(name, 0) + int(amount)

    @contextlib.contextmanager
    def timed(self, name):
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            yield
        finally:
            row = self.phases.setdefault(name, {"calls": 0, "wall_seconds": 0., "cpu_seconds": 0.})
            row["calls"] += 1
            row["wall_seconds"] += time.perf_counter() - wall
            row["cpu_seconds"] += time.process_time() - cpu

    def report(self):
        return {"counts": dict(self.counts), "phases": dict(self.phases),
                "phase_times_are_nested_not_additive": True}


def load_sources(directory):
    modules = {}
    for name, expected in SOURCES.items():
        path = Path(directory) / (name + ".py")
        require(sha(path) == expected, "original objective source identity mismatch: " + name)
        require(name not in sys.modules, "uncontrolled prior module import: " + name)
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        modules[name] = module
    return modules


def load_cache(cache_path, manifest_path):
    require(sha(manifest_path) == MANIFEST_SHA, "manifest identity mismatch")
    require(sha(cache_path) == CACHE_SHA, "cache identity mismatch")
    m = json.loads(Path(manifest_path).read_text())
    require(m["schema"] == "hepta.wsp.speech-cache.npz.v1" and m["arm"] == "original_ndu", "cache schema/arm")
    require(m["checkpoint"]["sha256"] == PARENT_SHA and m["checkpoint_generation"] == GENERATION, "parent identity")
    require(m["source_commit"] == COMMIT and m["ndarray_archive"]["sha256"] == CACHE_SHA, "cache provenance")
    for name, digest in SOURCES.items():
        entries = [v for k, v in m["source_files"].items() if k.endswith("/" + name + ".py")]
        require(len(entries) == 1 and entries[0]["sha256"] == digest, "manifest objective source identity")
    expected = {"W0", "b0"} | {s + "_" + k for s in SPLITS for k in (
        "H", "Z", "targets", "lengths", "mse_reference", "image_mse", "image_continuation", "speech_continuation")}
    with np.load(cache_path, allow_pickle=False) as archive:
        require(set(archive.files) == expected == set(m["arrays"]), "cache array key set")
        arrays = {k: np.ascontiguousarray(archive[k]) for k in archive.files}
    for k, a in arrays.items():
        require(identity(a) == m["arrays"][k], "array identity mismatch: " + k)
        require(np.isfinite(a).all(), "nonfinite cache array: " + k)
        require(a.dtype == (np.dtype("int64") if k.endswith("_lengths") else np.dtype("float64")), "cache dtype: " + k)
    require(arrays["W0"].shape == (4096, 64) and arrays["b0"].shape == (4096,), "head shape")
    for s in SPLITS:
        support = m["support"][s]
        require(support["batch_offsets"] == list(range(0, 65, 8)), "batch layout")
        require(len(support["sample_ids"]) == len(set(support["sample_ids"])) == len(support["source_rows"]) == 64, "atom order")
        require(arrays[s + "_H"].shape == (64, 64), "hidden shape")
        require(arrays[s + "_Z"].shape == arrays[s + "_targets"].shape == (64, 4096), "target/logit shape")
        lengths = arrays[s + "_lengths"]
        require(lengths.shape == (64,) and np.all((lengths >= 1) & (lengths <= 4096)), "valid lengths")
        mask = np.arange(4096)[None, :] < lengths[:, None]
        require(np.max(np.abs(arrays[s + "_targets"][mask])) <= 1, "valid target outside original support")
        for key in ("mse_reference", "image_mse", "image_continuation", "speech_continuation"):
            require(arrays[s + "_" + key].shape == (64,), "terminal shape")
        require(np.min(arrays[s + "_image_mse"]) >= 0 and np.min(arrays[s + "_mse_reference"]) >= 0, "negative cached MSE")
        require(np.max(np.abs(arrays[s + "_image_continuation"] + .25 + arrays[s + "_image_mse"])) <= 1e-12, "image terminal consistency")
        require(np.max(np.abs(arrays[s + "_speech_continuation"] + .25 + .5 * arrays[s + "_mse_reference"])) <= 1e-12, "speech terminal consistency")
    return arrays, m


def mse_report(values):
    a = values.detach().numpy()
    q = np.quantile(a, [.5, .9, .95])
    return {"mean": float(a.mean()), "p50": float(q[0]), "p90": float(q[1]),
            "p95": float(q[2]), "max": float(a.max()), "per_example": a.tolist()}


class Engine:
    def __init__(self, arrays, manifest, modules):
        self.a = {k: torch.from_numpy(v) for k, v in arrays.items()}
        self.m, self.law, self.implicit = manifest, modules["training_law"], modules["training_implicit_ndu"]
        self.trace = self.implicit.Trace()
        self.mask = {s: torch.arange(4096)[None, :] < self.a[s + "_lengths"][:, None] for s in SPLITS}
        self.w0, self.b0 = self.a["W0"], self.a["b0"]

    def head(self, w, b, split, meter):
        h = self.a[split + "_H"]
        chunks = []
        for i in range(0, 64, 8):
            meter.add("head_batch_forward_calls")
            chunks.append(torch.nn.functional.linear(h[i:i + 8], w, b))
            meter.add("head_batch_forward_completed")
            meter.add("head_examples_forwarded", 8)
        return torch.cat(chunks)

    def score(self, prediction, z, split, meter):
        meter.add("original_F_calls")
        meter.add("masked_MSE_calls")
        meter.add("target_scalar_accesses_for_MSE", int(self.mask[split].sum()))
        mse = ((prediction - self.a[split + "_targets"]).square() * self.mask[split]).sum(1) / self.a[split + "_lengths"]
        y = torch.cat((self.a[split + "_image_continuation"], -.25 - .5 * mse))
        stats = self.law.moments(y, .1)
        return {"z": z, "prediction": prediction, "mse": mse, "y": y, "stats": stats, "F": stats["rhs"]}

    def evaluate(self, w, b, split, meter):
        z = self.head(w, b, split, meter)
        return self.score(torch.tanh(z), z, split, meter)

    def root(self, evaluation, meter):
        with meter.timed("original_root_confirmation"), torch.no_grad():
            self.law.capacity(self.trace, forwards=1, backwards=0)
            meter.add("implicit_root_calls")
            y = evaluation["y"].detach()
            trace_start = len(self.trace.records)
            try:
                u = self.implicit.ndu_backup(y, torch.zeros_like(y), torch.zeros((), dtype=torch.float64), self.law.profile(.1), self.trace)
            finally:
                meter.add("implicit_scalar_iterations", sum(row["scalar_iterations"] for row in self.trace.records[trace_start:]))
            meter.add("original_F_calls")  # original summary calls moments once again
            evaluation["ndu"] = self.law.summary(y, u, .1)
            evaluation["ndu"]["residual"] = self.trace.records[-1].get("residual")

    def replay(self, split, meter):
        with torch.no_grad():
            e = self.evaluate(self.w0, self.b0, split, meter)
            self.root(e, meter)
            diffs = {
                "Z_maxabs": float((e["z"] - self.a[split + "_Z"]).abs().max()),
                "prediction_maxabs": float((e["prediction"] - torch.tanh(self.a[split + "_Z"])).abs().max()),
                "MSE_maxabs": float((e["mse"] - self.a[split + "_mse_reference"]).abs().max()),
            }
            reference = self.m["original_joint_objectives"][split]["own"]
            diffs.update({k + "_abs": abs(e["ndu"][k] - reference[k]) for k in ("rhs", "value")})
            require(max(diffs[k] for k in ("Z_maxabs", "prediction_maxabs", "MSE_maxabs")) <= 1e-12, "parent cache replay failed: " + split)
            require(max(diffs[k] for k in ("rhs_abs", "value_abs")) <= 2e-12, "parent original objective replay failed: " + split)
            return e, diffs


def evaluation_report(engine, e, split, parent):
    z = e["z"][engine.mask[split]]
    return {"speech_MSE": mse_report(e["mse"]), "image_MSE": mse_report(engine.a[split + "_image_mse"]),
            "NDU": e["ndu"], "valid_logits": {
                "max_abs": float(z.abs().max()), "max_change_from_parent": float((e["z"] - parent["z"])[engine.mask[split]].abs().max()),
                "fraction_in_b_safe": float((z.abs() <= B_SAFE).double().mean()),
                "fraction_in_convex_domain": float((z.abs() <= B_CONVEX).double().mean()),
                "minimum_b_safe_margin": float((B_SAFE - z.abs()).min())}}


def parameter_change(w, b, w0, b0):
    dw, db = w - w0, b - b0
    nw, nb = float(torch.linalg.vector_norm(dw)), float(torch.linalg.vector_norm(db))
    pw, pb = float(torch.linalg.vector_norm(w0)), float(torch.linalg.vector_norm(b0))
    return {"delta_W_frobenius": nw, "delta_b_l2": nb,
            "relative_parent_head_l2": math.hypot(nw, nb) / math.hypot(pw, pb),
            "relative_parent_W_frobenius": nw / pw if pw else None,
            "relative_parent_b_l2": nb / pb if pb else None,
            "changed_W_elements": int(torch.count_nonzero(dw)), "changed_b_elements": int(torch.count_nonzero(db))}


def ridge_direction(engine, meter, log):
    with meter.timed("ridge_fit"):
        meter.add("supervised_fit_calls")
        meter.add("closed_form_fit_calls")
        h = engine.a["train_H"].numpy()
        x = np.column_stack((h, np.ones(64)))
        theta = np.column_stack((engine.w0.numpy(), engine.b0.numpy()))
        z0 = x @ theta.T
        target, lengths = engine.a["train_targets"].numpy(), engine.a["train_lengths"].numpy()
        log["proxy_logit_max_difference_from_hook"] = float(np.max(np.abs(z0 - engine.a["train_Z"].numpy())))
        d = np.zeros((65, 4096), dtype=np.float64)
        groups = {}
        for j in range(4096):
            groups.setdefault((lengths > j).tobytes(), []).append(j)
        log["svd_groups"] = []
        for indices in groups.values():
            valid = lengths > indices[0]
            count = int(valid.sum())
            if not count:
                log["inactive_output_columns"] = len(indices)
                continue
            idx = np.asarray(indices)
            root_c = 1 / np.sqrt(64. * lengths[valid])
            with meter.timed("svd_factorization"):
                meter.add("SVD_calls")
                u, singular, vh = np.linalg.svd(root_c[:, None] * x[valid], full_matrices=False)
            with meter.timed("svd_solve"):
                meter.add("linear_system_rhs_solved", len(indices))
                meter.add("target_scalar_accesses_for_proxy", count * len(indices))
                proxy = np.arctanh(np.clip(target[np.ix_(valid, idx)], -1 + 2.**-15, 1 - 2.**-15))
                residual = proxy - z0[np.ix_(valid, idx)]
                d[:, idx] = vh.T @ ((singular / (singular * singular + 2.**-22))[:, None] * (u.T @ (root_c[:, None] * residual)))
            log["svd_groups"].append({"rows": count, "outputs": len(indices), "singular_min": float(singular.min()), "singular_max": float(singular.max())})
        require(np.isfinite(d).all(), "ridge returned nonfinite direction")
        return torch.from_numpy(np.ascontiguousarray(d[:-1].T)), torch.from_numpy(d[-1].copy())


def gradient_direction(engine, w, b, meter):
    with meter.timed("GD_gradient"):
        meter.add("gradient_attempts")
        wg, bg = w.detach().clone().requires_grad_(), b.detach().clone().requires_grad_()
        e = engine.evaluate(wg, bg, "train", meter)
        meter.add("backward_calls")
        meter.add("gradient_evaluations")
        dw, db = torch.autograd.grad(e["F"], (wg, bg))
        meter.add("gradient_completed")
        return dw.detach(), db.detach()


def search(engine, w, b, current, dw, db, meter, step):
    with meter.timed("direction_normalization_and_radius"), torch.no_grad():
        require(bool(torch.isfinite(dw).all() and torch.isfinite(db).all()), "nonfinite direction")
        raw_z = engine.head(dw, db, "train", meter)
        scale = float(raw_z[engine.mask["train"]].abs().max())
        require(math.isfinite(scale), "nonfinite logit direction")
        step["direction"] = {"raw_W_frobenius": float(torch.linalg.vector_norm(dw)),
                             "raw_b_l2": float(torch.linalg.vector_norm(db)), "normalizer": scale}
        if scale <= ZERO:
            step["status"] = "NUMERICALLY_ZERO_DIRECTION"
            return w, b, current, False
        dw, db = dw / scale, db / scale
        require(bool(torch.isfinite(dw).all() and torch.isfinite(db).all()), "nonfinite normalized parameters")
        dz = engine.head(dw, db, "train", meter)[engine.mask["train"]]
        z = current["z"][engine.mask["train"]]
        require(bool(torch.isfinite(dz).all()), "nonfinite normalized direction")
        step["direction"].update(normalized_W_frobenius=float(torch.linalg.vector_norm(dw)),
                                 normalized_b_l2=float(torch.linalg.vector_norm(db)),
                                 normalized_valid_logit_max=float(dz.abs().max()))
        nz = dz != 0
        radius = float(((B_SAFE - torch.sign(dz[nz]) * z[nz]) / dz[nz].abs()).min())
        alpha_max = min(1., .99 * radius)
        step.update(slab_radius=radius, alpha_max=alpha_max)
        alphas = sorted(set(alpha_max * a for a in GRID)) if alpha_max > 0 else [0.]
        step["duplicate_alpha_count"] = len(GRID) - len(alphas) if alpha_max > 0 else 0
    best_w, best_b, best_e, best_alpha = w, b, current, 0.
    step["trials"] = []
    with meter.timed("grid_search"), torch.no_grad():
        for alpha in alphas:
            meter.add("trial_points_considered")
            row = {"alpha": alpha}
            step["trials"].append(row)
            if alpha == 0:
                meter.add("zero_step_score_cache_hits")
                e, cw, cb = current, w, b
                row["score_reused"] = True
            else:
                meter.add("candidate_parameter_sets_constructed")
                cw, cb = (w + alpha * dw).to(w.dtype).contiguous(), (b + alpha * db).to(b.dtype).contiguous()
                require(bool(torch.isfinite(cw).all() and torch.isfinite(cb).all()), "nonfinite candidate")
                cz = engine.head(cw, cb, "train", meter)
                require(bool(torch.isfinite(cz).all()), "nonfinite candidate logits")
                margin = float((B_SAFE - cz[engine.mask["train"]].abs()).min())
                row["post_cast_slab_margin"] = margin
                if margin < 0:
                    row["status"] = "POST_CAST_SLAB_REJECTED"
                    continue
                e = engine.score(torch.tanh(cz), cz, "train", meter)
            row.update(status="SCORED", F=float(e["F"]), speech_MSE=mse_report(e["mse"]),
                       NDU_moments={k: float(v) for k, v in e["stats"].items()})
            if float(e["F"]) > float(best_e["F"]):
                best_w, best_b, best_e, best_alpha = cw, cb, e, alpha
    gain = float(best_e["F"]) - float(current["F"])
    step.update(best_observed_alpha=best_alpha, best_observed_delta_F=gain)
    accepted = best_alpha > 0 and gain >= ACCEPT
    step["chosen_alpha"] = best_alpha if accepted else 0.
    step["status"] = "ACCEPTED_TRAIN_STEP" if accepted else ("NO_POSITIVE_FEASIBLE_RADIUS" if alpha_max <= 0 else "NO_TRAIN_IMPROVEMENT")
    if accepted:
        meter.add("accepted_updates")
        return best_w, best_b, best_e, True
    return w, b, current, False


def roundtrip_head(w, b, meter):
    with meter.timed("head_serialization_roundtrip"):
        meter.add("in_memory_head_serializations")
        buffer = io.BytesIO()
        np.savez(buffer, W=w.numpy(), b=b.numpy())
        buffer.seek(0)
        with np.load(buffer, allow_pickle=False) as archive:
            rw, rb = torch.from_numpy(archive["W"].copy()), torch.from_numpy(archive["b"].copy())
        require(parameter_identity(w, b) == parameter_identity(rw, rb), "head roundtrip identity changed")
        return rw, rb


def train_arm(name, engine, parent, meter):
    report = {"method": name, "training_data_fit_method": True, "steps": [], "failures": []}
    w, b, current = engine.w0, engine.b0, parent
    with meter.timed("training_arm_total"):
        if float(parent["z"][engine.mask["train"]].abs().max()) > B_SAFE:
            report["status"] = "PARENT_OUTSIDE_B_SAFE"
        else:
            meter.add("training_runs")
            try:
                for index in range(1 if name == "ridge" else 8):
                    step = {"index": index, "parent_F": float(current["F"])}
                    report["steps"].append(step)
                    dw, db = ridge_direction(engine, meter, step) if name == "ridge" else gradient_direction(engine, w, b, meter)
                    w, b, current, accepted = search(engine, w, b, current, dw, db, meter, step)
                    report["status"] = step["status"]
                    if not accepted:
                        break
                if name == "gd" and len(report["steps"]) == 8 and accepted:
                    report["status"] = "GD_STEP_BUDGET_REACHED"
            except (ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError) as exc:
                report["status"] = "METHOD_STOPPED_ON_ERROR"
                report["failures"].append({"type": type(exc).__name__, "message": str(exc)})
        require(meter.counts.get("trial_points_considered", 0) <= (25 if name == "ridge" else 200), "trial budget exceeded")
        require(meter.counts.get("gradient_evaluations", 0) <= (0 if name == "ridge" else 8), "gradient budget exceeded")
        before = parameter_identity(w, b)
        try:
            with meter.timed("final_train_recheck"), torch.no_grad():
                w, b = roundtrip_head(w, b, meter)
                checked = engine.evaluate(w, b, "train", meter)
                engine.root(checked, meter)
                changed = before != parameter_identity(engine.w0, engine.b0)
                report["recheck"] = {"delta_F_from_original": float(checked["F"] - parent["F"]),
                                     "delta_U_from_original": checked["ndu"]["value"] - parent["ndu"]["value"],
                                     "repeat_F_difference": float(checked["F"] - current["F"]), "identity_exact": True}
                if changed:
                    require(float(checked["z"][engine.mask["train"]].abs().max()) <= B_SAFE, "final train slab failed")
                    require(report["recheck"]["delta_F_from_original"] >= ACCEPT, "final train F failed")
                    require(report["recheck"]["delta_U_from_original"] >= 0, "final train U failed")
                current = checked
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            report["status"] = "RECHECK_FAILED"
            report["failures"].append({"type": type(exc).__name__, "message": str(exc), "rejected_parameter_identity": before})
            w, b, current = engine.w0, engine.b0, parent
        report["parameter_identity"] = parameter_identity(w, b)
        report["parameter_change"] = parameter_change(w, b, engine.w0, engine.b0)
        report["retained_nonzero_edit"] = report["parameter_identity"] != parameter_identity(engine.w0, engine.b0)
        report["splits"] = {"train": evaluation_report(engine, current, "train", parent)}
    return {"w": w, "b": b, "evaluations": {"train": current}, "report": report}


def private_json(path, value):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(canonical(value) + b"\n")


def export_candidate(name, bundle, directory, provenance, meter):
    with meter.timed("private_candidate_export"):
        data = {"W": bundle["w"].numpy(), "b": bundle["b"].numpy()}
        for split, evaluation in bundle["evaluations"].items():
            data[split + "_prediction"] = evaluation["prediction"].numpy()
            data[split + "_mse"] = evaluation["mse"].numpy()
        ids = {k: identity(v) for k, v in data.items()}
        path = directory / (name + ".candidate.npz")
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
            np.savez(handle, **data)
        meter.add("private_candidate_serializations")
        with np.load(path, allow_pickle=False) as archive:
            require(set(archive.files) == set(data), "private candidate roundtrip keys")
            require(all(identity(archive[k]) == ids[k] for k in archive.files), "private candidate roundtrip identity")
        entry = {"file": path.name, "bytes": path.stat().st_size, "sha256": sha(path)}
        selection = {k: bundle["report"][k] for k in ("status", "retained_nonzero_edit", "parameter_identity", "parameter_change")}
        meta = {"schema": "hepta.wsp.speech-private-candidate.v1", "arm": name,
                "provenance": provenance, "parameter_keys": PARAMETER_KEYS,
                "candidate": entry, "arrays": ids, "training_selection": selection,
                "prediction_includes_padding": True, "mask_and_order_from_frozen_cache_manifest": True,
                "production_checkpoint_written": False}
        sidecar = directory / (name + ".candidate.json")
        private_json(sidecar, meta)
        return {"npz": entry, "manifest": {"file": sidecar.name, "sha256": sha(sidecar)},
                "raw_tensors_are_private": True, "roundtrip_arrays_identical": True}


def baseline(name, engine, parent, meter):
    with meter.timed("baseline_training_total"), torch.no_grad():
        vector = torch.zeros(4096, dtype=torch.float64)
        if name == "train_mean":
            with meter.timed("coordinate_mean_fit"):
                meter.add("training_runs")
                meter.add("supervised_fit_calls")
                mask = engine.mask["train"]
                meter.add("target_scalar_accesses_for_fit", int(mask.sum()))
                count = mask.sum(0)
                vector = ((engine.a["train_targets"] * mask).sum(0) / count.clamp_min(1)).clamp(-1 / 3, 1 / 3)
        prediction, z = vector.expand(64, -1), torch.atanh(vector).expand(64, -1)
        e = engine.score(prediction, z, "train", meter)
        engine.root(e, meter)
        report = {"method": name, "status": "EXTERNAL_STATELESS_BASELINE", "adoptable_head": False,
                  "parameter_change": None, "logits_are_effective_atanh_prediction_not_model_parameters": True,
                  "prediction_vector_identity": identity(vector.numpy()),
                  "splits": {"train": evaluation_report(engine, e, "train", parent)}}
    return {"vector": vector, "evaluations": {"train": e}, "report": report}


def execute(args, report, meters):
    shared = meters["shared"]
    with shared.timed("source_cache_load_validation"):
        protocol_path = Path(__file__).with_name("PROTOCOL.json")
        require(sha(protocol_path) == MACHINE_PROTOCOL_SHA, "machine protocol identity mismatch")
        protocol = json.loads(protocol_path.read_text())
        require(protocol["theory_protocol_sha256"] == THEORY_SHA, "machine protocol binding")
        require(sha(args.theory_protocol) == THEORY_SHA, "theory protocol identity mismatch")
        arrays, manifest = load_cache(args.cache, args.manifest)
        modules = load_sources(args.ndu_source_dir)
        engine = Engine(arrays, manifest, modules)
        report["original_implicit_trace"] = engine.trace.records
        report["provenance"] = {
            "checkpoint_sha256": PARENT_SHA, "checkpoint_generation": GENERATION, "source_commit": COMMIT,
            "cache_sha256": CACHE_SHA, "cache_manifest_sha256": MANIFEST_SHA,
            "source_freeze_sha256": manifest["source_freeze_sha256"],
            "prepared_manifest_sha256": manifest["prepared_manifest_sha256"],
            "source_result_sha256": manifest["source_result_sha256"],
            "support_sha256": {s: hashlib.sha256(canonical(manifest["support"][s])).hexdigest() for s in SPLITS},
            "runner_sha256": sha(__file__), "machine_protocol_sha256": sha(protocol_path),
            "theory_protocol_sha256": THEORY_SHA, "original_objective_source_sha256": SOURCES}
        report["shared_preparation"] = {
            "feature_extraction": {k: manifest["feature_execution_receipt"][k] for k in (
                "total_cpu_seconds", "total_wall_seconds", "forward_attempts", "forward_completed", "examples_forwarded",
                "batches_forwarded", "image_forward_calls", "backward_calls", "optimization_steps")},
            "format_export": protocol["inherited_format_export_cost"],
            "cache_network_transfer_performed_by_this_runner": False,
            "earlier_transfer_time_unavailable": True}
    with shared.timed("parent_train_replay"):
        parents = {}
        parents["train"], differences = engine.replay("train", shared)
        report["parent_replay"] = {"train": differences}
        report["parent"] = {"parameter_identity": parameter_identity(engine.w0, engine.b0),
                            "splits": {"train": evaluation_report(engine, parents["train"], "train", parents["train"])}}
    bundles, report["methods"] = {}, {}
    for name in ("ridge", "gd"):
        bundles[name] = train_arm(name, engine, parents["train"], meters[name])
        report["methods"][name] = bundles[name]["report"]
    for name in ("zero", "train_mean"):
        bundles[name] = baseline(name, engine, parents["train"], meters[name])
        report["methods"][name] = bundles[name]["report"]
    def selection_identity():
        return {name: (parameter_identity(bundle["w"], bundle["b"]) if name in ("ridge", "gd")
                       else identity(bundle["vector"].numpy())) for name, bundle in bundles.items()}
    locked = selection_identity()
    report["training_selection_lock_sha256"] = hashlib.sha256(canonical(locked)).hexdigest()
    report["all_training_choices_frozen_before_development"] = True
    with torch.no_grad():
        for split in ("val", "test"):
            with shared.timed("parent_development_replay"):
                parents[split], report["parent_replay"][split] = engine.replay(split, shared)
                report["parent"]["splits"][split] = evaluation_report(engine, parents[split], split, parents[split])
            for name, bundle in bundles.items():
                meter = meters[name]
                with meter.timed("development_evaluation"):
                    if name in ("ridge", "gd"):
                        e = engine.evaluate(bundle["w"], bundle["b"], split, meter)
                    else:
                        vector = bundle["vector"]
                        e = engine.score(vector.expand(64, -1), torch.atanh(vector).expand(64, -1), split, meter)
                    engine.root(e, meter)
                    bundle["evaluations"][split] = e
                    bundle["report"]["splits"][split] = evaluation_report(engine, e, split, parents[split])
    require(selection_identity() == locked, "training selection changed after development access")
    report["original_implicit_trace"] = engine.trace.records
    for name in ("ridge", "gd"):
        bundles[name]["report"]["private_candidate"] = export_candidate(name, bundles[name], args.private_output_dir, report["provenance"], meters[name])
    failures = any(bundles[name]["report"]["failures"] or bundles[name]["report"]["status"] == "PARENT_OUTSIDE_B_SAFE" for name in ("ridge", "gd"))
    report["status"] = "COMPLETED_WITH_METHOD_FAILURES" if failures else "COMPLETED"
    return 2 if failures else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "manifest", "ndu-source-dir", "private-output-dir", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    default_theory = Path(__file__).resolve().parents[3] / "research/hcsn_free_boundary_flow_20261230/WSP_SPEECH_EDIT_PROTOCOL.zh.md"
    parser.add_argument("--theory-protocol", type=Path, default=default_theory)
    args = parser.parse_args()
    require(not args.output.exists(), "public output already exists; choose a new path")
    receipt_path = args.output.with_name(args.output.name + ".write.json")
    require(not receipt_path.exists(), "public write receipt already exists; choose a new path")
    require(not args.private_output_dir.exists(), "private output directory already exists; choose a new path")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.private_output_dir.mkdir(parents=True, mode=0o700, exist_ok=False)
    torch.set_num_threads(1)
    meters = {k: Meter() for k in ("shared", "ridge", "gd", "zero", "train_mean")}
    result = {"schema": "hepta.wsp.speech-fixed-feature-results.v1", "status": "STARTED",
              "scope": "Real supervised fitting of a frozen speech head; heldouts are development evidence; no full-model speed or architecture ranking claim.",
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "torch": torch.__version__,
                              "platform": platform.platform(), "device": "cpu", "dtype": "float64",
                              "torch_threads": torch.get_num_threads(), "torch_interop_threads": torch.get_num_interop_threads(),
                              "thread_environment": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
              "production_checkpoint_written": False, "full_model_forward_calls_in_this_runner": 0,
              "native_HIA_calls": 0, "residual_diagnostics_are_outward_bounds": False,
              "F_call_accounting": "original_F_calls counts explicit training_law.moments invocations, including summary; the implicit solver's internal rhs evaluation is included in root work, not this counter.",
              "trial_U_roots_not_computed": "Trials use original 128-atom F; U roots confirm parent, final heads, and stateless baselines."}
    status = 1
    try:
        status = execute(args, result, meters)
    except Exception as exc:
        message = str(exc)
        for key, value in vars(args).items():
            message = message.replace(str(value), "<" + key + ">")
        result["status"] = "FAILED"
        result["failure"] = {"type": type(exc).__name__, "message": message}
    result["costs"] = {k: v.report() for k, v in meters.items()}
    wall, cpu = time.perf_counter() - BOOT_WALL, time.process_time() - BOOT_CPU
    prepared = result.get("shared_preparation", {})
    prior_wall = sum(prepared.get(k, {}).get("total_wall_seconds", 0.) for k in ("feature_extraction", "format_export"))
    prior_cpu = sum(prepared.get(k, {}).get("total_cpu_seconds", 0.) for k in ("feature_extraction", "format_export"))
    result["total_cost"] = {"runner_wall_seconds_before_public_write": wall, "runner_cpu_seconds_before_public_write": cpu,
                            "including_shared_preparation_wall_seconds": wall + prior_wall,
                            "including_shared_preparation_cpu_seconds": cpu + prior_cpu,
                            "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                            "device_kernel_time_unavailable": True,
                            "cost_scope": "Includes imports, loading, validation, all method fits/trials, diagnostics, root checks, development and private exports. Public final JSON write is timed in the adjacent receipt."}
    save_wall, save_cpu = time.perf_counter(), time.process_time()
    payload = canonical(result) + b"\n"
    with args.output.open("xb") as handle:
        handle.write(payload)
    receipt = {"schema": "hepta.wsp.speech-result-write.v1", "output_sha256": sha(args.output),
               "output_bytes": len(payload), "public_write_wall_seconds": time.perf_counter() - save_wall,
               "public_write_cpu_seconds": time.process_time() - save_cpu, "exit_code": status}
    with receipt_path.open("xb") as handle:
        handle.write(canonical(receipt) + b"\n")
    print(json.dumps({"status": result["status"], "output_sha256": receipt["output_sha256"], "output_bytes": len(payload), "exit_code": status}))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
