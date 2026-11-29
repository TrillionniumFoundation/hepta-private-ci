"""One frozen, dev-only adaptive deployment rule on the original HCSN cohort.

All algorithm choices precede the new held evaluation. Existing held results
were public: this is exploratory replication, never a fresh blind test.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT = Path("/home/qq/.local/share/hepta-research")
NATIVE = ROOT / "hcsn-cremad-e0bf-20261127"
PARENTS = ROOT / "hcsn-sustained-1140569"
OLD = ROOT / "hcsn-rls-edit-1140569"
ORIGINAL = ROOT / "hcsn-9de7-betaedit-study"
SEEDS = (137, 311, 557)
ARMS = ("adaptive_beta", "fixed_beta", "rls32", "task_bp32")
GAINS = (0.125, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.625, 0.75, 1.0)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open("x") as f:
        json.dump(value, f, sort_keys=True, indent=1, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def save_npz(path, **arrays):
    with Path(path).open("xb") as f:
        np.savez_compressed(f, **arrays)


def configure(protocol_path, expected):
    global torch, np, F, beta, core
    if sha(protocol_path) != expected:
        raise ValueError("protocol caller pin changed")
    protocol = read(protocol_path)
    if sha(Path(__file__)) != protocol["runner_sha256"]:
        raise ValueError("frozen runner changed")
    if tuple(protocol["gains"]) != GAINS or tuple(protocol["arms"]) != ARMS:
        raise ValueError("algorithm declaration differs")
    for rel, identity in protocol["source_sha256"].items():
        if sha(ROOT / rel) != identity:
            raise ValueError(("original source changed", rel))
    for rel, identity in protocol["seal_sha256"].items():
        if sha(ROOT / rel) != identity:
            raise ValueError(("original seal changed", rel))
    import torch
    import numpy as np
    from torch.nn import functional as F

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    sys.path[:0] = [str(OLD), str(PARENTS), str(NATIVE / "src")]
    import rls_core as core

    spec = importlib.util.spec_from_file_location(
        "frozen_beta_equation", ROOT / "hcsn-9de7-betaedit.py"
    )
    beta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(beta)
    return protocol


def arrays(path):
    with np.load(path, allow_pickle=False) as source:
        return {name: source[name].copy() for name in source.files}


def load_basis(seed):
    seal = read(OLD / "run/development_seal.json")
    path = OLD / "run" / str(seed) / "basis.npz"
    if sha(path) != seal["parents"][str(seed)]["archive_sha256"]:
        raise ValueError("basis identity")
    values = arrays(path)
    if values["train"].shape != (4984, 96) or values["dev"].shape != (1147, 96):
        raise ValueError("original splits changed")
    if values["text"].shape != (72, 96) or values["W0"].shape != (96, 256):
        raise ValueError("original model interface changed")
    return values


def tensor(array):
    return torch.from_numpy(array.copy())


def quality(scores, labels, stage):
    return beta.metrics(scores, labels, stage)


def improvements(metrics, parent):
    return {
        "current_gain": parent["current"]["nll"] - metrics["current"]["nll"],
        "past_gain": parent["past"]["nll"] - metrics["past"]["nll"]
        if "past" in metrics
        else None,
        "protected_nll_increase": metrics["protected"]["nll"]
        - parent["protected"]["nll"],
        "protected_top1_loss": parent["protected"]["top1"]
        - metrics["protected"]["top1"],
    }


def choose_gain(dev, text, raw, w0, labels, stage, parent_logits):
    """Max current dev benefit under original retention gates; deterministic ties."""
    parent = quality(parent_logits, labels, stage)
    choices = []
    for gain in GAINS:
        head = (w0 + gain * (raw - w0)).float()
        metrics = quality(beta.projected(dev, text, head), labels, stage)
        gains = improvements(metrics, parent)
        feasible = (
            gains["protected_nll_increase"] <= 0.10
            and gains["protected_top1_loss"] <= 0.02
            and (gains["past_gain"] is None or gains["past_gain"] >= 0.05)
        )
        choices.append(
            {
                "gain": gain,
                "metrics": metrics,
                "improvements": gains,
                "retention_feasible": feasible,
                "original_gate": beta.slack(metrics, parent) >= 0,
            }
        )
    feasible = [row for row in choices if row["retention_feasible"]]
    if feasible:
        selected = max(
            feasible,
            key=lambda row: (
                row["improvements"]["current_gain"],
                row["improvements"]["past_gain"]
                if row["improvements"]["past_gain"] is not None
                else 0.0,
                -row["gain"],
            ),
        )
        gain, metrics, status = selected["gain"], selected["metrics"], "SELECTED"
    else:
        # No favorable held result can override a dev-ineligible stage.
        gain, metrics, status = 0.0, parent, "NO_RETENTION_FEASIBLE_CANDIDATE"
    head = (w0 + gain * (raw - w0)).float()
    return head, {
        "stage": stage,
        "gain": gain,
        "status": status,
        "metrics": metrics,
        "parent": parent,
        "dev_gate": beta.slack(metrics, parent) >= 0,
        "candidate_metrics": choices,
    }


def run_writer(values, arm):
    """Actually fit all six stages. Fixed controls retain their original equations."""
    init = time.perf_counter()
    keys, text = tensor(values["train"]).double(), tensor(values["text"])
    labels, ids = tensor(values["train_y"]), values["train_ids"]
    dev, dy, w0 = (
        tensor(values["dev"]),
        tensor(values["dev_y"]),
        tensor(values["W0"]).double(),
    )
    protected = np.flatnonzero(labels.numpy() // 6 >= 6)
    protected = protected[np.argsort(ids[protected], kind="stable")]
    anchor = np.random.default_rng(912731).choice(protected, 128, replace=False)
    anchor = anchor[np.argsort(ids[anchor], kind="stable")]
    anchors = torch.cat((text.double(), keys[anchor]))
    covariance = anchors.T @ anchors / len(anchors)
    template = F.normalize(text.double() @ w0, dim=1)
    w, history = w0.clone(), torch.zeros_like(covariance)
    u, seen, refreshed = beta.cov_basis(covariance), 0, 0
    inverse = (
        torch.linalg.inv(core.prior(w0, anchors, 32)[0]) if arm == "rls32" else None
    )
    parent_logits = beta.projected(dev, text, w0)
    setup_s = time.perf_counter() - init
    cumulative_keys, cumulative_labels = [], []
    raw_heads, heads, traces = {}, {}, []
    for stage in range(6):
        start = time.perf_counter()
        order = np.flatnonzero(labels.numpy() // 6 == stage)
        order = order[np.argsort(ids[order], kind="stable")]
        k = keys[order]
        target = core.target_labels(labels[order], stage)
        v = (k @ w0).norm(dim=1, keepdim=True) * template[target]
        if arm in ("adaptive_beta", "fixed_beta"):
            for offset in range(0, len(k), 32):
                kb, vb = k[offset : offset + 32], v[offset : offset + 32]
                if seen - refreshed >= 1000:
                    u = beta.cov_basis((history / seen + 3000 * covariance) / 3001)
                    refreshed = seen
                delta = beta.write_head(kb, vb - kb @ w, u, history, covariance, 3000)
                if float(delta.norm()) / len(kb) ** 0.5 > 20:
                    raise ValueError("original update guard")
                w = (w + delta).float().double()
                history += kb.T @ kb
                seen += len(kb)
        elif arm == "rls32":
            w, inverse = core.rls_step(w, inverse, k, v)
        elif arm == "task_bp32":
            cumulative_keys.append(k)
            cumulative_labels.append(target)
            all_keys, all_labels = (
                torch.cat(cumulative_keys).float(),
                torch.cat(cumulative_labels),
            )
            w = w.float().detach().clone().requires_grad_(True)
            optimizer = torch.optim.Adam([w], lr=0.003)
            baseline, af = w0.float(), anchors.float()
            for _ in range(128):
                optimizer.zero_grad(set_to_none=True)
                delta = w - baseline
                regularizer = (
                    delta.square().sum() + 1024 * (af @ delta).square().sum()
                ) / (len(all_keys) * w.shape[1])
                loss = (
                    F.cross_entropy(core.projected(all_keys, text, w), all_labels)
                    + regularizer
                )
                loss.backward()
                optimizer.step()
            w = w.detach().double()
        else:
            raise ValueError(arm)
        fit_s = time.perf_counter() - start
        selection_start = time.perf_counter()
        if arm == "adaptive_beta":
            head, trace = choose_gain(dev, text, w, w0, dy, stage, parent_logits)
        else:
            gain = 1.0 if arm == "rls32" else 0.25
            head = (w0 + gain * (w - w0)).float()
            parent = quality(parent_logits, dy, stage)
            metrics = quality(beta.projected(dev, text, head), dy, stage)
            trace = {
                "stage": stage,
                "gain": gain,
                "metrics": metrics,
                "parent": parent,
                "dev_gate": beta.slack(metrics, parent) >= 0,
                "status": "FIXED_CONTROL",
            }
        trace.update(
            fit_s=fit_s,
            development_and_selection_s=time.perf_counter() - selection_start,
            current_train_rows=len(order),
            train_order_sha256=hashlib.sha256(
                "\n".join(ids[order]).encode()
            ).hexdigest(),
        )
        raw_heads[f"s{stage}"] = w.float().numpy().copy()
        heads[f"s{stage}"] = head.numpy().copy()
        traces.append(trace)
    return raw_heads, heads, traces, setup_s


def reference_raw(seed, arm):
    name = "beta" if arm in ("adaptive_beta", "fixed_beta") else arm
    seal = read(ORIGINAL / "development_seal.json")
    path = ORIGINAL / f"{name}-{seed}.npz"
    if sha(path) != seal["evidence"][f"{name}-{seed}"]["states_sha256"]:
        raise ValueError("original head identity")
    return arrays(path)


def max_head_error(actual, expected):
    return max(float(np.max(np.abs(actual[k] - expected[k]))) for k in actual)


def prepare(out, protocol_path, protocol_pin):
    start = time.perf_counter()
    protocol = configure(protocol_path, protocol_pin)
    folder = out / "prepared"
    folder.mkdir()
    rows, held_identities = {}, {}
    for seed in SEEDS:
        values = load_basis(seed)
        raw, heads, trace, setup = run_writer(values, "adaptive_beta")
        error = max_head_error(raw, reference_raw(seed, "adaptive_beta"))
        if error > 7e-5:
            raise ValueError(("original Beta equation parity", seed, error))
        dest = folder / f"adaptive_beta-{seed}.npz"
        save_npz(dest, **heads)
        rows[f"adaptive_beta/{seed}"] = {
            "heads": dest.name,
            "heads_sha256": sha(dest),
            "traces": trace,
            "writer_setup_s": setup,
            "raw_beta_vs_original_max_abs": error,
        }
        # Fixed-arm accuracy controls load their explicitly archived heads here.
        # The separate fresh timing mode actually retrains every arm.
        for arm in ("fixed_beta", "rls32", "task_bp32"):
            original = reference_raw(seed, arm)
            w0 = tensor(values["W0"]).double()
            text, dev, labels = (
                tensor(values["text"]),
                tensor(values["dev"]),
                tensor(values["dev_y"]),
            )
            parent_scores = beta.projected(dev, text, w0)
            gain = 1.0 if arm == "rls32" else 0.25
            deployed, control_trace = {}, []
            for stage in range(6):
                h = (w0 + gain * (tensor(original[f"s{stage}"]).double() - w0)).float()
                deployed[f"s{stage}"] = h.numpy().copy()
                metrics, parent = (
                    quality(beta.projected(dev, text, h), labels, stage),
                    quality(parent_scores, labels, stage),
                )
                control_trace.append(
                    {
                        "stage": stage,
                        "gain": gain,
                        "metrics": metrics,
                        "parent": parent,
                        "dev_gate": beta.slack(metrics, parent) >= 0,
                        "status": "FIXED_ARCHIVED_ACCURACY_CONTROL",
                    }
                )
            dest = folder / f"{arm}-{seed}.npz"
            save_npz(dest, **deployed)
            rows[f"{arm}/{seed}"] = {
                "heads": dest.name,
                "heads_sha256": sha(dest),
                "traces": control_trace,
            }
        metadata = OLD / "run" / str(seed) / "held.json"
        held_identities[str(seed)] = {
            "metadata_sha256": sha(metadata),
            "archive_sha256": read(metadata)["archive_sha256"],
        }
    seal = {
        "schema": "hepta.beta-dev-only-adaptive-gain-selection.v1",
        "protocol_sha256": protocol_pin,
        "runner_sha256": sha(Path(__file__)),
        "selection_finished_unix_ns": time.time_ns(),
        "rows": rows,
        "held_identities": held_identities,
        "new_held_arrays_opened": False,
        "preparation_wall_s": time.perf_counter() - start,
        "scope": protocol["scope"],
    }
    path = folder / "SELECTION.json"
    save(path, seal)
    save(
        folder / "SELECTION_PIN.json",
        {"sha256": sha(path), "selection_file": str(path)},
    )
    print(
        json.dumps(
            {
                "mode": "prepare",
                "selection_sha256": sha(path),
                "path": str(path),
                "gains": {
                    str(s): [r["gain"] for r in rows[f"adaptive_beta/{s}"]["traces"]]
                    for s in SEEDS
                },
                "dev_passes": {
                    arm: sum(
                        r["dev_gate"]
                        for s in SEEDS
                        for r in rows[f"{arm}/{s}"]["traces"]
                    )
                    for arm in ARMS
                },
            }
        ),
        flush=True,
    )


def pinned_selection(out, expected):
    path = out / "prepared/SELECTION.json"
    if not expected or sha(path) != expected:
        raise ValueError("external selection pin")
    seal = read(path)
    for row in seal["rows"].values():
        if sha(out / "prepared" / row["heads"]) != row["heads_sha256"]:
            raise ValueError("sealed deployment head changed")
    return seal


def evaluate(out, protocol_path, protocol_pin, selection_pin):
    started = time.perf_counter()
    configure(protocol_path, protocol_pin)
    selection = pinned_selection(out, selection_pin)
    folder = out / "evaluation"
    folder.mkdir()
    original = read(ORIGINAL / "terminal.json")
    rows, contrasts, final_losses = {}, {}, {}
    max_control_error = 0.0
    for seed in SEEDS:
        parent = OLD / "run" / str(seed)
        identity = selection["held_identities"][str(seed)]
        if (
            sha(parent / "held.json") != identity["metadata_sha256"]
            or sha(parent / "held.npz") != identity["archive_sha256"]
        ):
            raise ValueError("held identity changed after freeze")
        data = arrays(parent / "held.npz")
        x, text, labels, w0 = (
            tensor(data["held"]),
            tensor(data["text"]),
            tensor(data["held_y"]),
            tensor(data["W0"]),
        )
        if x.shape != (1311, 96):
            raise ValueError("held split")
        parent_scores = beta.projected(x, text, w0)
        for arm in ARMS:
            reference = selection["rows"][f"{arm}/{seed}"]
            heads = arrays(out / "prepared" / reference["heads"])
            for stage in range(6):
                scores = beta.projected(x, text, tensor(heads[f"s{stage}"]))
                metrics, baseline = (
                    quality(scores, labels, stage),
                    quality(parent_scores, labels, stage),
                )
                held_gate = beta.slack(metrics, baseline) >= 0
                dev_gate = reference["traces"][stage]["dev_gate"]
                row = {
                    "metrics": metrics,
                    "parent": baseline,
                    "dev_pass": dev_gate,
                    "held_pass": held_gate,
                    "both_pass": bool(dev_gate and held_gate),
                    "held_slack": beta.slack(metrics, baseline),
                    "gain": reference["traces"][stage]["gain"],
                }
                rows[f"{arm}/{seed}/{stage}"] = row
                if arm != "adaptive_beta":
                    source_name = "beta" if arm == "fixed_beta" else arm
                    old = original["rows"][f"{seed}/{source_name}/{stage}/dev_gain"]
                    for group in metrics:
                        for measure in ("nll", "top1"):
                            error = abs(
                                metrics[group][measure] - old["metrics"][group][measure]
                            )
                            max_control_error = max(max_control_error, error)
                    if row["both_pass"] != old["both_pass"]:
                        raise ValueError("fixed control gate changed")
                if stage == 5:
                    target = core.target_labels(labels, stage)
                    final_losses[seed, arm] = F.cross_entropy(
                        scores, target, reduction="none"
                    ).numpy()
        actors = np.array([str(s).split("_")[0] for s in data["held_ids"]])
    if max_control_error > 2e-6:
        raise ValueError(("fixed quality replay", max_control_error))
    unique = np.unique(actors)
    draws = np.random.default_rng(83573).integers(len(unique), size=(4000, len(unique)))
    for arm in ("fixed_beta", "rls32", "task_bp32"):
        delta = np.mean(
            [final_losses[s, "adaptive_beta"] - final_losses[s, arm] for s in SEEDS],
            axis=0,
        )
        for group, mask in {
            "current": data["held_y"] // 6 == 5,
            "past": data["held_y"] // 6 < 5,
            "protected": data["held_y"] // 6 >= 6,
        }.items():
            counts = np.array([np.sum((actors == actor) & mask) for actor in unique])
            sums = np.array([delta[(actors == actor) & mask].sum() for actor in unique])
            estimates = sums[draws].sum(1) / counts[draws].sum(1)
            contrasts[f"adaptive_minus_{arm}/{group}"] = [
                float(delta[mask].mean()),
                *np.quantile(estimates, [0.025, 0.975]).tolist(),
            ]
    summary = {
        arm: {
            "both_pass_by_stage": [
                sum(rows[f"{arm}/{s}/{stage}"]["both_pass"] for s in SEEDS)
                for stage in range(6)
            ],
            "both_pass_total": sum(
                rows[f"{arm}/{s}/{stage}"]["both_pass"]
                for s in SEEDS
                for stage in range(6)
            ),
            "final_nll": {
                group: float(
                    np.mean(
                        [rows[f"{arm}/{s}/5"]["metrics"][group]["nll"] for s in SEEDS]
                    )
                )
                for group in ("current", "past", "protected")
            },
        }
        for arm in ARMS
    }
    result = {
        "schema": "hepta.beta-adaptive-gain-exploratory-evaluation.v1",
        "selection_sha256": selection_pin,
        "protocol_sha256": protocol_pin,
        "summary": summary,
        "rows": rows,
        "fixed_control_max_metric_error": max_control_error,
        "paired_actor_nll": contrasts,
        "held_actors": len(unique),
        "held_count": len(labels),
        "blind_test": False,
        "evaluation_wall_s": time.perf_counter() - started,
        "rule_changed_after_held": False,
    }
    save(folder / "RESULTS.json", result)
    print(
        json.dumps(
            {
                "mode": "evaluate",
                "summary": summary,
                "sha256": sha(folder / "RESULTS.json"),
            }
        ),
        flush=True,
    )


def fresh_one(out, protocol_path, protocol_pin, selection_pin, arm, seed, destination):
    start = time.perf_counter()
    protocol = configure(protocol_path, protocol_pin)
    selection = pinned_selection(out, selection_pin)
    destination.mkdir()
    from study import Data, HASHES
    from study_edit import get_net, feature

    for rel, identity in HASHES.items():
        if sha(NATIVE / rel) != identity:
            raise ValueError(("original native input", rel))
    data = Data(NATIVE)
    net, receipt = get_net(NATIVE, data, seed, PARENTS)
    text, _ = feature(net, data)
    train, _ = feature(net, data, data.train)
    dev, _ = feature(net, data, data.dev)
    values = {
        "train": train.numpy(),
        "dev": dev.numpy(),
        "text": text.numpy(),
        "train_y": data.y[data.train].numpy(),
        "dev_y": data.y[data.dev].numpy(),
        "train_ids": data.names[data.train],
        "W0": net.out[1].weight.T.detach().contiguous().numpy(),
    }
    cached = load_basis(seed)
    feature_error = max(
        float(np.max(np.abs(values[k] - cached[k])))
        for k in ("train", "dev", "text", "W0")
    )
    if feature_error > 2e-5:
        raise ValueError(("fresh versus cached native feature parity", feature_error))
    prefit_s = time.perf_counter() - start
    raw, heads, traces, writer_setup_s = run_writer(values, arm)
    raw_error = max_head_error(raw, reference_raw(seed, arm))
    expected_row = selection["rows"][f"{arm}/{seed}"]
    expected_heads = arrays(out / "prepared" / expected_row["heads"])
    deployment_error = max_head_error(heads, expected_heads)
    if max(raw_error, deployment_error) > 7e-5:
        raise ValueError(
            ("fresh procedure parity", arm, seed, raw_error, deployment_error)
        )
    if [r["gain"] for r in traces] != [r["gain"] for r in expected_row["traces"]]:
        raise ValueError("fresh dev rule changed selected gains")
    save_npz(destination / "HEADS.npz", **heads)
    save(
        destination / "DEV_TRACE.json",
        {
            "traces": traces,
            "heads_sha256": sha(destination / "HEADS.npz"),
            "new_held_extraction_started": False,
        },
    )
    held_start = time.perf_counter()
    held, _ = feature(net, data, data.test)
    held_y, parent_scores = (
        data.y[data.test],
        beta.projected(held, text, tensor(values["W0"])),
    )
    quality_rows = []
    for stage in range(6):
        metrics = quality(
            beta.projected(held, text, tensor(heads[f"s{stage}"])), held_y, stage
        )
        parent = quality(parent_scores, held_y, stage)
        quality_rows.append(
            {
                "stage": stage,
                "metrics": metrics,
                "parent": parent,
                "dev_pass": traces[stage]["dev_gate"],
                "held_pass": beta.slack(metrics, parent) >= 0,
                "both_pass": bool(
                    traces[stage]["dev_gate"] and beta.slack(metrics, parent) >= 0
                ),
            }
        )
    held_s = time.perf_counter() - held_start
    result = {
        "schema": "hepta.beta-six-stage-fresh-clock-child.v1",
        "arm": arm,
        "seed": seed,
        "pid": os.getpid(),
        "python": sys.executable,
        "torch": torch.__version__,
        "numpy": np.__version__,
        "device": "cpu",
        "torch_threads": torch.get_num_threads(),
        "prefit_s": prefit_s,
        "writer_setup_s": writer_setup_s,
        "fit_s": sum(t["fit_s"] for t in traces),
        "development_and_selection_s": sum(
            t["development_and_selection_s"] for t in traces
        ),
        "held_extract_and_six_stage_score_s": held_s,
        "elapsed_inside_s": time.perf_counter() - start,
        "gains": [t["gain"] for t in traces],
        "quality": quality_rows,
        "parent_receipt": receipt,
        "feature_max_abs_vs_original": feature_error,
        "raw_head_max_abs_vs_original": raw_error,
        "deployed_head_max_abs_vs_frozen": deployment_error,
        "protocol_sha256": protocol_pin,
        "selection_sha256": selection_pin,
        "heads_sha256": sha(destination / "HEADS.npz"),
        "historical_parent_training_included": False,
        "historical_algorithm_discovery_included": False,
        "bp_actually_retrained_iterations": 768 if arm == "task_bp32" else 0,
        "scope": protocol["clock_scope"],
    }
    save(destination / "CHILD_RESULT.json", result)
    print(json.dumps(result), flush=True)


def timing(out, protocol_path, protocol_pin, selection_pin):
    # This controller stays in the standard-library interpreter. Each child
    # freshly imports Torch and the native encoder; launch-to-exit includes it.
    if (
        sha(protocol_path) != protocol_pin
        or sha(Path(__file__)) != read(protocol_path)["runner_sha256"]
    ):
        raise ValueError("timing caller/source pin")
    protocol = read(protocol_path)
    if sha(out / "prepared/SELECTION.json") != selection_pin:
        raise ValueError("timing selection pin")
    folder = out / "timing"
    folder.mkdir()
    began = time.perf_counter()
    rows = []
    for index, seed in enumerate(SEEDS):
        order = ARMS[index:] + ARMS[:index]
        for arm in order:
            if time.perf_counter() - began >= 600:
                raise TimeoutError("frozen total timing budget")
            label = f"{arm}-{seed}"
            command = [
                protocol["python"],
                str(Path(__file__)),
                "fresh",
                str(out),
                "--protocol",
                str(protocol_path),
                "--protocol-sha256",
                protocol_pin,
                "--selection-sha256",
                selection_pin,
                "--arm",
                arm,
                "--seed",
                str(seed),
                "--destination",
                str(folder / label),
            ]
            launch = time.perf_counter()
            try:
                process = subprocess.run(
                    command,
                    capture_output=True,
                    timeout=60,
                    env={
                        **os.environ,
                        "OMP_NUM_THREADS": "1",
                        "OPENBLAS_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1",
                        "PYTHONDONTWRITEBYTECODE": "1",
                    },
                )
                wall = time.perf_counter() - launch
                (folder / (label + ".stdout")).write_bytes(process.stdout)
                (folder / (label + ".stderr")).write_bytes(process.stderr)
                row = {
                    "arm": arm,
                    "seed": seed,
                    "returncode": process.returncode,
                    "launch_to_exit_s": wall,
                    "timed_out": False,
                    "command": command,
                }
                if process.returncode == 0:
                    row["result"] = read(folder / label / "CHILD_RESULT.json")
                else:
                    row["error"] = process.stderr.decode(errors="replace")[-3000:]
            except subprocess.TimeoutExpired as error:
                row = {
                    "arm": arm,
                    "seed": seed,
                    "returncode": None,
                    "timed_out": True,
                    "launch_to_exit_s": time.perf_counter() - launch,
                }
                (folder / (label + ".stdout")).write_bytes(error.stdout or b"")
                (folder / (label + ".stderr")).write_bytes(error.stderr or b"")
            save(folder / (label + ".PROCESS.json"), row)
            rows.append(row)
            print(
                json.dumps(
                    {
                        "clock_progress": label,
                        "returncode": row["returncode"],
                        "timed_out": row["timed_out"],
                        "launch_to_exit_s": row["launch_to_exit_s"],
                    }
                ),
                flush=True,
            )
            if row["returncode"] != 0:
                save(folder / "FAILED.json", {"rows": rows, "retry_started": False})
                raise RuntimeError("retained child failed; no automatic retry")
    summary = {
        arm: {
            "launch_to_exit_median_s": statistics.median(
                r["launch_to_exit_s"] for r in rows if r["arm"] == arm
            ),
            "fit_median_s": statistics.median(
                r["result"]["fit_s"] for r in rows if r["arm"] == arm
            ),
            "development_selection_median_s": statistics.median(
                r["result"]["development_and_selection_s"]
                for r in rows
                if r["arm"] == arm
            ),
            "both_gate_count": sum(
                q["both_pass"]
                for r in rows
                if r["arm"] == arm
                for q in r["result"]["quality"]
            ),
        }
        for arm in ARMS
    }
    save(
        folder / "RESULTS.json",
        {
            "schema": "hepta.beta-six-stage-fresh-clocks.v1",
            "protocol_sha256": protocol_pin,
            "selection_sha256": selection_pin,
            "rows": rows,
            "summary": summary,
            "scope": protocol["clock_scope"],
            "repetitions_per_seed_arm": 1,
            "host_shared": True,
            "os_file_caches_flushed": False,
            "whole_controller_wall_s": time.perf_counter() - began,
        },
    )
    print(
        json.dumps(
            {
                "mode": "timing",
                "summary": summary,
                "sha256": sha(folder / "RESULTS.json"),
            }
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "evaluate", "fresh", "timing"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--selection-sha256")
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--seed", type=int, choices=SEEDS)
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    common = (args.out, args.protocol, args.protocol_sha256)
    if args.mode == "prepare":
        prepare(*common)
    elif args.mode == "evaluate":
        evaluate(*common, args.selection_sha256)
    elif args.mode == "fresh":
        fresh_one(*common, args.selection_sha256, args.arm, args.seed, args.destination)
    else:
        timing(*common, args.selection_sha256)


if __name__ == "__main__":
    main()
