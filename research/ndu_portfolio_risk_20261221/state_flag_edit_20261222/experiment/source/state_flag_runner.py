"""One fixed three-seed search; preserve every candidate and original checkpoint."""
import math
import time
import traceback

import numpy as np
import torch

from state_flag_io import (array_sha, identity, load_data, load_model, model_identity,
                           save_standard_actor, write_arrays, write_json)
from state_flag_kernel import (BATCH_SIZE, GRID, Ledger, edit_from_original,
                               evaluate_batch, require)

SEEDS = (7103, 8207, 9301)


def mean(values):
    return math.fsum(float(x) for x in values) / len(values)


def tag(c):
    return ("m" + str(-c)) if c < 0 else "p" + str(c)


def fit(root, output, data, seed, journal):
    output.mkdir(exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    model, metadata = load_model(root / "inputs" / str(seed), seed)
    original = model_identity(model)
    alpha, beta = model.alpha.detach().clone(), model.beta.detach().clone()
    ledger = Ledger()
    values = np.empty((33, 512, 8), dtype=np.float64)
    values.fill(np.nan)
    valid_q = np.zeros((33, 512), dtype=np.bool_)
    routes = np.full((33, 512, 10), np.nan, dtype=np.float64)
    evidence, batch_files = [], []
    result = dict(seed=seed, passed=False, source_checkpoint=metadata,
                  identity_before=original, scope="training-set research edit; no deployment",
                  candidate_evaluation_order=[0] + [c for c in GRID if c],
                  columns=["p_ce5", "q_ce5", "p_quality", "q_quality", "p_macs",
                           "q_macs", "proposal_ce5", "proposal_derivative"])
    try:
        for start in range(0, 512, BATCH_SIZE):
            stop, arrays = start + BATCH_SIZE, {}
            def callback(c, pvalue, predicted, qresult, mass, drift, checks, numeric):
                index, prefix = GRID.index(c), tag(c)
                for column, source_column in ((0, 0), (2, 1), (4, 2)):
                    values[index, start:stop, column] = pvalue[:, source_column].numpy()
                values[index, start:stop, 6:] = predicted.numpy()
                arrays[prefix + "_p_mass"] = mass
                for family, tensors in numeric.items():
                    for j, tensor in enumerate(tensors):
                        arrays[prefix + "_" + family + "_" + str(j)] = tensor
                route_p = torch.stack([x.sum(-1) for x in mass.split((10, 100, 100, 10, 100), -1)], -1)
                routes[index, start:stop, :5] = route_p.numpy()
                for j, node in enumerate(qresult["nodes"]):
                    for name in ("cdf", "counts"):
                        arrays[prefix + "_actor_" + str(j) + "_" + name] = node[name]
                row = dict(seed=seed, start=start, stop=stop, c=c, q_valid=qresult["valid"],
                           drift=drift, checks=checks, exact_rational_rows=qresult["exact_rational_rows"],
                           p_ce5_batch_mean=mean(pvalue[:, 0]), q_failure=None)
                if qresult["valid"]:
                    for column, source_column in ((1, 0), (3, 1), (5, 2)):
                        values[index, start:stop, column] = qresult["metrics"][:, source_column].numpy()
                    valid_q[index, start:stop] = True
                    route_q = torch.stack([x.sum(-1) for x in qresult["mass"].split((10, 100, 100, 10, 100), -1)], -1)
                    routes[index, start:stop, 5:] = route_q.numpy()
                    row["checks"]["q_mass_max_error"] = float((qresult["mass"].sum(-1)-1).abs().max())
                    row["positive_p_zero_q_leaves"] = int(((mass > 0) & (qresult["mass"] == 0)).sum())
                else:
                    err = qresult["error"]
                    row["q_failure"] = {"type": err["type"], "message": err["message"],
                        "failed_actor_family_index": len(qresult["nodes"]), "evidence_arrays": {}}
                    for name, tensor in err["evidence"].items():
                        key = prefix + "_q_failure_" + name
                        arrays[key] = tensor
                        row["q_failure"]["evidence_arrays"][key] = dict(shape=list(tensor.shape),
                            dtype=str(tensor.dtype), sha256=array_sha(tensor))
                evidence.append(row)
                journal(dict(event="candidate_batch_completed", **row))
            common = evaluate_batch(model, data["x"][start:stop], data["target"][start:stop],
                                    data["label"][start:stop], alpha, beta, ledger, callback)
            arrays.update(quality=common["quality"], reward=common["reward"], ids=data["id"][start:stop])
            for family, node in common["physical"].items():
                for name in ("probability", "cdf", "counts"):
                    arrays["physical_" + family + "_" + name] = node[name]
            stamp = ledger.clock()
            name = "BATCH_" + str(start).zfill(3) + ".npz"
            batch_files.append(dict(path=name, **write_arrays(output / name, arrays)))
            ledger.elapsed("batch_artifact_write", stamp)
            journal(dict(event="batch_artifact_saved", seed=seed, start=start, artifact=batch_files[-1]))
        require(np.isfinite(values[:, :, [0, 2, 4, 6, 7]]).all(), "complete_p_grid_required")
        zero = GRID.index(0)
        require(valid_q[zero].all(), "baseline_q_incomplete")
        summary = []
        for j, c in enumerate(GRID):
            pmean = [mean(values[j, :, k]) for k in (0, 2, 4)]
            qmean = [mean(values[j, :, k]) for k in (1, 3, 5)] if valid_q[j].all() else None
            summary.append(dict(c=c, p_ce5=pmean[0], p_quality=pmean[1], p_macs=pmean[2],
                p_return=pmean[1]-5e-6*pmean[2], q_valid=bool(valid_q[j].all()),
                q_ce5=None if qmean is None else qmean[0],
                q_quality=None if qmean is None else qmean[1],
                q_macs=None if qmean is None else qmean[2],
                q_return=None if qmean is None else qmean[1]-5e-6*qmean[2],
                q_unavailable_rows=int((~valid_q[j]).sum()),
                proposal_ce5=mean(values[j, :, 6]), proposal_derivative=mean(values[j, :, 7])))
        winner = min(summary, key=lambda r: (-r["p_ce5"], abs(r["c"]), r["c"]))
        baseline = summary[zero]
        dp = winner["p_ce5"]-baseline["p_ce5"]
        dq = winner["q_ce5"]-baseline["q_ce5"] if winner["q_valid"] else None
        accepted = winner["c"] if winner["c"] != 0 and dp > 0 and dq is not None and dq >= 0 else 0
        require(model_identity(model) == original, "original_model_not_restored_after_search")
        proposal_artifact = None
        if winner["c"]:
            edit_from_original(model, alpha, beta, winner["c"])
            proposal_artifact = dict(path="PROPOSED_STANDARD_ACTOR.npz",
                **save_standard_actor(output / "PROPOSED_STANDARD_ACTOR.npz", model),
                alpha_old_hex=float(alpha[90, 2]).hex(), alpha_new_hex=float(model.alpha[90, 2]).hex(),
                beta_old_hex=float(beta[2]).hex(), beta_new_hex=float(model.beta[2]).hex(),
                deployment_pointer_changed=False, optimizer_state_reused=False)
            edit_from_original(model, alpha, beta, 0)
        require(model_identity(model) == original, "original_model_not_restored_after_export")
        expected = dict(body=512*611872, actor_actual=512*33*120*288, actor_audit=512*33*120*288)
        require(ledger.totals() == expected and all(c["returned"] for c in ledger.calls),
                "actual_forward_budget_differs")
        result.update(passed=True, candidates=summary, c_P=winner["c"], c_accept=accepted,
            delta_p_ce5=dp, delta_q_ce5=dq, near_zero_difference=abs(dp) < 1e-12,
            selected_at_grid_boundary=abs(winner["c"]) == 32, proposed_actor=proposal_artifact,
            selection="math.fsum of 512 saved F64 conditional CE values / 512; tie abs(c), c",
            acceptance="P winner improves P strictly and q mean is available and nondecreasing; otherwise original",
            completed_candidates=33, input_candidates=33*512, body_input_expansions=512,
            optimizer_updates=0, backward_calls=0, sampled_paths=0)
    except BaseException as error:
        result.update(passed=False, failure_type=type(error).__name__, failure=str(error),
                      traceback=traceback.format_exc())
        if hasattr(error, "evidence"):
            write_arrays(output / "FAILURE_ARRAYS.npz", error.evidence)
    finally:
        result.update(before_final_artifacts_wall_ns=time.perf_counter_ns()-started,
                      before_final_artifacts_cpu_ns=time.process_time_ns()-cpu,
                      returned_forward_macs=ledger.totals(), batch_files=batch_files,
                      completed_candidate_batches=len(evidence), identity_after=model_identity(model),
                      q_missing_values_have_explicit_mask=True)
        write_arrays(output / "CANDIDATE_VALUES.npz", dict(values=values, q_valid=valid_q,
                    routes=routes, c=np.array(GRID, dtype=np.int64), id=data["id"]))
        write_json(output / "EVIDENCE.json", evidence)
        write_json(output / "WORK.json", dict(calls=ledger.calls, timings=ledger.timings,
                    timing_scope="completed phases only; full fit interval includes uncategorized and failure work"))
        write_json(output / "RESULT.json", result)
    return result


def run(root, output, journal):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    require(np.__version__ == "2.3.5" and torch.__version__ == "2.14.0+cpu", "runtime_versions")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    data = load_data(root / "inputs" / "data.npz")
    results = []
    with torch.no_grad():
        for seed in SEEDS:
            journal(dict(event="seed_started", seed=seed))
            row = fit(root, output / str(seed), data, seed, journal)
            results.append(row)
            journal(dict(event="seed_finished", seed=seed, passed=row["passed"],
                         c_P=row.get("c_P"), c_accept=row.get("c_accept")))
            if not row["passed"]:
                break
    passed = len(results) == 3 and all(r["passed"] for r in results)
    total = {k: sum(r["returned_forward_macs"][k] for r in results)
             for k in ("body", "actor_actual", "actor_audit")}
    if passed:
        require(sum(total.values()) == 4443389952, "complete_three_seed_cost")
    return dict(schema="hepta.state-flag-grid.results.v1", passed=passed,
                risk_aversion=5.0, grid=list(GRID), seeds=list(SEEDS),
                results=results, returned_forward_macs=total,
                wall_including_seed_artifacts_ns=time.perf_counter_ns()-started,
                cpu_including_seed_artifacts_ns=time.process_time_ns()-cpu,
                backward_calls=0, optimizer_updates=0, validation_inputs=0,
                scope="fixed training set only; two-weight proposals on copies; no deployment or speedup claim")
