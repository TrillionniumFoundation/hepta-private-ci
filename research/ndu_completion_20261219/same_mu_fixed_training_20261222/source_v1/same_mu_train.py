"""One fixed 1103 same-mu fit; original training and historical controls are unchanged."""
import hashlib
import json
import math
import os
import resource
import time
import traceback
import numpy as np
import torch
from common import PLAN, dump, initial, manifest, npz, require, tensor_data
from train import parameter_identity
from training_shape import fixed_training_model
import selected_metrics as selected
import same_mu_contract as sm
from same_mu_support import FrozenBaseline, STATE_CAPS, fold_state, full_score, journal, write_dual

CONTEXT_SEED, LEAF_SEED = 1201103, 1401103
BATCH_SHA256 = "a2e6554ac42e14a717424757aa9cdae593bdb6251eb8a1beca990f10a25dab32"
INITIAL_PARAMETERS = {
    "alpha": "b9f38876934b616f1d5d54306295740c448265cd3ec797daa30785e4e067bf42",
    "beta": "1c3d90315741299c8e2f2991e92e65f784dd68485b972ec8dc90694c98b0262c",
    "theta.encoder__0__bias": "db07b233715f6677dc24c1387d9c6de09da6ab5244824d9f80edb6754d617671",
    "theta.encoder__0__weight": "b27fbf3c07b05c8b9cddbb3e2effd6d195a65de9478f3e62862a5a888e816cf3",
    "theta.encoder__2__bias": "b0f620e007866f031f77bd2eed09403a0928d13e90c6b677c77563f1311e6c33",
    "theta.encoder__2__weight": "f318c6214ee9516c7565052884c4739b2504f1b96b509d95c3b1180235dd7fdb",
    "theta.image_head__bias": "2d63b43255aeaea0a531831e5793d8f3363da5b632620d851dd1298def27ac7b",
    "theta.image_head__weight": "76864e3be2035b1a7a376c46c97e09d20d01d2d5243e75f723ceed9817a69045",
    "theta.image_refiner__0__bias": "d4c320d8aa10656b4cf79c7b9849608a23c88047a4b98ca24c74c4a207c7b9b2",
    "theta.image_refiner__0__weight": "cee0476046b1192f9507c722ee9f0ea02c251dfa2a3d194f2a870f0b38213c86",
    "theta.image_refiner__2__bias": "909357e6070080136cfbe351e33ccda7d4c98a30e7fcb30af75735eef72a5473",
    "theta.image_refiner__2__weight": "2d62ba73f358780464b0f89efc40637feb84672fd4de2f62ee6fd4b1f619d425",
    "theta.text_head__bias": "ad300f24f8408814d414232ae51657ddd1ceffdf3a9df0a1ca29fb756dae6af9",
    "theta.text_head__weight": "23789880451d1535f82a3a5cc71ddad1cacbb673684d9986944363267a56601a",
    "theta.text_refiner__0__bias": "4e5ed6663835ef99dc9098c919b85d0035c4177726e5bd0e14beddafd4eb9cc3",
    "theta.text_refiner__0__weight": "67c6b0b50e72b9be8c34caf37041bc9eb5e8f33f84eaef4e5f8fde33664ea257",
    "theta.text_refiner__2__bias": "8e13f88808bfbbdabc163e5812efb9818f0c6f2ed35f4305265b5c7aa17b7b61",
    "theta.text_refiner__2__weight": "29360036088cc0dabd54f053d46188d844ce64775612d1b8548b58aa15bd62f5"
}


def new_fit_work():
    return dict(schema="hepta.same-mu.fixed-fit-work.v1",
        api={"before": {}, "after": {}}, baseline={"before": None, "after": None}, baseline_ready=False,
        baseline_hash_attempted=0, baseline_hash_returned=0,
        baseline_hash_bytes_reserved=0, baseline_hash_bytes_returned=0,
        contract_work=sm.new_work(), state_totals={name: 0 for name in STATE_CAPS},
        phase="not_started", current_step=0, completed_updates=0, completed_steps=0,
        shape_checks_attempted=0, shape_checks_returned=0,
        context_draw_attempted=0, context_draw_returned=0, batches_recorded=0,
        leaf_sampler_attempted=0, leaf_sampler_returned=0,
        selected_attempted=0, selected_returned=0, selected_mac_attempted=0, selected_mac_returned=0,
        selected_exp_attempted=0, selected_exp_returned=0, metric_scalar_attempted=0, metric_scalar_returned=0,
        step_work_created=0, begin_attempted=0, begin_returned=0, form_attempted=0, form_returned=0,
        backward_attempted=0, backward_returned=0, optimizer_attempted=0, optimizer_returned=0,
        dual_attempted=0, dual_returned=0, inward_roundoff_count=0,
        dual_write_attempted=0, dual_write_returned=0, dual_bytes_reserved=0, dual_bytes_returned=0,
        dual_records=0, active_dual_write=None, last_dual_record=None,
        selected_log_records=0, selected_log_bytes=0, selected_log_reserved_bytes=0,
        full_score_calls=[], full_summary_contexts=0, observed_batches_sha256=None,
        active_step=None, first_error=None, cleanup_errors=[], numerical_completed=False)


