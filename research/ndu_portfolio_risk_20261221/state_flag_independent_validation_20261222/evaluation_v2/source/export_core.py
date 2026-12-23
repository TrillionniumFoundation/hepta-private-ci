"""Target-blind fixed full-tree P/q52 export; legacy sources are gated first."""
import time
import traceback
import numpy as np
import torch
from model import JointLowCost
from path_math import PathFailure
from state_flag_io import (array_sha, load_arrays, load_model, model_identity,
                           save_standard_actor, write_arrays, write_json)
from state_flag_kernel import (Ledger, actual_actions, bits, edit_from_original,
                               exact_q_total, finite, finite_law, quantize, require, tree_once)

SEEDS = (7103, 8207, 9301)
EDIT = {7103: -10, 8207: -8, 9301: -8}
COUNT, BATCH = 10000, 32


def save_node(arrays, prefix, probability):
    arrays[prefix + "_probability"] = probability
    try:
        node = quantize(probability)
    except PathFailure as error:
        if str(error) != "Positive CDF interval disappeared":
            raise
        evidence = {}
        for name, value in error.evidence.items():
            key = prefix + "_failure_" + name
            arrays[key] = value
            evidence[key] = dict(shape=list(value.shape), sha256=array_sha(value))
        return None, dict(node=prefix, type=type(error).__name__, message=str(error), evidence=evidence)
    for name in ("cdf", "counts"):
        arrays[prefix + "_" + name] = node[name]
    return node, None


def compact_images(tree, arrays):
    n = len(tree["p0"])
    a, b, c = tree["image0"], tree["image_i"], tree["image_ti"]
    require(tuple(a.shape) == (n, 10, 64) and tuple(b.shape) == (n, 10, 64)
            and tuple(c.shape) == (n, 10, 10, 64), "saved_image_layout")
    require(torch.equal(bits(a), bits(a[:, :1, :].expand_as(a))), "draft_image_independence")
    require(torch.equal(bits(c), bits(c[:, :1, :, :].expand_as(c))), "TI_old_token_independence")
    for name, value in (("image0", a[:, 0, :]), ("image_i", b), ("image_ti", c[:, 0, :, :])):
        finite(value, name)
        require(((value >= 0) & (value <= 1)).all(), "image_range")
        arrays[name] = value


def export_actors(root, output, model, alpha, beta, seed):
    original, result = model_identity(model), []
    generator = load_arrays(root / "inputs" / str(seed) / "generator.npz")
    try:
        for arm, c in (("baseline", 0), ("edited", EDIT[seed])):
            edit_from_original(model, alpha, beta, c)
            after = model_identity(model)
            require(all(after[k] == v for k, v in original.items()
                        if k not in ("parameter::alpha", "parameter::beta")), "unchanged_body_buffers")
            path = output / (arm + "_actor.npz")
            saved = save_standard_actor(path, model)
            actor = load_arrays(path)
            require(set(actor) == {"standard_weight", "standard_bias", "mean", "scale"}, "four_arrays")
            rebuilt = JointLowCost(generator, actor).requires_grad_(False)
            require(model_identity(rebuilt) == after, "export_readback_identity")
            result.append(dict(arm=arm, c=c, artifact=dict(path=path.name, **saved),
                alpha_old=float(alpha[90, 2]).hex(), alpha_new=float(model.alpha[90, 2]).hex(),
                beta_old=float(beta[2]).hex(), beta_new=float(model.beta[2]).hex(), identity=after,
                permitted_actor_elements=["alpha[90,2]", "beta[2]"] if c else []))
    finally:
        edit_from_original(model, alpha, beta, 0)
    require(model_identity(model) == original, "actor_export_restoration")
    return result


def batch(model, inputs, ids, alpha, beta, seed, ledger):
    arrays = dict(id=ids)
    started = ledger.clock()
    tree = tree_once(model, inputs, ledger)
    ledger.elapsed("body", started)
    compact_images(tree, arrays)
    require(torch.equal(tree["xt"][..., 90], torch.ones_like(tree["xt"][..., 90]))
            and not bool(tree["x0"][..., 90].any()) and not bool(tree["xi"][..., 90].any()),
            "original_state_flag_layout")
    physical, failures = {}, []
    for family in ("p0", "pt", "pit"):
        node, error = save_node(arrays, "physical_" + family, tree[family])
        if node is not None:
            physical[family] = node
        if error is not None:
            failures.append(error)
    rows, baseline = [], None
    try:
        for arm, c in (("baseline", 0), ("edited", EDIT[seed])):
            edit_from_original(model, alpha, beta, c)
            started = ledger.clock()
            logits, actions = actual_actions(model, tree, ledger)
            ledger.elapsed("actor_actual_and_audit", started)
            mass = model.terminal_mass(tree, actions)
            finite_law(mass, "p")
            arrays[arm + "_p_mass"] = mass
            nodes, actor_failures = [], []
            for i, probability in enumerate(actions):
                node, error = save_node(arrays, arm + "_actor_" + str(i), probability)
                nodes.append(node)
                if error is not None:
                    actor_failures.append(error)
            complete_q, exact_rows = not failures and not actor_failures, 0
            if complete_q:
                exact_rows = exact_q_total(physical, nodes)
                qtree = dict(tree, **{k: v["mass"] for k, v in physical.items()})
                qmass = model.terminal_mass(qtree, [v["mass"] for v in nodes])
                finite_law(qmass, "q")
                arrays[arm + "_q_mass"] = qmass
            if baseline is None:
                baseline = logits, actions, nodes
            old_l, old_a, old_q = baseline
            shift = logits[1] - old_l[1]
            shift[..., 2] -= c
            drift = dict(post_t_shift_residual=float(shift.abs().max()))
            for i, name in ((0, "root"), (2, "post_i")):
                drift[name] = dict(logit_changed_bits=int((bits(logits[i]) != bits(old_l[i])).sum()),
                    probability_changed_bits=int((bits(actions[i]) != bits(old_a[i])).sum()),
                    max_logit_difference=float((logits[i] - old_l[i]).abs().max()),
                    q_count_max_difference=None if nodes[i] is None or old_q[i] is None else
                    int((nodes[i]["counts"] - old_q[i]["counts"]).abs().max()))
            rows.append(dict(arm=arm, c=c, q_valid=complete_q, exact_q_rows=exact_rows,
                             q_failures=failures + actor_failures, drift=drift,
                             logits_identity=[array_sha(x) for x in logits]))
    finally:
        edit_from_original(model, alpha, beta, 0)
    return arrays, rows


