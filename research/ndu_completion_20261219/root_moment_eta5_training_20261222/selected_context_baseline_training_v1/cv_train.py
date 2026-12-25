"""Fixed n=1 or n=2 context-baseline fit; original full-tree controls remain unchanged."""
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
from train import parameter_identity, score_training
from selected_leaf import DENOMINATOR, balanced_counts, make_words
from selected_context_baseline import new_work, selected_context_baseline
from cv_baseline import FrozenBaseline
from training_shape import fixed_training_model

LEAF_SEED = 1401103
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
SELECTED_LOG_LINE_CAP = 32768
SELECTED_LOG_BYTE_CAP = 600 * SELECTED_LOG_LINE_CAP


def new_fit_work():
    return dict(schema="hepta.selected-context-baseline.fixed-fit-work.v1", sample_count=None,
        api={"before": {}, "after": {}}, baseline={"before": None, "after": None}, baseline_ready=False,
        baseline_hash_attempted=0, baseline_hash_returned=0, baseline_hash_bytes_reserved=0, baseline_hash_bytes_returned=0,
        baseline_gather_attempted_elements=0, baseline_gather_returned_elements=0, cv_scalar_attempted=0, cv_scalar_returned=0,
        observed_batches_sha256=None, phase="not_started", current_step=0, completed_updates=0,
        shape_checks_attempted=0, shape_checks_returned=0,
        sampler_attempted=0, sampler_returned=0, selected_attempted=0, selected_returned=0,
        selected_mac_attempted=0, selected_mac_returned=0,
        selected_exp_attempted=0, selected_exp_returned=0,
        backward_attempted=0, backward_returned=0, optimizer_attempted=0, optimizer_returned=0,
        selected_log_records=0, selected_log_bytes=0, selected_log_reserved_bytes=0, full_score_calls=[],
        active_step=None, first_error=None, cleanup_errors=[], numerical_completed=False)


def shape_gate(model, work):
    work["shape_checks_attempted"] += 1
    observed = fixed_training_model(model)
    work["shape_checks_returned"] += 1
    work["last_model_layout"] = observed


def rng_identity(generator):
    return hashlib.sha256(generator.get_state().numpy().tobytes()).hexdigest()


class FullScoreCalls:
    """Only observes original score_training calls; no alternate value computation."""
    def __init__(self, model, phase, work):
        self.model, self.phase, self.work = model, phase, work
    def objective(self, *args, **kwargs):
        count = len(args[0])
        row = dict(phase=self.phase, contexts=count, planned_linear_mac=646432 * count,
                   planned_moment_exp=320 * count, returned=False)
        self.work["full_score_calls"].append(row)
        value = self.model.objective(*args, **kwargs)
        row["returned"] = True
        return value


def full_score(model, data, deadline, phase, work):
    work["phase"] = phase + "_full_score"
    return score_training(FullScoreCalls(model, phase, work), data, False, deadline,
                          objective_mode="root_moment_eta5")