def shape_gate(model, work):
    work["shape_checks_attempted"] += 1
    work["last_model_layout"] = fixed_training_model(model)
    work["shape_checks_returned"] += 1


def rng_identity(generator):
    return hashlib.sha256(generator.get_state().numpy().tobytes()).hexdigest()


def error_row(error):
    return dict(type=type(error).__name__, message=str(error)[:1000])


def fit_same_mu(args, seed, arm, data, constraint_ids, deadline, *, work, api_observer):
    require(type(work) is dict and work == new_fit_work(), "Fresh same-mu fit work")
    baseline, primary, completed = FrozenBaseline(work), None, None
    state = dict(output=None, batches=None, context=None, leaf=None, dual=None)
    try:
        api_observer("before", work)
        completed = _fit(args, seed, arm, data, constraint_ids, deadline, work, baseline, state)
    except BaseException as error:
        primary = error
        if work["first_error"] is None: work["first_error"] = error_row(error)
    def saved_tail():
        output = state["output"]
        if output is None: return
        if state["batches"] is not None:
            count = work["batches_recorded"]
            rows = state["batches"][:count].copy()
            npz(output / "1103_batches.npz", dict(indices=rows, train_ids=data["id"].copy()))
            work["saved_batch_prefix_rows"] = count
            work["saved_batch_prefix_sha256"] = hashlib.sha256(rows.tobytes()).hexdigest()
        if state["leaf"] is not None:
            work["leaf_rng_final_sha256"] = rng_identity(state["leaf"])
            npz(output / "sampling_final.npz", dict(rng_state=state["leaf"].get_state().numpy().copy()))
        if state["context"] is not None:
            work["context_rng_final_state"] = state["context"].bit_generator.state
        if state["dual"] is not None:
            npz(output / "dual_terminal.npz", dict(values=state["dual"].detach().numpy().copy(),
                constraint_ids=constraint_ids.copy(), completed_dual_updates=np.asarray(work["dual_returned"], dtype="<i8")))
    for final in (baseline.finish, saved_tail, lambda: api_observer("after", work)):
        try:
            final()
        except BaseException as error:
            work["cleanup_errors"].append(error_row(error))
            if primary is None: primary = error; work["first_error"] = error_row(error)
            else: primary.add_note("same_mu_final_check=" + repr(error))
    if primary is not None: raise primary
    info, output = completed
    try:
        require(work["baseline_hash_attempted"] == work["baseline_hash_returned"] == 8
                and work["baseline_hash_bytes_reserved"] == work["baseline_hash_bytes_returned"] == 90976,
                "Complete original and copied baseline first-last identities")
        require(work["saved_batch_prefix_rows"] == 600
                and work["saved_batch_prefix_sha256"] == BATCH_SHA256,
                "Complete saved streaming context draw table")
        dump(output / "RESULT.json", info)
        manifest(output)
        return info
    except BaseException as error:
        if work["first_error"] is None: work["first_error"] = error_row(error)
        raise


