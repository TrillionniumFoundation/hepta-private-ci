"""Persistent same-context ordinary ridge control for the real-feature study."""

import copy
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from .retention import MacBudget
from .retention_controls import Monolith
from .retention_next_use import qualify_next_use
from .software_retention import BoundSoftwareBank, CONTEXTS, admit_training_pair
from .software_retention_metrics import observe, write_json
from .software_ridge import fit_dual_ridge, fitted_digest, select_train_groups


def run_ridge_reference(train_panel, development_panel, protocol, directory, plan):
    training, development = admit_training_pair(train_panel, development_panel)
    root = Path(directory)
    root.mkdir()
    identity = json.loads(train_panel.encoder_json)
    model = BoundSoftwareBank(Monolith(train_panel.width, (CONTEXTS[0],)), identity)
    initial, phases = model.digest, []
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    for index, context in enumerate(CONTEXTS, 1):
        phase_root = root / f"phase-{index}"
        phase_root.mkdir()
        before_digest = model.digest
        old_weights, old_bias = model.bank.weights.copy(), model.bank.bias.copy()
        if context not in model.tasks:
            model = model.register_task(context, owner_task=CONTEXTS[0])
        x, y = training[context]
        n, d = x.shape
        if n > 32:
            raise ValueError(
                "this frozen reference is bounded to 32 TRAIN rows per context"
            )
        groups = [
            row.source_group for row in train_panel.records if row.context == context
        ]
        total = MacBudget(protocol["common_phase_dense_mac_limit"])
        # Reserve the selected full fit and all phase reports before grid search.
        fit_reserve = n * n * d + 2 * n * d + d + n**3
        report_reserve = (
            sum(len(training[t][0]) + len(development[t][0]) for t in model.tasks) * d
        )
        search = MacBudget(total.limit - fit_reserve - report_reserve)
        selected, selection = select_train_groups(
            x, y, groups, protocol["dual_ridge_reference"], search
        )
        for kind, count in search.counts.items():
            total.charge(kind, count)
        write_json(phase_root / "TRAIN_SELECTION.json", selection)
        if selected is None:
            raise RuntimeError(
                "no admitted TRAIN-group ridge candidate; original fold failures retained"
            )
        fitted, fitting = fit_dual_ridge(
            x, y, selected["normalization"], selected["relative_lambda"], total
        )
        bank = copy.deepcopy(model.bank)
        column = bank.tasks.index(context)
        bank.weights[:, column : column + 1] = fitted["weight"]
        bank.bias[column : column + 1] = fitted["bias"]
        bank.steps[column] += 1
        model = BoundSoftwareBank(bank, identity)
        old_count = index - 1
        old_unchanged = np.array_equal(
            bank.weights[:, :old_count], old_weights[:, :old_count]
        ) and np.array_equal(bank.bias[:old_count], old_bias[:old_count])
        if not old_unchanged or model.parameters > len(model.tasks) * (d + 2):
            raise RuntimeError(
                "ordinary reference changed an old function or exceeded capacity"
            )
        train_metrics = observe(model, {t: training[t] for t in model.tasks}, total)
        dev_metrics = observe(model, {t: development[t] for t in model.tasks}, total)
        state_path = phase_root / "solver-state.npz"
        with state_path.open("xb") as stream:
            np.savez_compressed(stream, **fitted)
        state_sha = hashlib.sha256(state_path.read_bytes()).hexdigest()
        checkpoint = model.checkpoint(
            phase_root / "model", cursor=index, plan_sha256=plan
        )
        restored, cursor = BoundSoftwareBank.restore(
            phase_root / "model",
            manifest_sha256=checkpoint,
            plan_sha256=plan,
            encoder_identity=identity,
        )
        with np.load(state_path, allow_pickle=False) as loaded:
            readback = {key: loaded[key] for key in loaded.files}
        if (
            cursor != index
            or restored.digest != model.digest
            or fitted_digest(readback) != fitting["fitted_sha256"]
        ):
            raise RuntimeError(
                "ordinary fitted state differs after actual disk recovery"
            )
        model = restored
        record = dict(
            phase=index,
            context=context,
            before_digest=before_digest,
            after_digest=model.digest,
            selection=selected,
            train_group_cv_mse=selection["train_group_cv_mse"],
            fit=fitting,
            training=train_metrics,
            development=dev_metrics,
            old_functions_equal=old_unchanged,
            parameters=model.parameters,
            normalization_provenance_scalars=int(
                fitted["mean_x"].size + fitted["scale"].size
            ),
            normalization_scope="TRAIN provenance retained outside inference parameters; raw affine weights and bias already include it",
            dense_mac=total.used,
            dense_mac_categories=total.counts,
            dense_mac_limit=total.limit,
            checkpoint_sha256=checkpoint,
            solver_state_sha256=state_sha,
            state_readback_equal=True,
            optimizer="completed exact declared ridge solve; no iterative moments",
        )
        write_json(phase_root / "PHASE.json", record)
        phases.append(record)
    fit_cpu, fit_wall = time.process_time_ns() - cpu, time.perf_counter_ns() - started
    checkpoint = model.checkpoint(root / "post-c", cursor=3, plan_sha256=plan)
    specification = dict(
        kind="software",
        encoder_identity=identity,
        checkpoint="post-c",
        checkpoint_sha256=checkpoint,
        plan_sha256=plan,
        model_digest=model.digest,
        identity="software-development-v2-dual-ridge",
    )
    next_use = qualify_next_use(
        root, model, specification, {t: development[t][0][:4] for t in CONTEXTS}
    )
    result = dict(
        arm="ordinary_dual_ridge",
        initial_digest=initial,
        final_digest=model.digest,
        final_development=phases[-1]["development"],
        parameters=model.parameters,
        dense_mac=sum(row["dense_mac"] for row in phases),
        phases=phases,
        next_use=next_use,
        forgetting={
            t: phases[-1]["development"]["per_context"][t]["mse"]
            - phases[i]["development"]["per_context"][t]["mse"]
            for i, t in enumerate(CONTEXTS)
        },
        training_checkpoint_process_cpu_ns=fit_cpu,
        training_checkpoint_wall_ns=fit_wall,
        hyperparameter_selection="Complete TRAIN-source group cross-validation only; development report-only",
        normalization_provenance_scalars=sum(
            row["normalization_provenance_scalars"] for row in phases
        ),
        independent_new_data=0,
        role="Ordinary strong optimization reference with the same visible context and raw feature basis",
    )
    write_json(root / "RESULT.json", result)
    return result
