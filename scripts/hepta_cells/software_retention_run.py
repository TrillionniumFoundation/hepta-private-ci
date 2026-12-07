"""Run the frozen real-feature development protocol without a confirmation reader."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from .retention import MacBudget, RetentionBank, choose_candidate
from .retention_controls import Monolith
from .retention_next_use import qualify_next_use
from .software_retention import BoundSoftwareBank, CONTEXTS, admit_training_pair
from .software_retention import canonical, load_software_panel, unique_object
from .software_retention_metrics import observe, retrieval_controls, seal_output
from .software_retention_metrics import source_manifest, verify_reused_ridge, write_json
from .software_training import (
    checkpoint_training,
    fit_stable_budget,
    optimizer_state,
    restore_training,
)


ARMS = (
    "shared_continue",
    "shared_replay",
    "fixed_private",
    "adaptive",
    "ordinary_selector",
    "monolith",
)
ARMS_V3 = ARMS[:2] + ("shared_readout",) + ARMS[2:]


def initial_model(width, identity, arm, seed):
    bank = (
        Monolith(width, (CONTEXTS[0],))
        if arm == "monolith"
        else RetentionBank(width, 1, (CONTEXTS[0],), seed)
    )
    return BoundSoftwareBank(bank, identity)


def fit_proposal(model, training, schedule, geometry, allowance, protocol):
    budget = MacBudget(allowance)
    if protocol["schema"] in (
        "hepta.software-retention-development-protocol.v2",
        "hepta.software-retention-development-protocol.v3",
    ):
        from .software_joint_training import fit_joint_budget

        fitted, receipt = fit_joint_budget(
            model,
            training,
            schedule,
            budget,
            geometry=geometry,
            initial_rate=protocol["initial_learning_rate"],
            max_backtracks=protocol["max_backtracks"],
            max_updates=protocol["max_accepted_updates_per_proposal"],
            retention_tolerance=protocol["joint_train_retention_tolerance"],
        )
        if geometry == "frozen_readout":
            current = model.tasks[-1]
            equal = len(model.bank.groups) == len(fitted.bank.groups) and all(
                np.array_equal(before.first, after.first)
                for before, after in zip(model.bank.groups, fitted.bank.groups)
            )
            for task in model.tasks:
                if task == current:
                    continue
                before, after = model.head(task), fitted.head(task)
                equal = equal and all(
                    np.array_equal(getattr(before, name), getattr(after, name))
                    for name in ("first", "second", "bias")
                )
                a = model.bank.groups[model.bank._group(task)]
                b = fitted.bank.groups[fitted.bank._group(task)]
                equal = (
                    equal
                    and a.steps[a.config["task_ids"].index(task)]
                    == b.steps[b.config["task_ids"].index(task)]
                )
            if not equal:
                raise RuntimeError("readout-only proposal changed a basis or old head")
            receipt["readout_basis_and_old_heads_equal"] = True
        return fitted, receipt
    state = optimizer_state(
        schedule,
        rate=protocol["initial_learning_rate"],
        max_backtracks=protocol["max_backtracks"],
        geometry=geometry,
    )
    candidate, receipt = fit_stable_budget(
        model,
        training,
        state,
        budget,
        max_updates=protocol["max_accepted_updates_per_proposal"],
    )
    return candidate, receipt


def phase(model, arm, current, training, development, protocol, directory, plan, index):
    root = Path(directory)
    root.mkdir()
    before_admission = model.digest
    if current not in model.tasks:
        layout = "separate" if arm == "fixed_private" else "shared"
        model = model.register_task(current, owner_task=CONTEXTS[0], layout=layout)
    admitted = list(model.tasks)
    training = {t: training[t] for t in admitted}
    development = {t: development[t] for t in admitted}
    cap = len(admitted) * (model.head(current).first.shape[0] + 2)
    if model.parameters > cap:
        raise ValueError("admitted parameter capacity exceeded")
    budget = MacBudget(protocol["common_phase_dense_mac_limit"])
    model.checkpoint(root / "registered-parent", cursor=index, plan_sha256=plan)
    max_cost = model.head(current).first.shape[0] + 1
    report_reserve = sum(
        len(x) * max_cost for x, y in [*training.values(), *development.values()]
    )
    alternatives, receipts, selection = [], {}, None
    if arm in ("adaptive", "ordinary_selector") and index > 1:
        split = model.split(current)
        if split is None or split.parameters > cap:
            raise ValueError("bounded current-context split proposal unavailable")
        specifications = [("continue_shared_current_context", model, "factor")]
        if protocol["schema"] == "hepta.software-retention-development-protocol.v3":
            specifications.append(
                ("frozen_shared_basis_new_readout", model, "frozen_readout")
            )
        specifications.append(
            (
                "split_current_context_then_private_function_update",
                split,
                "function_space_private",
            )
        )
        selection_reserve = (len(specifications) + 1) * sum(
            len(x) * max_cost for x, y in development.values()
        )
        allowance = (budget.limit - report_reserve - selection_reserve) // len(
            specifications
        )
        for name, proposal, geometry in specifications:
            fitted, receipt = fit_proposal(
                proposal, training, [current], geometry, allowance, protocol
            )
            budget.charge("training", receipt["dense_mac"])
            alternatives.append((name, fitted))
            receipts[name] = receipt
            checkpoint_training(
                root / name,
                fitted,
                receipt["optimizer_state"],
                phase_cursor=index,
                plan_sha256=plan,
            )
        selected, selection = choose_candidate(
            model,
            alternatives,
            development,
            budget,
            current_task=current,
            retention_tolerance=protocol["retention_tolerance"],
            parameter_price=protocol["parameter_price"],
        )
        chosen = next(
            (name for name, candidate in alternatives if candidate is selected),
            "parent",
        )
        state = (
            receipts[chosen]["optimizer_state"]
            if chosen != "parent"
            else optimizer_state([current], geometry="factor")
        )
    else:
        geometry = (
            "factor"
            if arm == "monolith"
            or index > 1
            and arm in ("shared_continue", "shared_replay")
            else "function_space_private"
        )
        if arm == "shared_readout" and index > 1:
            geometry = "frozen_readout"
        schedule = admitted if arm == "shared_replay" else [current]
        selected, receipt = fit_proposal(
            model, training, schedule, geometry, budget.limit - report_reserve, protocol
        )
        budget.charge("training", receipt["dense_mac"])
        chosen, receipts, state = "fit", {"fit": receipt}, receipt["optimizer_state"]
    train_metrics, development_metrics = (
        observe(selected, training, budget),
        observe(selected, development, budget),
    )
    checkpoint = checkpoint_training(
        root / "selected", selected, state, phase_cursor=index, plan_sha256=plan
    )
    restored, restored_state, restored_phase = restore_training(
        root / "selected",
        manifest_sha256=checkpoint,
        plan_sha256=plan,
        encoder_identity=json.loads(selected.encoder_json),
    )
    if (
        restored.digest != selected.digest
        or restored_phase != index
        or canonical(restored_state) != canonical(state)
    ):
        raise RuntimeError("actual optimizer/model readback differs before next phase")
    record = dict(
        phase=index,
        context=current,
        public_contexts=admitted,
        before_admission_digest=before_admission,
        registered_parent_digest=model.digest,
        after_digest=selected.digest,
        selected=chosen,
        selection=selection,
        proposals=receipts,
        training=train_metrics,
        development=development_metrics,
        parameters=selected.parameters,
        parameter_cap=cap,
        dense_mac=budget.used,
        dense_mac_categories=budget.counts,
        dense_mac_limit=budget.limit,
        evaluation_reservation_is_not_fabricated_compute=True,
        training_checkpoint_sha256=checkpoint,
        training_state_readback_equal=True,
    )
    write_json(root / "PHASE.json", record)
    return restored, record


def run_arm(arm, training, development, identity, width, protocol, root, plan):
    root.mkdir()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    model = initial_model(width, identity, arm, protocol["initial_seed"])
    initial = model.digest
    phases = []
    for index, current in enumerate(CONTEXTS, 1):
        model, record = phase(
            model,
            arm,
            current,
            training,
            development,
            protocol,
            root / f"phase-{index}",
            plan,
            index,
        )
        phases.append(record)
    training_and_checkpoint_cpu = time.process_time_ns() - cpu
    training_and_checkpoint_wall = time.perf_counter_ns() - started
    outputs = {
        t: model.infer(t, development[t][0][:4], encoder_identity=identity)
        for t in CONTEXTS
    }
    if all(row["status"] == "predicted_uncalibrated" for row in outputs.values()):
        pin = model.checkpoint(root / "post-c", cursor=3, plan_sha256=plan)
        specification = dict(
            kind="software",
            encoder_identity=identity,
            checkpoint="post-c",
            checkpoint_sha256=pin,
            plan_sha256=plan,
            model_digest=model.digest,
            identity=f"software-development-{protocol['schema'].rsplit('.', 1)[-1]}-{arm}",
        )
        next_use = qualify_next_use(
            root, model, specification, {t: development[t][0][:4] for t in CONTEXTS}
        )
    else:
        next_use = dict(
            status="blocked_untrained_context",
            inference_statuses={t: r["status"] for t, r in outputs.items()},
        )
    final_metrics = phases[-1]["development"]["per_context"]
    result = dict(
        arm=arm,
        initial_digest=initial,
        final_digest=model.digest,
        final_development=phases[-1]["development"],
        forgetting={
            t: final_metrics[t]["mse"]
            - phases[i]["development"]["per_context"][t]["mse"]
            for i, t in enumerate(CONTEXTS)
        },
        parameters=model.parameters,
        dense_mac=sum(p["dense_mac"] for p in phases),
        accepted_updates=sum(
            r["accepted_updates"] for p in phases for r in p["proposals"].values()
        ),
        attempted_updates=sum(
            len(r["attempts"]) for p in phases for r in p["proposals"].values()
        ),
        training_checkpoint_process_cpu_ns=training_and_checkpoint_cpu,
        training_checkpoint_wall_ns=training_and_checkpoint_wall,
        next_use=next_use,
        phases=[
            dict(
                phase=p["phase"],
                selected=p["selected"],
                after_digest=p["after_digest"],
                dense_mac=p["dense_mac"],
            )
            for p in phases
        ],
        next_use_boundary="Archived model features; separate producer evidence establishes original model execution; no new foundation forward or native adoption",
    )
    write_json(root / "RESULT.json", result)
    return result


def run(train_path, development_path, protocol_path, output):
    raw = Path(protocol_path).read_bytes()
    protocol = json.loads(raw, object_pairs_hook=unique_object)
    arm_names = (
        ARMS_V3
        if protocol["schema"] == "hepta.software-retention-development-protocol.v3"
        else ARMS
    )
    if (
        protocol["schema"]
        not in (
            "hepta.software-retention-development-protocol.v1",
            "hepta.software-retention-development-protocol.v2",
            "hepta.software-retention-development-protocol.v3",
        )
        or tuple(protocol["arms"]) != arm_names
        or tuple(protocol["contexts"]) != CONTEXTS
    ):
        raise ValueError("frozen software development protocol required")
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PROTOCOL.json", protocol)
    train = load_software_panel(train_path, expected_split="train")
    development = load_software_panel(development_path, expected_split="development")
    training, validation = admit_training_pair(train, development)
    if tuple(training) != CONTEXTS or any(len(x) < 4 for x, y in validation.values()):
        raise ValueError("all three public contexts and four development rows required")
    inputs = dict(
        protocol_file_sha256=hashlib.sha256(raw).hexdigest(),
        train_file_sha256=train.file_sha256,
        development_file_sha256=development.file_sha256,
        width=train.width,
        encoder_identity=json.loads(train.encoder_json),
        train_rows=len(train.records),
        development_rows=len(development.records),
        train_source_groups=sorted(train.source_groups),
        development_source_groups=sorted(development.source_groups),
        confirmation_opened=False,
    )
    source = dict(
        files=source_manifest(), python=platform.python_version(), numpy=np.__version__
    )
    write_json(root / "INPUTS.json", inputs)
    write_json(root / "SOURCE.json", source)
    retained_ridge = verify_reused_ridge(protocol.get("ridge_reference_reuse"), inputs)
    write_json(root / "RETAINED_REFERENCE.json", retained_ridge)
    plan = hashlib.sha256(
        canonical(dict(protocol=protocol, inputs=inputs, source=source))
    ).hexdigest()
    write_json(
        root / "PLAN.json",
        dict(sha256=plan, statistical_scope=protocol["statistical_scope"]),
    )
    arms = [
        run_arm(
            arm,
            training,
            validation,
            inputs["encoder_identity"],
            train.width,
            protocol,
            root / arm,
            plan,
        )
        for arm in arm_names
    ]
    adaptive, ordinary = (
        arms[arm_names.index("adaptive")],
        arms[arm_names.index("ordinary_selector")],
    )
    equality = {
        key: adaptive[key] == ordinary[key]
        for key in (
            "initial_digest",
            "final_digest",
            "final_development",
            "parameters",
            "dense_mac",
            "phases",
        )
    }
    controls = retrieval_controls(training, validation)
    write_json(root / "CONTROLS.json", controls)
    ridge = None
    if protocol["schema"] == "hepta.software-retention-development-protocol.v2":
        from .software_ridge_run import run_ridge_reference

        ridge = run_ridge_reference(
            train, development, protocol, root / "ordinary_dual_ridge", plan
        )
    result = dict(
        schema="hepta.real-software-retention-development.v1",
        status="completed_development_only",
        plan_sha256=plan,
        protocol_schema=protocol["schema"],
        arms=arms,
        ordinary_dual_ridge=ridge,
        retained_ordinary_ridge_reference=retained_ridge,
        ordinary_selector_exact_reexecution=equality,
        confirmation_opened=False,
        efficacy_accepted=False,
        original_rows_total=len(train.records) + len(development.records),
        dataset_new_independent_confirmation_groups=0,
    )
    write_json(root / "RESULT.json", result)
    pin = seal_output(root)
    print(
        json.dumps(
            dict(status=result["status"], manifest_sha256=pin, output=str(root)),
            sort_keys=True,
        )
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "development", "protocol", "output"):
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args()
    run(args.train, args.development, args.protocol, args.output)