def fit(root, output, data, seed, emit, checkpoint):
    output.mkdir(exist_ok=False)
    ledger, files, rows = Ledger(), [], []
    model, metadata = load_model(root / "inputs" / str(seed), seed)
    before = model_identity(model)
    alpha, beta = model.alpha.detach().clone(), model.beta.detach().clone()
    result = dict(seed=seed, complete=False, source_checkpoint=metadata, identity_before=before)
    started = time.perf_counter_ns()
    try:
        result["actors"] = export_actors(root, output, model, alpha, beta, seed)
        for start in range(0, COUNT, BATCH):
            checkpoint()
            stop = min(COUNT, start + BATCH)
            arrays, evidence = batch(model, data["x"][start:stop], data["id"][start:stop],
                                     alpha, beta, seed, ledger)
            name = "BATCH_" + str(start).zfill(5) + ".npz"
            artifact = dict(path=name, start=start, stop=stop,
                            **write_arrays(output / name, arrays))
            files.append(artifact)
            rows.append(dict(start=start, stop=stop, evidence=evidence))
            emit(dict(event="batch_saved", seed=seed, **artifact,
                      q_valid={r["arm"]: r["q_valid"] for r in evidence}))
        expected = dict(body=COUNT*611872, actor_actual=COUNT*2*120*288, actor_audit=COUNT*2*120*288)
        require(ledger.totals() == expected and all(x["returned"] for x in ledger.calls), "actual_mac_ledger")
        result["complete"] = True
    except BaseException as error:
        result.update(complete=False, failure_type=type(error).__name__, failure=str(error),
                      traceback=traceback.format_exc())
        if hasattr(error, "evidence"):
            write_arrays(output / "FIRST_FAILURE_ARRAYS.npz", error.evidence)
        raise
    finally:
        try:
            edit_from_original(model, alpha, beta, 0)
            after = model_identity(model)
            result.update(identity_after=after, before_after_equal=after == before)
            result["complete"] = result["complete"] and after == before
        except BaseException:
            result.update(complete=False, restoration_failure=traceback.format_exc())
        result.update(batch_files=files, completed_batches=len(files),
                      returned_forward_macs=ledger.totals(), optimizer_updates=0,
                      elapsed_before_final_files_ns=time.perf_counter_ns()-started, target_arrays_read=False)
        write_json(output / "BATCH_EVIDENCE.json", rows)
        write_json(output / "WORK.json", dict(calls=ledger.calls, timings=ledger.timings,
                    scope="actual returned Linear calls; wall also includes other work and IO"))
        write_json(output / "RESULT.json", result)
    return result


def run(root, output, data, emit, checkpoint):
    require(np.__version__ == "2.3.5" and torch.__version__ == "2.14.0+cpu", "retained_versions")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    require(set(data) == {"x", "id"} and data["x"].shape == (COUNT, 128)
            and data["x"].dtype == np.float32 and data["id"].dtype == np.int64
            and np.array_equal(data["id"], np.arange(2000000, 2010000)), "fixed_mnist_inputs")
    require(np.isfinite(data["x"]).all() and ((data["x"] >= 0) & (data["x"] <= 1)).all(), "input_range")
    inputs = dict(x=torch.from_numpy(data["x"]).to(torch.float64), id=torch.from_numpy(data["id"]))
    results = []
    with torch.no_grad():
        for seed in SEEDS:
            result = fit(root, output / str(seed), inputs, seed, emit, checkpoint)
            results.append(result)
            require(result["complete"], "complete_fixed_fit_before_next_seed")
    require(all(x["complete"] for x in results), "complete_fixed_export")
    return dict(schema="hepta.stateflag.mnist-export.v1", complete=True, seeds=list(SEEDS),
                count=COUNT, batch_size=BATCH, tail_batch=16, results=results,
                profile="legacy full-tree P and rounded-CDF q52; not selected-only",
                target_arrays_read=False, model_inputs=COUNT*3, sampled_paths=0, optimizer_updates=0,
                q_failure_is_not_export_failure=True)