def one_step(model, optimizer, data, counts, baseline, state, step, journal_stream, dual_stream, work):
    event = dict(step=step, status="started", context_indices=None, batch_ids=None, words=None,
        dual_before=dict(work["last_dual_record"]), forward_work=selected.new_work(),
        tensor_work=sm.new_work(), selected_metrics=None, form=None, dual_after=None, first_error=None)
    work["active_step"] = event; work["step_work_created"] += 1
    primary = None; row = None
    try:
        optimizer.zero_grad(set_to_none=True)
        work["begin_attempted"] += 1
        ticket = baseline.contract.begin(state["dual"], work=event["tensor_work"])
        work["begin_returned"] += 1
        event["prepared_serial"] = ticket.serial
        work["context_draw_attempted"] += 1
        indices = state["context"].integers(1078, size=64, dtype=np.int64)
        work["context_draw_returned"] += 1
        require(indices.dtype == np.dtype("<i8") and indices.shape == (64,)
                and bool(((indices >= 0) & (indices < 1078)).all()), "Fixed uniform context draw")
        state["batches"][step - 1] = indices; work["batches_recorded"] += 1
        event["context_indices"] = indices.tolist()
        ids = data["id"][indices].copy()
        event["batch_ids"] = ids.tolist()
        ticket.bind(torch.from_numpy(ids))
        work["leaf_sampler_attempted"] += 1
        words = selected.make_words(state["leaf"], 64, (1, 1, 1, 1, 1))
        work["leaf_sampler_returned"] += 1
        event["words"] = [value.tolist() for value in words]
        work["selected_attempted"] += 1
        outcome = selected.selected_metrics(model, *tensor_data(data, indices), counts, words,
                    work=event["forward_work"], arm="joint", forward_mac_limit=64 * 32768)
        work["selected_returned"] += 1
        work["form_attempted"] += 1
        formed = ticket.form(outcome["metrics"])
        work["form_returned"] += 1
        require(torch.equal(formed["dual_used"], state["dual"]), "Old dual used for this exact batch")
        event["selected_metrics"] = outcome["metrics"].detach().tolist()
        event["form"] = dict(serial=formed["serial"], uniform_root=float(formed["uniform_root"].detach()),
            constraints=float(formed["constraints"].detach()), loss=float(formed["loss"].detach()))
        loss = formed["loss"]
        work["backward_attempted"] += 1
        loss.backward()
        work["backward_returned"] += 1
        squared = 0.0
        for name, parameter in model.named_parameters():
            if parameter.requires_grad:
                if parameter.grad is None or not bool(torch.isfinite(parameter.grad).all()):
                    npz(state["output"] / "failed_gradients.npz", {n: p.grad.detach().numpy().copy()
                        for n, p in model.named_parameters() if p.grad is not None})
                    dump(state["output"] / "FAILED_STEP.json", dict(step=step, stage="gradient",
                        parameter=name, optimizer_entered=False, completed_updates=work["completed_updates"]))
                    raise FloatingPointError("Missing or nonfinite gradient: " + name)
                squared += float(parameter.grad.square().sum())
            else:
                require(parameter.grad is None, "Frozen parameter acquired a gradient")
        require(math.isfinite(squared), "Gradient norm overflow before optimizer")
        row = dict(seed=1103, arm="joint", step=step,
            batch_indices_sha256=hashlib.sha256(indices.tobytes()).hexdigest(),
            training_loss=float(loss.detach()), loss_gradient_norm=math.sqrt(squared),
            loss_scope="old-dual same-mu signed Lagrangian; no clipping or sampled log")
        work["optimizer_attempted"] += 1
        try:
            optimizer.step(); work["optimizer_returned"] += 1
            shape_gate(model, work)
            require(all(bool(torch.isfinite(p).all()) for p in model.parameters()), "Nonfinite updated parameter")
        except BaseException:
            failed_generator, failed_actor = model.exported()
            npz(state["output"] / "failed_generator.npz", failed_generator)
            npz(state["output"] / "failed_actor.npz", failed_actor)
            dump(state["output"] / "FAILED_STEP.json", dict(step=step, stage="optimizer_or_parameter_validation",
                optimizer_entered=True, completed_updates=work["completed_updates"], failure=traceback.format_exc()))
            raise
        work["completed_updates"] = step
        work["dual_attempted"] += 1
        following = ticket.next_dual()
        work["dual_returned"] += 1
        state["dual"] = following["dual"]
        work["inward_roundoff_count"] += int(following["inward_roundoff"])
        event["dual_after"] = write_dual(dual_stream, state["dual"], work)
        event["dual_inward_roundoff"] = following["inward_roundoff"]
        row["parameter_after"] = parameter_identity(model)
        event["status"] = "numerical_step_completed"
    except BaseException as error:
        primary = error; event["first_error"] = error_row(error)
        if work["first_error"] is None: work["first_error"] = event["first_error"]
    for target, source in (("selected_mac_attempted", "linear_attempted_mac"),
        ("selected_mac_returned", "linear_returned_mac"), ("selected_exp_attempted", "moment_exp_attempted_elements"),
        ("selected_exp_returned", "moment_exp_returned_elements"), ("metric_scalar_attempted", "metric_scalar_attempted"),
        ("metric_scalar_returned", "metric_scalar_returned")):
        work[target] += event["forward_work"][source]
    for final in (lambda: fold_state(event["tensor_work"], work), lambda: journal(journal_stream, event, work)):
        try: final()
        except BaseException as error:
            work["cleanup_errors"].append(error_row(error))
            if primary is None: primary = error; work["first_error"] = work["first_error"] or error_row(error)
            else: primary.add_note("same_mu_step_save=" + repr(error))
    if primary is not None: raise primary
    work["completed_steps"] = step; work["active_step"] = None
    return row