def selected_step(model, args, indices, baseline, samples, counts, generator, stream, step, work):
    event = dict(step=step, sample_plan=list(samples), words=None, forward_work=new_work(),
                 sampler_returned=False, baseline_values=None, estimated_moment=None, raw_estimated_moment=None,
                 estimated_total_mass=None, first_error=None)
    work["active_step"] = event
    result = primary = None
    try:
        fixed_baseline = baseline.take(indices, event)
        work["sampler_attempted"] += 1
        words = make_words(generator, 64, samples)
        work["sampler_returned"] += 1
        event["sampler_returned"] = True; event["words"] = [value.tolist() for value in words]
        work["selected_attempted"] += 1
        result = selected_context_baseline(model, *args, counts, words, fixed_baseline, work=event["forward_work"],
                                          arm="joint", forward_mac_limit=64 * (5792 + 26976 * samples[0]))
        work["selected_returned"] += 1
        event["estimated_moment"] = result["estimated_moment"].detach().tolist()
        event["raw_estimated_moment"] = result["raw_estimated_moment"].detach().tolist()
        event["estimated_total_mass"] = result["estimated_total_mass"].detach().tolist()
    except BaseException as error:
        primary = error
        event["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        if work["first_error"] is None: work["first_error"] = event["first_error"]
    wrapper = event["forward_work"]; forward = wrapper["selected"]
    work["cv_scalar_attempted"] += wrapper["scalar_attempted"]
    work["cv_scalar_returned"] += wrapper["scalar_returned"]
    for field, source in (("selected_mac_attempted", "linear_attempted_mac"),
                          ("selected_mac_returned", "linear_returned_mac"),
                          ("selected_exp_attempted", "moment_exp_attempted_elements"),
                          ("selected_exp_returned", "moment_exp_returned_elements")):
        work[field] += forward[source]
    try:
        line = json.dumps(event, sort_keys=True, allow_nan=False) + "\n"
        size = len(line.encode("utf-8"))
        require(size <= SELECTED_LOG_LINE_CAP and work["selected_log_bytes"] + size <= SELECTED_LOG_BYTE_CAP,
                "Selected work journal cap")
        work["selected_log_reserved_bytes"] += size
        require(stream.write(line) == len(line), "Complete selected journal write")
        stream.flush(); os.fsync(stream.fileno())
        work["selected_log_bytes"] += size; work["selected_log_records"] += 1
    except BaseException as error:
        work["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)[:1000]))
        if primary is None: primary = error
        else: primary.add_note("selected_journal_error=" + repr(error))
    if primary is not None:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(primary).__name__, message=str(primary)[:1000])
        raise primary
    work["active_step"] = None
    return result


def fit_cv(args, seed, arm, data, batches, deadline, *, work, sample_count, api_observer):
    """The caller owns partial work; baseline/API final observations preserve the first failure."""
    require(type(work) is dict and work == new_fit_work(), "Fresh fit work")
    require(type(sample_count) is int and sample_count in (1, 2), "Fixed n1/n2 profile")
    work["sample_count"] = sample_count
    baseline, primary, completed = FrozenBaseline(work), None, None
    try:
        api_observer("before", work)
        completed = _fit_cv(args, seed, arm, data, batches, deadline, work, sample_count, baseline)
    except BaseException as error:
        primary = error
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
    for final in (baseline.finish, lambda: api_observer("after", work)):
        try:
            final()
        except BaseException as error:
            observed = dict(type=type(error).__name__, message=str(error)[:1000])
            work["cleanup_errors"].append(observed)
            if primary is None: primary = error; work["first_error"] = observed
            else: primary.add_note("cv_final_check=" + repr(error))
    if primary is not None: raise primary
    info, output = completed
    try:
        require(work["baseline_ready"] and work["baseline_hash_attempted"] == work["baseline_hash_returned"] == 604
                and work["baseline_hash_bytes_reserved"] == work["baseline_hash_bytes_returned"] == 341696,
                "Complete baseline first/last and batch identities")
        dump(output / "RESULT.json", info)
        manifest(output)
        return info
    except BaseException as error:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def _fit_cv(args, seed, arm, data, batches, deadline, work, sample_count, baseline):
    samples = (sample_count,) * 5
    objective_mode = "root_moment_eta5"
    require(seed == 1103 and arm == "joint", "Fixed CV 1103 joint fit")
    require(PLAN["steps"] == 600 and PLAN["batch_size"] == 64 and PLAN["training_inputs"] == 1078,
            "Original update/context plan")
    require(isinstance(batches, np.ndarray) and batches.dtype == np.dtype("<i8")
            and batches.shape == (600, 64) and batches.flags.c_contiguous
            and bool(((batches >= 0) & (batches < 1078)).all()) and len(data["id"]) == 1078,
            "Fixed retained batch table")
    batch_digest = hashlib.sha256(batches.tobytes()).hexdigest()
    require(batch_digest == BATCH_SHA256, "Same paired full-tree batch bytes")
    work["observed_batches_sha256"] = batch_digest
    counts = balanced_counts(64)
    leaf_generator = torch.Generator(device="cpu").manual_seed(LEAF_SEED)
    work["leaf_rng_initial_sha256"] = rng_identity(leaf_generator)
    global_rng_before = torch.random.get_rng_state().clone()
    output = args.output / f"{seed}_{arm}"
    output.mkdir()
    model, inventory = initial(args.inputs, seed)
    model.set_arm(arm)
    shape_gate(model, work)
    before = parameter_identity(model)
    require(before == INITIAL_PARAMETERS, "Same actual paired initial parameters")
    fixed = {name: digest for name, digest in before.items() if not dict(model.named_parameters())[name].requires_grad}
    buffers = {name: value.detach().clone() for name, value in model.named_buffers()}
    groups = []
    for parameters, rate in ((list(model.theta.values()), PLAN["theta_learning_rate"]),
                             ([model.alpha, model.beta], PLAN["phi_learning_rate"])):
        active = [parameter for parameter in parameters if parameter.requires_grad]
        if active:
            groups.append(dict(params=active, lr=rate))
    optimizer = torch.optim.Adam(groups, betas=tuple(PLAN["adam_betas"]), eps=PLAN["adam_epsilon"],
                                 weight_decay=0, foreach=False, fused=False, amsgrad=False)
    info = dict(seed=seed, arm=arm, initial_arrays_decoded=inventory, parameter_before=before,
                trainable_parameters={name: int(p.numel()) for name, p in model.named_parameters() if p.requires_grad},
                completed_updates=0, optimizer_state_reinitialized=True)
    if objective_mode == "root_moment_eta5":
        info.update(training_objective="root_moment_eta5", eta=5,
                    loss_reduction="mean_per_context_joint_moment",
                    numeric_scope="continuous_F64_surrogate_not_physical_qplus",
                    gradient_estimator="five_route_full_support_stopped_proposal_and_paid_context_baseline",
                    signed_loss_allowed=True, sampled_log_or_CE=False, baseline_source="this_fit_initial_full_score",
                    leaf_seed=LEAF_SEED, leaf_count_denominator=DENOMINATOR,
                    leaf_samples_per_context=list(samples), proposal="fixed balanced integer counts",
                    batch_table_sha256=batch_digest, selected_compute_work=work)
    generator, actor = model.exported()
    npz(output / "initial_generator.npz", generator); npz(output / "initial_actor.npz", actor)
    npz(output / "sampling_initial.npz", dict(rng_state=leaf_generator.get_state().numpy().copy(),
        **{f"counts_{i}": c.numpy().copy() for i, c in enumerate(counts)}))
    start_wall, start_cpu = time.monotonic(), time.process_time()
    before_values, info["initial_training"] = full_score(model, data, deadline, "initial", work)
    npz(output / "initial_training.npz", before_values)
    baseline.initialize(before_values, data)
    npz(output / "context_baseline.npz", dict(id=baseline.ids, root_moment_eta5=baseline.value.numpy()))
    dump(output / "START.json", info)
    with (output / "updates.jsonl").open("x", encoding="utf-8") as journal, (output / "attempts.jsonl").open("x", encoding="utf-8") as attempts, (output / "selected_work.jsonl").open("x", encoding="utf-8") as selected_log:
        try:
            def attempt(event, step):
                attempts.write(json.dumps(dict(event=event, seed=seed, arm=arm, step=step)) + "\n")
                attempts.flush(); os.fsync(attempts.fileno())
            for step, indices in enumerate(batches, 1):
                require(time.monotonic() < deadline, "Deadline before optimizer update")
                wall, cpu = time.monotonic(), time.process_time()
                attempt("update_started", step)
                work["phase"] = "selected_update"; work["current_step"] = step
                optimizer.zero_grad(set_to_none=True)
                outcome = selected_step(model, tensor_data(data, indices), indices, baseline, samples, counts,
                                        leaf_generator, selected_log, step, work)
                loss = outcome["loss"]
                attempt("backward_entered", step); work["backward_attempted"] += 1
                loss.backward()
                work["backward_returned"] += 1
                squared = 0.0
                for name, parameter in model.named_parameters():
                    if parameter.requires_grad:
                        if parameter.grad is None or not bool(torch.isfinite(parameter.grad).all()):
                            if work["first_error"] is None:
                                work["first_error"] = dict(type="FloatingPointError",
                                                          message="Missing or nonfinite gradient: " + name)
                            npz(output / "failed_gradients.npz", {n: p.grad.detach().cpu().numpy().copy()
                                for n, p in model.named_parameters() if p.grad is not None})
                            dump(output / "FAILED_STEP.json", dict(step=step, stage="gradient", parameter=name,
                                optimizer_entered=False, completed_updates=info["completed_updates"]))
                            raise FloatingPointError("Missing or nonfinite gradient: " + name)
                        squared += float(parameter.grad.square().sum())
                    else:
                        require(parameter.grad is None, "Frozen parameter acquired a gradient")
                row = dict(seed=seed, arm=arm, step=step,
                    batch_indices_sha256=hashlib.sha256(indices.tobytes()).hexdigest(),
                    before=dict(root_moment_estimate=float(outcome["estimated_moment"].detach().mean()),
                                full_tree_utility=None, full_tree_quality=None, full_tree_macs=None),
                    loss_gradient_norm=math.sqrt(squared))
                row["training_loss"] = float(loss.detach())
                row["loss_scope"] = "signed CV moment estimator; no sampled log; not a full-tree value"
                require(math.isfinite(squared), "Gradient norm overflow before optimizer")
                attempt("optimizer_entered", step); work["optimizer_attempted"] += 1
                try:
                    optimizer.step()
                    work["optimizer_returned"] += 1
                    shape_gate(model, work)
                    require(all(bool(torch.isfinite(p).all()) for p in model.parameters()), "Nonfinite updated parameter")
                except BaseException as error:
                    if work["first_error"] is None:
                        work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                    failed_generator, failed_actor = model.exported()
                    npz(output / "failed_generator.npz", failed_generator); npz(output / "failed_actor.npz", failed_actor)
                    dump(output / "FAILED_STEP.json", dict(step=step, stage="optimizer_or_parameter_validation",
                        optimizer_entered=True, completed_updates=info["completed_updates"], failure=traceback.format_exc()))
                    raise
                info["completed_updates"] = step; work["completed_updates"] = step
                row.update(parameter_after=parameter_identity(model), wall_seconds=time.monotonic()-wall,
                           cpu_seconds=time.process_time()-cpu)
                journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
                journal.flush(); os.fsync(journal.fileno())
                attempt("update_completed_and_logged", step)
        except BaseException as error:
            observed = dict(type=type(error).__name__, message=str(error)[:1000])
            if work["first_error"] is None: work["first_error"] = observed
            elif work["first_error"] != observed: work["cleanup_errors"].append(observed)
            raise
    require(info["completed_updates"] == PLAN["steps"], "Incomplete fit")
    require(hashlib.sha256(batches.tobytes()).hexdigest() == batch_digest, "Batch table unchanged")
    work["leaf_rng_final_sha256"] = rng_identity(leaf_generator)
    npz(output / "sampling_final.npz", dict(rng_state=leaf_generator.get_state().numpy().copy()))
    shape_gate(model, work)
    after = parameter_identity(model)
    require(all(after[name] == digest for name, digest in fixed.items()), "A frozen parameter changed")
    require(all(torch.equal(dict(model.named_buffers())[name], value) for name, value in buffers.items()),
            "Fixed normalizer or route costs changed")
    generator, actor = model.exported()
    npz(output / "generator.npz", generator); npz(output / "actor.npz", actor)
    state = {}
    for name, parameter in model.named_parameters():
        for state_name, value in optimizer.state.get(parameter, {}).items():
            state[name + "/" + state_name] = value.detach().cpu().numpy().copy() if torch.is_tensor(value) else np.asarray(value)
    npz(output / "optimizer.npz", state)
    values, info["final_training"] = full_score(model, data, deadline, "final", work)
    require(work["shape_checks_attempted"] == work["shape_checks_returned"] == 602
            and work["sampler_attempted"] == work["sampler_returned"] == 600
            and work["selected_attempted"] == work["selected_returned"] == 600
            and work["selected_mac_attempted"] == work["selected_mac_returned"] == 38400 * (5792 + 26976 * sample_count)
            and work["selected_exp_attempted"] == work["selected_exp_returned"] == 192000 * sample_count
            and work["cv_scalar_attempted"] == work["cv_scalar_returned"] == 38400 * (20 * sample_count + 8)
            and work["baseline_gather_attempted_elements"] == work["baseline_gather_returned_elements"] == 38400
            and work["backward_attempted"] == work["backward_returned"] == 600
            and work["optimizer_attempted"] == work["optimizer_returned"] == 600
            and work["selected_log_records"] == 600, "Complete selected fit operation counts")
    scores = work["full_score_calls"]
    require(len(scores) == 34 and all(row["returned"] for row in scores)
            and sum(row["contexts"] for row in scores) == 2156
            and sum(row["planned_linear_mac"] for row in scores) == 1393707392
            and sum(row["planned_moment_exp"] for row in scores) == 689920,
            "Two complete unchanged full-tree scores")
    require(torch.equal(torch.random.get_rng_state(), global_rng_before), "Global Torch RNG unchanged")
    work["numerical_completed"] = True; work["phase"] = "final_output"
    npz(output / "final_training.npz", values)
    info.update(parameter_after=after, changed_parameters=[name for name in before if before[name] != after[name]],
        fixed_parameters_unchanged=True, buffers_unchanged=True, wall_seconds=time.monotonic()-start_wall,
        cpu_seconds=time.process_time()-start_cpu, measured_scope="initial scoring, updates, saves and final scoring; setup excluded",
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        peak_rss_scope="cumulative process peak, not a per-fit isolated memory measurement")
    return info, output

