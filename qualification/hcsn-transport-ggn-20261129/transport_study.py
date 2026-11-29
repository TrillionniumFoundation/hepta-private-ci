"""One frozen original-objective transport study, with fresh real BP baselines.

All fit/development weights are sealed before the one exploratory held review.
Canonical factor diagnostics never feed training or the primary BP clocks.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = Path("/home/qq/.local/share/hepta-research")
ARMS = ("task_bp32", "task_bp64", "transport_ggn64")
SEEDS = (137, 311, 557)
OLD_PROTOCOL_PIN = "d5efe5540af8c57bb97a909f0a5012770b8775d0388a03420d8678ab57dda23c"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=1, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def npz(path, arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def load_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def fixed_protocol(path, pin):
    if sha(path) != pin:
        raise ValueError("external study protocol identity")
    protocol = read(path)
    if protocol["arms"] != list(ARMS) or protocol["seeds"] != list(SEEDS):
        raise ValueError("frozen arms or seeds")
    for name, identity in protocol["local_source_sha256"].items():
        if sha(HERE / name) != identity:
            raise ValueError(("local source identity", name))
    if sha(__file__) != protocol["runner_sha256"]:
        raise ValueError("study runner identity")
    gate = protocol["numerical_gate"]
    if sha(HERE / gate["result"]) != gate["sha256"]:
        raise ValueError("passed numerical evidence identity")
    record = read(HERE / gate["result"])
    if not record["passed"] or record["numerical_gate_count"] != 30:
        raise ValueError("numerical gates incomplete")
    if (
        record["solver_sha256"]
        != protocol["local_source_sha256"]["transport_solver.py"]
    ):
        raise ValueError("solver differs from derivative-checked source")
    gate_process = read(HERE / gate["process"])
    if gate_process["returncode"] != 0 or gate_process["timed_out"]:
        raise ValueError("numerical gate process did not complete successfully")
    return protocol


def configure(path, pin):
    global old, torch, np, F, core, beta, solver
    protocol = fixed_protocol(path, pin)
    if sha(HERE / "ORIGINAL_BETA_PROTOCOL.json") != OLD_PROTOCOL_PIN:
        raise ValueError("original BP protocol")
    spec = importlib.util.spec_from_file_location(
        "transport_original_bp_reference", HERE / "frozen_retention_followup.py"
    )
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    old.configure(HERE / "ORIGINAL_BETA_PROTOCOL.json", OLD_PROTOCOL_PIN)
    torch, np, F, core, beta = old.torch, old.np, old.F, old.core, old.beta
    import transport_solver as solver

    if Path(solver.__file__).resolve() != HERE / "transport_solver.py":
        raise ValueError("solver import path shadowed")
    if solver.RULE != protocol["solver_rule"]:
        raise ValueError("solver rule mismatch")
    expected = protocol["runtime"]
    if (sys.version.split()[0], str(torch.__version__), str(np.__version__)) != (
        expected["python_version"],
        expected["torch"],
        expected["numpy"],
    ):
        raise ValueError("frozen runtime versions")
    if (
        sys.executable != expected["executable"]
        or torch.get_num_threads() != 1
        or torch.get_num_interop_threads() != 1
    ):
        raise ValueError("frozen runtime identity or threads")
    return protocol


def verify_inputs(protocol, seed=None):
    start = time.perf_counter()
    hashes = {}
    for relative, identity in protocol["common_input_sha256"].items():
        actual = sha(ROOT / relative)
        if actual != identity:
            raise ValueError(("common input changed", relative))
        hashes[relative] = actual
    chosen = SEEDS if seed is None else (seed,)
    for owner in chosen:
        for relative, identity in protocol["seed_input_sha256"][str(owner)].items():
            actual = sha(ROOT / relative)
            if actual != identity:
                raise ValueError(("seed input changed", owner, relative))
            hashes[relative] = actual
    return {
        "seconds": time.perf_counter() - start,
        "sha256": hashes,
        "full_file_hashing_does_not_imply_held_arrays_decoded": True,
    }


def anchor_inputs(values):
    keys, text = old.tensor(values["train"]).double(), old.tensor(values["text"])
    labels, ids = old.tensor(values["train_y"]), values["train_ids"]
    protected = np.flatnonzero(labels.numpy() // 6 >= 6)
    protected = protected[np.argsort(ids[protected], kind="stable")]
    chosen = np.random.default_rng(912731).choice(protected, 128, replace=False)
    chosen = chosen[np.argsort(ids[chosen], kind="stable")]
    anchors = torch.cat((text.double(), keys[chosen]))
    return (
        keys,
        text,
        labels,
        ids,
        anchors,
        hashlib.sha256("\n".join(ids[chosen]).encode()).hexdigest(),
    )


def stage_order(labels, ids, stage):
    order = np.flatnonzero(labels.numpy() // 6 == stage)
    return order[np.argsort(ids[order], kind="stable")]


def development_row(values, head, stage, parent_scores):
    metrics = old.quality(
        beta.projected(old.tensor(values["dev"]), old.tensor(values["text"]), head),
        old.tensor(values["dev_y"]),
        stage,
    )
    parent = old.quality(parent_scores, old.tensor(values["dev_y"]), stage)
    return {
        "stage": stage,
        "gain": 0.25,
        "metrics": metrics,
        "parent": parent,
        "dev_gate": bool(beta.slack(metrics, parent) >= 0),
        "dev_slack": beta.slack(metrics, parent),
    }


def fit_original_bp32(values):
    measured = []
    original = beta.cov_basis

    def measure_original_cov_basis(*arguments, **keywords):
        start = time.perf_counter()
        result = original(*arguments, **keywords)
        measured.append(time.perf_counter() - start)
        return result

    # A transparent timing wrapper; original function and return value stay intact.
    beta.cov_basis = measure_original_cov_basis
    try:
        raw, heads, traces, setup = old.run_writer(values, "task_bp32")
    finally:
        beta.cov_basis = original
    for trace in traces:
        trace["actual_adam_updates"] = 128
    return (
        raw,
        heads,
        {},
        traces,
        {
            "writer_setup_s": setup,
            "original_unused_cov_basis_seconds": sum(measured),
            "original_cov_basis_calls": len(measured),
            "original_common_setup_retained": True,
            "actual_adam_updates": 768,
            "original_function_byte_identity_preserved": True,
        },
    )


def fit_bp64(values):
    start = time.perf_counter()
    keys, text, labels, ids, anchors, anchor_hash = anchor_inputs(values)
    text64 = text.double()
    w0 = old.tensor(values["W0"]).double()
    covariance = anchors.T @ anchors / len(anchors)
    template = F.normalize(text64 @ w0, dim=1)
    # Keep the same originally common but BP-unused setup; disclose it separately.
    unused_start = time.perf_counter()
    unused = beta.cov_basis(covariance)
    unused_seconds = time.perf_counter() - unused_start
    del unused
    parent_scores = beta.projected(old.tensor(values["dev"]), text, w0)
    w, cumulative_keys, cumulative_labels = w0.clone(), [], []
    setup = time.perf_counter() - start
    raw, heads, traces = {}, {}, []
    for stage in range(6):
        fit_start = time.perf_counter()
        order = stage_order(labels, ids, stage)
        k, target = keys[order], core.target_labels(labels[order], stage)
        unused_parent_target = (k @ w0).norm(dim=1, keepdim=True) * template[target]
        del unused_parent_target
        cumulative_keys.append(k)
        cumulative_labels.append(target)
        all_keys, all_labels = torch.cat(cumulative_keys), torch.cat(cumulative_labels)
        w = w.detach().clone().requires_grad_(True)
        optimizer = torch.optim.Adam([w], lr=0.003)
        for _ in range(128):
            optimizer.zero_grad(set_to_none=True)
            delta = w - w0
            regularizer = (
                delta.square().sum() + 1024 * (anchors @ delta).square().sum()
            ) / (len(all_keys) * w.shape[1])
            loss = (
                F.cross_entropy(core.projected(all_keys, text64, w), all_labels)
                + regularizer
            )
            loss.backward()
            optimizer.step()
        w = w.detach()
        fit_seconds = time.perf_counter() - fit_start
        score_start = time.perf_counter()
        head = (w0 + 0.25 * (w - w0)).float()
        trace = development_row(values, head, stage, parent_scores)
        trace.update(
            fit_s=fit_seconds,
            development_and_selection_s=time.perf_counter() - score_start,
            current_train_rows=len(order),
            cumulative_train_rows=len(all_keys),
            actual_adam_updates=128,
            train_order_sha256=hashlib.sha256(
                "\n".join(ids[order]).encode()
            ).hexdigest(),
            status="FIXED_CONTROL",
        )
        raw[f"s{stage}"], heads[f"s{stage}"] = w.numpy().copy(), head.numpy().copy()
        traces.append(trace)
    return (
        raw,
        heads,
        {},
        traces,
        {
            "writer_setup_s": setup,
            "original_unused_cov_basis_seconds": unused_seconds,
            "original_cov_basis_calls": 1,
            "original_common_setup_retained": True,
            "actual_adam_updates": 768,
            "anchor_ids_sha256": anchor_hash,
            "optimization_dtype": "float64",
            "deployment_dtype": "float32",
        },
    )


def fit_transport(values):
    start = time.perf_counter()
    keys, text, labels, ids, anchors, anchor_hash = anchor_inputs(values)
    text64 = text.double()
    w0 = old.tensor(values["W0"]).double()
    geometry = solver.Geometry(w0, anchors)
    transport = geometry.eye.clone()
    parent_scores = beta.projected(old.tensor(values["dev"]), text, w0)
    cumulative_keys, cumulative_labels = [], []
    raw, heads, states, traces = {}, {}, {}, []
    setup = time.perf_counter() - start
    for stage in range(6):
        fit_start = time.perf_counter()
        order = stage_order(labels, ids, stage)
        cumulative_keys.append(keys[order])
        cumulative_labels.append(core.target_labels(labels[order], stage))
        all_keys, all_labels = torch.cat(cumulative_keys), torch.cat(cumulative_labels)
        transport, solver_record = solver.fit_stage(
            geometry, transport, all_keys, text64, all_labels
        )
        weight = geometry.weight(transport)
        fit_seconds = time.perf_counter() - fit_start
        score_start = time.perf_counter()
        head = (w0 + 0.25 * (weight - w0)).float()
        trace = development_row(values, head, stage, parent_scores)
        trace.update(
            fit_s=fit_seconds,
            development_and_selection_s=time.perf_counter() - score_start,
            current_train_rows=len(order),
            cumulative_train_rows=len(all_keys),
            actual_adam_updates=0,
            train_order_sha256=hashlib.sha256(
                "\n".join(ids[order]).encode()
            ).hexdigest(),
            status="FIXED_TRANSPORT_RULE",
            solver=solver_record,
        )
        raw[f"s{stage}"] = weight.numpy().copy()
        heads[f"s{stage}"] = head.numpy().copy()
        states[f"s{stage}"] = transport.numpy().copy()
        traces.append(trace)
    return (
        raw,
        heads,
        states,
        traces,
        {
            "writer_setup_s": setup,
            "geometry": geometry.summary,
            "anchor_ids_sha256": anchor_hash,
            "actual_adam_updates": 0,
            "analytic_gradient_optimization": True,
            "gradient_free": False,
            "original_unused_cov_basis_seconds": 0.0,
            "original_cov_basis_calls": 0,
            "original_common_setup_retained": False,
            "unused_beta_cov_basis_omitted_only_for_transport": True,
        },
    )


def fit(values, arm):
    if arm == "task_bp32":
        return fit_original_bp32(values)
    if arm == "task_bp64":
        return fit_bp64(values)
    if arm == "transport_ggn64":
        return fit_transport(values)
    raise ValueError(arm)


def persist_fit(destination, raw, heads, states, traces, setup):
    destination.mkdir()
    start = time.perf_counter()
    npz(destination / "RAW.npz", raw)
    npz(destination / "HEADS.npz", heads)
    if states:
        npz(destination / "STATE.npz", states)
    files = {name: sha(destination / name) for name in ("RAW.npz", "HEADS.npz")}
    if states:
        files["STATE.npz"] = sha(destination / "STATE.npz")
    record = {
        "traces": traces,
        "setup": setup,
        "files": files,
        "weight_serialization_and_hash_seconds": time.perf_counter() - start,
    }
    save(destination / "FIT.json", record)
    return record


def prepare(out, protocol_path, pin):
    start = time.perf_counter()
    protocol = configure(protocol_path, pin)
    inputs = verify_inputs(protocol)
    out.mkdir(mode=0o700, exist_ok=False)
    destination = out / "prepared"
    destination.mkdir()
    rows = {}
    for index, seed in enumerate(SEEDS):
        values = old.load_basis(seed)
        for arm in ARMS[index:] + ARMS[:index]:
            if time.perf_counter() - start > protocol["budget"]["prepare_seconds"]:
                raise TimeoutError("fixed prepare budget")
            began = time.perf_counter()
            raw, heads, states, traces, setup = fit(values, arm)
            original_error = None
            if arm == "task_bp32":
                original_error = old.max_head_error(raw, old.reference_raw(seed, arm))
                if original_error > protocol["parity"]["raw_head_max_abs"]:
                    raise ValueError(
                        ("original BP32 actual fit drift", seed, original_error)
                    )
            folder = f"{arm}-{seed}"
            record = persist_fit(
                destination / folder, raw, heads, states, traces, setup
            )
            rows[f"{arm}/{seed}"] = {
                "folder": folder,
                "fit_sha256": sha(destination / folder / "FIT.json"),
                "files": record["files"],
                "development_passes": sum(t["dev_gate"] for t in traces),
                "original_bp32_raw_max_abs": original_error,
                "preparation_fit_dev_save_seconds": time.perf_counter() - began,
            }
            print(
                json.dumps(
                    {
                        "prepared": f"{arm}/{seed}",
                        "development_passes": rows[f"{arm}/{seed}"][
                            "development_passes"
                        ],
                    }
                ),
                flush=True,
            )
    save(
        destination / "MANIFEST.json",
        {
            "schema": "hepta.transport-three-arm-development.v1",
            "rows": rows,
            "protocol_sha256": pin,
            "inputs": inputs,
            "held_arrays_decoded": False,
            "scope": "all nine actual fits before the new held evaluation",
            "wall_seconds": time.perf_counter() - start,
        },
    )


def checked_preparation(out, expected):
    path = out / "prepared" / "MANIFEST.json"
    if sha(path) != expected:
        raise ValueError("development manifest external pin")
    manifest = read(path)
    for record in manifest["rows"].values():
        folder = out / "prepared" / record["folder"]
        if sha(folder / "FIT.json") != record["fit_sha256"]:
            raise ValueError("development trace identity")
        for name, identity in record["files"].items():
            if sha(folder / name) != identity:
                raise ValueError("development weight identity")
    return manifest


def canonical(out, protocol_path, pin, preparation_pin):
    start = time.perf_counter()
    protocol = configure(protocol_path, pin)
    inputs = verify_inputs(protocol)
    prepared = checked_preparation(out, preparation_pin)
    destination = out / "canonical"
    destination.mkdir()
    rows = {}
    for seed in SEEDS:
        values = old.load_basis(seed)
        _, text, _, _, anchors, _ = anchor_inputs(values)
        w0 = old.tensor(values["W0"]).double()
        geometry = solver.Geometry(w0, anchors)
        dev = old.tensor(values["dev"])
        parent_scores = beta.projected(dev, text, w0)
        for arm in ("task_bp32", "task_bp64"):
            reference = prepared["rows"][f"{arm}/{seed}"]
            original_raw = load_arrays(
                out / "prepared" / reference["folder"] / "RAW.npz"
            )
            raw, heads, traces = {}, {}, []
            for stage in range(6):
                if (
                    time.perf_counter() - start
                    > protocol["budget"]["canonical_seconds"]
                ):
                    raise TimeoutError("fixed canonical diagnostic budget")
                began = time.perf_counter()
                weight = old.tensor(original_raw[f"s{stage}"]).double()
                corrected, record = solver.canonical_factor(geometry, weight)
                raw_scores = core.projected(dev.double(), text.double(), weight)
                corrected_scores = core.projected(
                    dev.double(), text.double(), corrected
                )
                record["raw_development_logit_max_abs_change"] = float(
                    (raw_scores - corrected_scores).abs().max()
                )
                record["raw_development_argmax_changes"] = int(
                    (raw_scores.argmax(1) != corrected_scores.argmax(1)).sum()
                )
                head = (w0 + 0.25 * (corrected - w0)).float()
                trace = development_row(values, head, stage, parent_scores)
                trace.update(
                    canonical=record,
                    diagnostic_and_development_seconds=time.perf_counter() - began,
                    actual_adam_updates=0,
                    training_state_feedback=False,
                )
                raw[f"s{stage}"], heads[f"s{stage}"] = (
                    corrected.numpy().copy(),
                    head.numpy().copy(),
                )
                traces.append(trace)
            label = f"canonical_{arm}-{seed}"
            record = persist_fit(
                destination / label,
                raw,
                heads,
                {},
                traces,
                {
                    "geometry": geometry.summary,
                    "separate_diagnostic_process": True,
                    "not_charged_to_primary_bp_clock": True,
                },
            )
            rows[f"canonical_{arm}/{seed}"] = {
                "folder": label,
                "files": record["files"],
                "fit_sha256": sha(destination / label / "FIT.json"),
                "development_passes": sum(x["dev_gate"] for x in traces),
            }
    save(
        destination / "MANIFEST.json",
        {
            "schema": "hepta.transport-independent-factor-control.v1",
            "rows": rows,
            "protocol_sha256": pin,
            "preparation_sha256": preparation_pin,
            "inputs": inputs,
            "held_arrays_decoded": False,
            "training_feedback": False,
            "wall_seconds": time.perf_counter() - start,
        },
    )


def freeze(out, protocol_path, pin, preparation_pin, canonical_pin):
    protocol = fixed_protocol(protocol_path, pin)
    prepared = checked_preparation(out, preparation_pin)
    path = out / "canonical" / "MANIFEST.json"
    if sha(path) != canonical_pin:
        raise ValueError("canonical external pin")
    diagnostic = read(path)
    for row in diagnostic["rows"].values():
        folder = out / "canonical" / row["folder"]
        if sha(folder / "FIT.json") != row["fit_sha256"]:
            raise ValueError("canonical trace identity")
        for name, identity in row["files"].items():
            if sha(folder / name) != identity:
                raise ValueError("canonical weights identity")
    if (
        prepared["protocol_sha256"] != pin
        or diagnostic["protocol_sha256"] != pin
        or diagnostic["preparation_sha256"] != preparation_pin
    ):
        raise ValueError("source protocol epoch mismatch")
    save(
        out / "SELECTION.json",
        {
            "schema": "hepta.transport-preheld-seal.v1",
            "protocol_sha256": pin,
            "preparation_sha256": preparation_pin,
            "canonical_sha256": canonical_pin,
            "prepared": prepared["rows"],
            "canonical": diagnostic["rows"],
            "frozen_deployment_gain": protocol["solver_rule"]["deployment_gain"],
            "held_scored_before_this_seal_in_this_study": False,
            "historical_cohort_already_seen": True,
            "dev_selects_hyperparameters": False,
            "no_post_held_rule_changes": True,
        },
    )


def selection(out, expected, protocol_pin):
    if sha(out / "SELECTION.json") != expected:
        raise ValueError("pre-held seal external pin")
    result = read(out / "SELECTION.json")
    if result["protocol_sha256"] != protocol_pin:
        raise ValueError("selection protocol identity")
    checked_preparation(out, result["preparation_sha256"])
    if sha(out / "canonical" / "MANIFEST.json") != result["canonical_sha256"]:
        raise ValueError("canonical manifest changed")
    return result


def evaluate(out, protocol_path, pin, selection_pin):
    start = time.perf_counter()
    protocol = configure(protocol_path, pin)
    inputs = verify_inputs(protocol)
    sealed = selection(out, selection_pin, pin)
    destination = out / "evaluation"
    destination.mkdir()
    rows, losses = {}, {}
    alignment, prior_ids, prior_labels = [], None, None
    for seed in SEEDS:
        values = load_arrays(ROOT / f"hcsn-rls-edit-1140569/run/{seed}/held.npz")
        x, text, labels, w0 = [
            old.tensor(values[k]) for k in ("held", "text", "held_y", "W0")
        ]
        if x.shape != (1311, 96):
            raise ValueError("held rows changed")
        if prior_ids is not None and (
            not np.array_equal(prior_ids, values["held_ids"])
            or not np.array_equal(prior_labels, values["held_y"])
        ):
            raise ValueError("held actor alignment differs across seeds")
        prior_ids, prior_labels = values["held_ids"], values["held_y"]
        alignment.append(
            {
                "seed": seed,
                "ids_sha256": hashlib.sha256(
                    "\n".join(values["held_ids"]).encode()
                ).hexdigest(),
                "labels_sha256": hashlib.sha256(values["held_y"].tobytes()).hexdigest(),
            }
        )
        parent_scores = beta.projected(x, text, w0)
        for group in ("prepared", "canonical"):
            for key, record in sealed[group].items():
                arm, owner = key.split("/")
                if int(owner) != seed:
                    continue
                folder = out / group / record["folder"]
                for name, identity in record["files"].items():
                    if sha(folder / name) != identity:
                        raise ValueError("sealed evaluation weights changed")
                if sha(folder / "FIT.json") != record["fit_sha256"]:
                    raise ValueError("sealed evaluation trace changed")
                heads, trace = (
                    load_arrays(folder / "HEADS.npz"),
                    read(folder / "FIT.json")["traces"],
                )
                for stage in range(6):
                    scores = beta.projected(x, text, old.tensor(heads[f"s{stage}"]))
                    metrics, parent = (
                        old.quality(scores, labels, stage),
                        old.quality(parent_scores, labels, stage),
                    )
                    held_pass = bool(beta.slack(metrics, parent) >= 0)
                    rows[f"{arm}/{seed}/{stage}"] = {
                        "metrics": metrics,
                        "parent": parent,
                        "dev_pass": trace[stage]["dev_gate"],
                        "held_pass": held_pass,
                        "both_pass": bool(trace[stage]["dev_gate"] and held_pass),
                        "held_slack": beta.slack(metrics, parent),
                    }
                    if stage == 5:
                        losses[f"{arm}/{seed}"] = F.cross_entropy(
                            scores, core.target_labels(labels, stage), reduction="none"
                        ).numpy()
    arms = [*ARMS, "canonical_task_bp32", "canonical_task_bp64"]
    summary = {
        arm: {
            "development_passes": sum(
                rows[f"{arm}/{seed}/{stage}"]["dev_pass"]
                for seed in SEEDS
                for stage in range(6)
            ),
            "joint_passes": sum(
                rows[f"{arm}/{seed}/{stage}"]["both_pass"]
                for seed in SEEDS
                for stage in range(6)
            ),
            "joint_passes_by_stage": [
                sum(rows[f"{arm}/{seed}/{stage}"]["both_pass"] for seed in SEEDS)
                for stage in range(6)
            ],
        }
        for arm in arms
    }
    npz(destination / "FINAL_LOSSES.npz", losses)
    save(
        destination / "RESULTS.json",
        {
            "schema": "hepta.transport-frozen-exploratory-held.v1",
            "protocol_sha256": pin,
            "selection_sha256": selection_pin,
            "summary": summary,
            "rows": rows,
            "inputs": inputs,
            "ids_and_labels_aligned_all_seeds": True,
            "alignment": alignment,
            "held_actors": len(set(x.split("_")[0] for x in prior_ids)),
            "historically_seen_cohort": True,
            "new_blind_test": False,
            "post_held_rule_changed": False,
            "final_losses_sha256": sha(destination / "FINAL_LOSSES.npz"),
            "wall_seconds": time.perf_counter() - start,
        },
    )
    print(json.dumps({"evaluated": summary}), flush=True)


def fresh(
    out, protocol_path, pin, selection_pin, evaluation_pin, arm, seed, destination
):
    start, cpu_start = time.perf_counter(), time.process_time()
    protocol = configure(protocol_path, pin)
    sealed = selection(out, selection_pin, pin)
    if sha(out / "evaluation" / "RESULTS.json") != evaluation_pin:
        raise ValueError("frozen prior evaluation identity")
    inputs = verify_inputs(protocol, seed)
    from study import Data, HASHES
    from study_edit import get_net, feature

    if any(
        protocol["common_input_sha256"].get("hcsn-cremad-e0bf-20261127/" + k) != v
        for k, v in HASHES.items()
    ):
        raise ValueError("original native input declaration mismatch")
    data = Data(old.NATIVE)
    net, parent_receipt = get_net(old.NATIVE, data, seed, old.PARENTS)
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
        "dev_ids": data.names[data.dev],
        "W0": net.out[1].weight.T.detach().contiguous().numpy(),
    }
    cached = old.load_basis(seed)
    feature_error = max(
        float(np.max(np.abs(values[k] - cached[k])))
        for k in ("train", "dev", "text", "W0")
    )
    if feature_error > protocol["parity"]["native_feature_max_abs"]:
        raise ValueError(("fresh native feature parity", feature_error))
    for k in ("train_ids", "dev_ids", "train_y", "dev_y"):
        if not np.array_equal(values[k], cached[k]):
            raise ValueError(("fresh row/label order parity", k))
    prefit_seconds = time.perf_counter() - start
    raw, heads, states, traces, setup = fit(values, arm)
    expected = sealed["prepared"][f"{arm}/{seed}"]
    folder = out / "prepared" / expected["folder"]
    raw_error = old.max_head_error(raw, load_arrays(folder / "RAW.npz"))
    deployed_error = old.max_head_error(heads, load_arrays(folder / "HEADS.npz"))
    if max(raw_error, deployed_error) > protocol["parity"]["raw_head_max_abs"]:
        raise ValueError(("fresh fitted weight parity", raw_error, deployed_error))
    expected_traces = read(folder / "FIT.json")["traces"]
    if [x["dev_gate"] for x in traces] != [x["dev_gate"] for x in expected_traces]:
        raise ValueError("fresh development gate differs")
    if arm == "transport_ggn64":
        state_error = old.max_head_error(states, load_arrays(folder / "STATE.npz"))
        if state_error > protocol["parity"]["transport_state_max_abs"]:
            raise ValueError(("fresh transport state parity", state_error))
    else:
        state_error = None
    record = persist_fit(destination, raw, heads, states, traces, setup)
    held_start = time.perf_counter()
    held, _ = feature(net, data, data.test)
    held_y = data.y[data.test]
    cached_held = load_arrays(ROOT / f"hcsn-rls-edit-1140569/run/{seed}/held.npz")
    held_feature_error = float(np.max(np.abs(held.numpy() - cached_held["held"])))
    if (
        held_feature_error > protocol["parity"]["native_feature_max_abs"]
        or not np.array_equal(data.names[data.test], cached_held["held_ids"])
        or not np.array_equal(held_y.numpy(), cached_held["held_y"])
    ):
        raise ValueError("fresh held feature/identity parity")
    parent_scores = beta.projected(held, text, old.tensor(values["W0"]))
    quality = []
    for stage in range(6):
        metrics = old.quality(
            beta.projected(held, text, old.tensor(heads[f"s{stage}"])), held_y, stage
        )
        parent = old.quality(parent_scores, held_y, stage)
        held_pass = bool(beta.slack(metrics, parent) >= 0)
        quality.append(
            {
                "stage": stage,
                "metrics": metrics,
                "parent": parent,
                "dev_pass": traces[stage]["dev_gate"],
                "held_pass": held_pass,
                "both_pass": bool(traces[stage]["dev_gate"] and held_pass),
            }
        )
    held_seconds = time.perf_counter() - held_start
    # Read prior held metrics only after all actual fitting and new held scoring.
    prior_evaluation = read(out / "evaluation" / "RESULTS.json")
    metric_error = 0.0
    gates_equal = True
    for stage, quality_row in enumerate(quality):
        reference = prior_evaluation["rows"][f"{arm}/{seed}/{stage}"]
        gates_equal = gates_equal and quality_row["both_pass"] == reference["both_pass"]
        for group, values_for_group in quality_row["metrics"].items():
            for measure in ("nll", "top1"):
                metric_error = max(
                    metric_error,
                    abs(
                        values_for_group[measure] - reference["metrics"][group][measure]
                    ),
                )
    quality_parity = (
        gates_equal and metric_error <= protocol["parity"]["held_metric_max_abs"]
    )
    result = {
        "schema": "hepta.transport-three-arm-fresh-child.v1",
        "arm": arm,
        "seed": seed,
        "protocol_sha256": pin,
        "selection_sha256": selection_pin,
        "evaluation_sha256": evaluation_pin,
        "inputs": inputs,
        "parent_receipt": parent_receipt,
        "python": sys.version,
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "device": "cpu",
        "threads": 1,
        "prefit_seconds": prefit_seconds,
        "setup": setup,
        "fit_seconds": sum(x["fit_s"] for x in traces),
        "development_seconds": sum(x["development_and_selection_s"] for x in traces),
        "weight_serialization_and_hash_seconds": record[
            "weight_serialization_and_hash_seconds"
        ],
        "held_extract_and_six_stage_score_seconds": held_seconds,
        "elapsed_inside_seconds": time.perf_counter() - start,
        "inside_child_process_cpu_seconds": time.process_time() - cpu_start,
        "cpu_interval_scope": "all threads from fresh() entry, excludes pre-entry standard-library imports and final result write",
        "maximum_resident_set_kib_linux": resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss,
        "feature_max_abs_vs_original": feature_error,
        "held_feature_max_abs_vs_original": held_feature_error,
        "raw_max_abs_vs_prepared": raw_error,
        "deployed_max_abs_vs_prepared": deployed_error,
        "state_max_abs_vs_prepared": state_error,
        "actual_adam_updates": setup["actual_adam_updates"],
        "quality": quality,
        "files": record["files"],
        "held_metrics_max_abs_vs_prepared_evaluation": metric_error,
        "held_gates_equal": gates_equal,
        "quality_parity_verified": quality_parity,
        "historical_parent_training_included": False,
        "historical_research_discovery_included": False,
        "canonical_factor_diagnostic_in_primary_clock": False,
        "data_constructor_loads_full_raw_cohort": True,
        "held_feature_or_score_used_for_fit": False,
    }
    save(destination / "CHILD_RESULT.json", result)
    if not quality_parity:
        raise ValueError("fresh held quality parity failed; actual result retained")
    print(
        json.dumps(
            {
                "fresh": f"{arm}/{seed}",
                "joint_passes": sum(x["both_pass"] for x in quality),
                "elapsed_inside_seconds": result["elapsed_inside_seconds"],
            }
        ),
        flush=True,
    )


def timing(out, protocol_path, pin, selection_pin, evaluation_pin):
    protocol = fixed_protocol(protocol_path, pin)
    selection(out, selection_pin, pin)
    if sha(out / "evaluation" / "RESULTS.json") != evaluation_pin:
        raise ValueError("timing prior evaluation external pin")
    folder = out / "timing"
    folder.mkdir()
    began = time.perf_counter()
    rows = []
    for index, seed in enumerate(SEEDS):
        for arm in ARMS[index:] + ARMS[:index]:
            remaining = protocol["budget"]["fresh_total_seconds"] - (
                time.perf_counter() - began
            )
            if remaining <= 0:
                save(
                    folder / "FAILED.json",
                    {
                        "rows": rows,
                        "reason": "fixed total clock budget",
                        "retry_started": False,
                    },
                )
                raise TimeoutError("fixed total fresh budget")
            label = f"{arm}-{seed}"
            command = [
                protocol["runtime"]["executable"],
                str(Path(__file__)),
                "fresh",
                str(out),
                "--protocol",
                str(protocol_path),
                "--protocol-sha256",
                pin,
                "--selection-sha256",
                selection_pin,
                "--evaluation-sha256",
                evaluation_pin,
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
                    timeout=min(protocol["budget"]["fresh_child_seconds"], remaining),
                    env={
                        **os.environ,
                        "OMP_NUM_THREADS": "1",
                        "OPENBLAS_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1",
                        "PYTHONDONTWRITEBYTECODE": "1",
                    },
                )
                row = {
                    "arm": arm,
                    "seed": seed,
                    "returncode": process.returncode,
                    "timed_out": False,
                    "launch_to_exit_seconds": time.perf_counter() - launch,
                    "command": command,
                }
                stdout, stderr = process.stdout, process.stderr
                if process.returncode == 0:
                    row["result"] = read(folder / label / "CHILD_RESULT.json")
            except subprocess.TimeoutExpired as error:
                row = {
                    "arm": arm,
                    "seed": seed,
                    "returncode": None,
                    "timed_out": True,
                    "launch_to_exit_seconds": time.perf_counter() - launch,
                    "command": command,
                }
                stdout, stderr = error.stdout or b"", error.stderr or b""
            for suffix, content in (("stdout", stdout), ("stderr", stderr)):
                with (folder / f"{label}.{suffix}").open("xb") as stream:
                    stream.write(content)
            save(folder / f"{label}.PROCESS.json", row)
            rows.append(row)
            print(
                json.dumps(
                    {
                        "clock_progress": label,
                        "returncode": row["returncode"],
                        "seconds": row["launch_to_exit_seconds"],
                    }
                ),
                flush=True,
            )
            if row["returncode"] != 0:
                save(folder / "FAILED.json", {"rows": rows, "retry_started": False})
                raise RuntimeError("fresh child retained failure; no retry")
    summary = {
        arm: {
            "launch_to_exit_median_seconds": statistics.median(
                r["launch_to_exit_seconds"] for r in rows if r["arm"] == arm
            ),
            "fit_median_seconds": statistics.median(
                r["result"]["fit_seconds"] for r in rows if r["arm"] == arm
            ),
            "joint_passes": sum(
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
            "schema": "hepta.transport-fresh-full-clocks.v1",
            "protocol_sha256": pin,
            "selection_sha256": selection_pin,
            "evaluation_sha256": evaluation_pin,
            "rows": rows,
            "summary": summary,
            "repetitions_per_seed_arm": 1,
            "host_shared": True,
            "os_cache_flushed": False,
            "worldwide_or_pretraining_claim": False,
            "whole_controller_wall_seconds": time.perf_counter() - began,
        },
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode",
        choices=("prepare", "canonical", "freeze", "evaluate", "fresh", "timing"),
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--preparation-sha256")
    parser.add_argument("--canonical-sha256")
    parser.add_argument("--selection-sha256")
    parser.add_argument("--evaluation-sha256")
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--seed", type=int, choices=SEEDS)
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    common = (args.out, args.protocol, args.protocol_sha256)
    if args.mode == "prepare":
        prepare(*common)
    elif args.mode == "canonical":
        canonical(*common, args.preparation_sha256)
    elif args.mode == "freeze":
        freeze(*common, args.preparation_sha256, args.canonical_sha256)
    elif args.mode == "evaluate":
        evaluate(*common, args.selection_sha256)
    elif args.mode == "fresh":
        fresh(
            *common,
            args.selection_sha256,
            args.evaluation_sha256,
            args.arm,
            args.seed,
            args.destination,
        )
    else:
        timing(*common, args.selection_sha256, args.evaluation_sha256)


if __name__ == "__main__":
    main()