def _fit(args, seed, arm, data, constraint_ids, deadline, work, baseline, state):
    require(seed == 1103 and arm == "joint" and PLAN["steps"] == 600 and PLAN["batch_size"] == 64
            and PLAN["training_inputs"] == 1078 and len(data["id"]) == 1078, "Original fixed 1103 joint plan")
    require(sm.EPSILON == sm.DUAL_STEP == 1 / 512 and sm.DUAL_CAP == 1
            and sm.METRICS == ("moment_eta5", "negative_quality", "pixel", "mac_over_18000"),
            "Fixed same-mu constants and column meanings")
    counts = selected.balanced_counts(64)
    state["context"] = np.random.default_rng(CONTEXT_SEED)
    state["leaf"] = torch.Generator(device="cpu").manual_seed(LEAF_SEED)
    state["batches"] = np.empty((600, 64), dtype="<i8")
    work["context_rng_initial_state"] = state["context"].bit_generator.state
    work["leaf_rng_initial_sha256"] = rng_identity(state["leaf"])
    global_rng_before = torch.random.get_rng_state().clone()
    output = args.output / f"{seed}_{arm}"; output.mkdir(); state["output"] = output
    model, inventory = initial(args.inputs, seed)
    model.set_arm(arm); shape_gate(model, work)
    before = parameter_identity(model)
    require(before == INITIAL_PARAMETERS, "Same actual paired initial eighteen parameters")
    fixed = {name: digest for name, digest in before.items() if not dict(model.named_parameters())[name].requires_grad}
    buffers = {name: value.detach().clone() for name, value in model.named_buffers()}
    groups = []
    for parameters, rate in ((list(model.theta.values()), PLAN["theta_learning_rate"]),
                             ([model.alpha, model.beta], PLAN["phi_learning_rate"])):
        active = [parameter for parameter in parameters if parameter.requires_grad]
        if active: groups.append(dict(params=active, lr=rate))
    optimizer = torch.optim.Adam(groups, betas=tuple(PLAN["adam_betas"]), eps=PLAN["adam_epsilon"],
                                 weight_decay=0, foreach=False, fused=False, amsgrad=False)
    info = dict(seed=seed, arm=arm, initial_arrays_decoded=inventory, parameter_before=before,
        trainable_parameters={name: int(p.numel()) for name, p in model.named_parameters() if p.requires_grad},
        completed_updates=0, optimizer_state_reinitialized=True, training_objective="uniform_P1078_root_moment_eta5",
        eta=5, epsilon=1/512, dual_step=1/512, dual_cap=1, dual_initial="zero",
        constraint_scope="same-mu C512 moment/negative_quality/pixel/physical_MAC differences",
        numeric_scope="continuous_F64_surrogate_not_physical_qplus", signed_loss_allowed=True,
        sampled_log_or_CE=False, context_seed=CONTEXT_SEED, leaf_seed=LEAF_SEED,
        leaf_count_denominator=selected.DENOMINATOR, leaf_samples_per_context=[1]*5,
        context_proposal="uniform P1078", leaf_proposal="fixed balanced integer counts",
        draw_order="begin then actual context/leaf draws; fixed-seed replay is not a claim of hidden future randomness",
        expected_batch_table_sha256=BATCH_SHA256, selected_compute_work=work,
        hard_gate_evaluation="not_evaluated", external_inputs_read=False)
    generator, actor = model.exported()
    npz(output / "initial_generator.npz", generator); npz(output / "initial_actor.npz", actor)
    npz(output / "sampling_initial.npz", dict(rng_state=state["leaf"].get_state().numpy().copy(),
        **{f"counts_{i}": c.numpy().copy() for i, c in enumerate(counts)}))
    start_wall, start_cpu = time.monotonic(), time.process_time()
    values, info["initial_training"] = full_score(model, data, deadline, "initial", work)
    npz(output / "initial_training.npz", values)
    baseline.initialize(values, data, constraint_ids)
    npz(output / "context_baseline.npz", dict(id=baseline.constraint_ids,
        metrics=baseline.value.numpy(), train_ids=baseline.ids))
    state["dual"] = torch.zeros((512, 4), dtype=torch.float64)
    dump(output / "START.json", info)
    with (output / "updates.jsonl").open("x", encoding="utf-8") as updates, (output / "attempts.jsonl").open("x", encoding="utf-8") as attempts, (output / "same_mu_work.jsonl").open("x", encoding="utf-8") as work_log, (output / "dual_states.f64le").open("xb") as dual_log:
        write_dual(dual_log, state["dual"], work)
        for step in range(1, 601):
            require(time.monotonic() < deadline, "Deadline before fixed same-mu update")
            work["phase"] = "same_mu_update"; work["current_step"] = step
            wall, cpu = time.monotonic(), time.process_time()
            attempts.write(json.dumps(dict(event="update_started", step=step)) + "\n")
            attempts.flush(); os.fsync(attempts.fileno())
            row = one_step(model, optimizer, data, counts, baseline, state, step, work_log, dual_log, work)
            info["completed_updates"] = work["completed_updates"]
            row.update(wall_seconds=time.monotonic()-wall, cpu_seconds=time.process_time()-cpu)
            updates.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            updates.flush(); os.fsync(updates.fileno())
            attempts.write(json.dumps(dict(event="update_completed_and_logged", step=step)) + "\n")
            attempts.flush(); os.fsync(attempts.fileno())
    require(work["completed_steps"] == work["completed_updates"] == 600, "Complete fixed fit")
    work["observed_batches_sha256"] = hashlib.sha256(state["batches"].tobytes()).hexdigest()
    require(work["observed_batches_sha256"] == BATCH_SHA256, "Same full streamed context table as prior controls")
    shape_gate(model, work)
    after = parameter_identity(model)
    require(all(after[name] == digest for name, digest in fixed.items()), "A frozen parameter changed")
    require(all(torch.equal(dict(model.named_buffers())[name], value) for name, value in buffers.items()),
            "Fixed normalizer or route costs changed")
    generator, actor = model.exported()
    npz(output / "generator.npz", generator); npz(output / "actor.npz", actor)
    optimizer_state = {}
    for name, parameter in model.named_parameters():
        for state_name, value in optimizer.state.get(parameter, {}).items():
            optimizer_state[name + "/" + state_name] = value.detach().numpy().copy() if torch.is_tensor(value) else np.asarray(value)
    npz(output / "optimizer.npz", optimizer_state)
    values, info["final_training"] = full_score(model, data, deadline, "final", work)
    require(work["shape_checks_attempted"] == work["shape_checks_returned"] == 602
        and all(work[name] == 600 for name in ("context_draw_attempted", "context_draw_returned", "batches_recorded",
            "leaf_sampler_attempted", "leaf_sampler_returned", "selected_attempted", "selected_returned",
            "step_work_created", "begin_attempted", "begin_returned", "form_attempted", "form_returned",
            "backward_attempted", "backward_returned", "optimizer_attempted", "optimizer_returned",
            "dual_attempted", "dual_returned", "selected_log_records")),
        "Complete one-shot ordered call counts")
    require(work["selected_mac_attempted"] == work["selected_mac_returned"] == 1258291200
        and work["selected_exp_attempted"] == work["selected_exp_returned"] == 192000
        and work["metric_scalar_attempted"] == work["metric_scalar_returned"] == 87705600
        and work["dual_records"] == work["dual_write_attempted"] == work["dual_write_returned"] == 601
        and work["dual_bytes_reserved"] == work["dual_bytes_returned"] == 9846784,
        "Complete selected four-column and full dual-trajectory costs")
    scores = work["full_score_calls"]
    require(len(scores) == 34 and all(row["returned"] and row["work"]["completed"] for row in scores)
        and sum(row["contexts"] for row in scores) == work["full_summary_contexts"] == 2156
        and sum(row["work"]["linear_returned_mac"] for row in scores) == 1393707392
        and sum(row["work"]["moment_exp_returned_elements"] for row in scores) == 689920
        and sum(row["work"]["metric_scalar_returned"] for row in scores) == 75056928,
        "Two complete paid full four-column scores")
    require(torch.equal(torch.random.get_rng_state(), global_rng_before), "Global Torch RNG unchanged")
    work["numerical_completed"] = True; work["phase"] = "final_output"
    npz(output / "final_training.npz", values)
    info.update(parameter_after=after, changed_parameters=[name for name in before if before[name] != after[name]],
        fixed_parameters_unchanged=True, buffers_unchanged=True, wall_seconds=time.monotonic()-start_wall,
        cpu_seconds=time.process_time()-start_cpu, measured_scope="initial scoring, updates, saves and final scoring; setup excluded",
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        peak_rss_scope="cumulative process peak, not isolated per-fit memory")
    return info, output
