"""Compile an already-exposed guarded policy into a real frozen-feature Q147 head.

No utility-driven selection or retuning. Numerical solver status never replaces
post-serialization execution of the original complete NumpyPolicy forward path.
"""
from pathlib import Path
from fractions import Fraction as F
import ast
import copy
import datetime
import gzip
import json
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.optimize import linprog, minimize, LinearConstraint

HERE = Path(__file__).resolve().parent
FIRST = HERE.parent / "fresh_law_audit"
FOLLOW = HERE.parent / "robust_law_followup"
sys.path.insert(0, str(FOLLOW))
import run_followup as follow
audit = follow.audit
from artifact_io import canonical, save, sha
from task_graph import backward_values


def actual_policy_class(ctx):
    path = audit.SOURCE / "vendor/frozen_joint/joint_deploy.py"
    tree = ast.parse(path.read_text(), filename=str(path))
    body = [node for node in tree.body if getattr(node, "name", None) in ("prior_mass", "NumpyPolicy")
            or isinstance(node, ast.Assign)]
    ns = dict(np=np, public_features=ctx.ns["public_features"])
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), ns)
    return ns["NumpyPolicy"]


def prepare_world(ctx, ActualPolicy, model, public, old_results):
    policy = ActualPolicy(model)
    state_map = audit.p.enumerate_states(ctx, public, True, 25000)
    pairs = sorted(state_map.items(), key=lambda item: item[1]["tick"])
    keys, states = [x[0] for x in pairs], [x[1] for x in pairs]
    indices = {key: i for i, key in enumerate(keys)}
    masks = np.asarray([ctx.legal(public, state) for state in states])
    action_map = [np.flatnonzero(mask).tolist() for mask in masks]
    split = public["id"].rsplit("/", 2)[1]
    certificate_path = FOLLOW / "certificates" / f"{split}_fixed_learned_interval_direct_ridge_learned_head.json.gz"
    certificate = json.loads(gzip.decompress(certificate_path.read_bytes()))
    target = np.asarray([action_map[i][a] for i, a in enumerate(certificate["policy"])], dtype=np.int64)
    own_path = FOLLOW / "certificates" / f"{split}_fixed_learned_interval_own_law_exact_DP.json.gz"
    assert json.loads(gzip.decompress(own_path.read_bytes()))["policy"] == certificate["policy"]
    assert sha(canonical(keys).encode()) == old_results["topological_state_order_sha256"]
    assert sha(canonical(action_map).encode()) == old_results["action_map_sha256"]
    features, actual_scores, baseline_actions = [], [], []
    frozen_scores = []
    frozen_model = ctx.NumpyPolicy(model)
    frozen_world = audit.p.WorldPolicy(ctx, public, frozen_model, None)
    theta = ctx.head(model)
    for state, mask in zip(states, masks):
        mass, bank, pub = policy.represent(public, state)
        net = policy.network
        hidden = np.tanh(net["w1"] @ np.r_[pub, mass, bank] + net["b1"])
        features.append(np.r_[hidden, 1.])
        result = policy.predict(public, state)
        scores = np.asarray(result["q"])
        actual_scores.append(scores)
        baseline_actions.append(int(np.argmax(np.where(mask, scores, -np.inf))))
        h = frozen_world.feature(state)[0]
        frozen_scores.append(ctx.predicted(theta, h)[0])
    baseline_actions = np.asarray(baseline_actions, dtype=np.int64)
    frozen_actions = np.argmax(np.where(masks, np.asarray(frozen_scores), -np.inf), axis=1)
    expected_changed = np.asarray([entry["changed"] for entry in certificate["checks"]])
    assert np.array_equal(target != frozen_actions, expected_changed)
    raw = {
        "learned": audit.law_graph(ctx, public, states, indices,
            ctx.Oracle(public, audit.p.OwnTableLaw(frozen_model, ctx), frozen_model.confusion)),
        "independent": audit.law_graph(ctx, public, states, indices,
            ctx.Oracle(public, ctx.law, frozen_model.confusion)),
    }
    points = {name: follow.normalize_point_graph(graph, masks)[0] for name, graph in raw.items()}
    return dict(public=public, split=split, states=states, masks=masks, action_map=action_map,
                H=np.asarray(features), base_scores=np.asarray(actual_scores), target=target,
                baseline_actions=baseline_actions, frozen_actions=frozen_actions,
                raw=raw, points=points, old_results=old_results,
                baseline_arithmetic_action_mismatches=int(np.count_nonzero(baseline_actions != frozen_actions)),
                original_forward_vs_checked_score_max=float(np.max(np.abs(np.asarray(actual_scores) - frozen_scores))))


def constraints(worlds, theta, margin):
    rows, rhs, strict_flags, metas, exact_terms = [], [], [], [], []
    fixed_checks = 0
    for wi, world in enumerate(worlds):
        for si, (h, scores, mask, target) in enumerate(zip(world["H"], world["base_scores"], world["masks"], world["target"])):
            target = int(target)
            for competitor in np.flatnonzero(mask):
                competitor = int(competitor)
                if competitor == target:
                    continue
                strict = target > competitor
                if target in audit.TERMINAL and competitor in audit.TERMINAL:
                    assert scores[target] > scores[competitor] if strict else scores[target] >= scores[competitor]
                    fixed_checks += 1
                    continue
                row = np.zeros(147)
                if 1 <= competitor <= 3:
                    row[(competitor - 1) * 49:competitor * 49] += h
                    competitor_base = float(h @ theta[competitor - 1])
                else:
                    competitor_base = float(scores[competitor])
                if 1 <= target <= 3:
                    row[(target - 1) * 49:target * 49] -= h
                    target_base = float(h @ theta[target - 1])
                else:
                    target_base = float(scores[target])
                rows.append(row)
                rhs.append(target_base - competitor_base - (float(margin) if strict else 0.))
                strict_flags.append(float(strict))
                metas.append(dict(world=wi, state=si, target=target, competitor=competitor, strict=strict))
                exact_terms.append((h.copy(), float(scores[target]), float(scores[competitor]), target, competitor, strict))
    A = np.asarray(rows)
    b = np.asarray(rhs)
    return A, b, np.asarray(strict_flags), metas, exact_terms, fixed_checks


def exact_rhs(term, theta, margin):
    h, terminal_target, terminal_competitor, target, competitor, strict = term
    def score(action, terminal):
        if 1 <= action <= 3:
            return sum((F(float(x)) * F(float(y)) for x, y in zip(h, theta[action - 1])), F(0))
        return F(terminal)
    return score(target, terminal_target) - score(competitor, terminal_competitor) - (margin if strict else F(0))


def lp_record(result, cpu, wall):
    return dict(status=int(result.status), success=bool(result.success), message=str(result.message),
                objective=None if result.fun is None else float(result.fun),
                iterations=None if result.nit is None else int(result.nit),
                cpu_seconds=time.process_time() - cpu, wall_seconds=time.perf_counter() - wall)


def run_lp(c, A, b, bounds, options, A_eq=None, b_eq=None):
    cpu, wall = time.process_time(), time.perf_counter()
    result = linprog(c, A_ub=A, b_ub=b, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs", options=options)
    return result, lp_record(result, cpu, wall)


def inspect_candidate(name, delta, base, ctx, ActualPolicy, worlds, A, b, cap):
    artifact = copy.deepcopy(base)
    original = ctx.head(base)
    theta = original.copy()
    theta[:3] += delta.reshape(3, 49)
    artifact["network"]["w2"] = theta[:, :-1].tolist()
    artifact["network"]["b2"] = theta[:, -1].tolist()
    encoded = canonical(artifact).encode()
    path = HERE / "private" / f"{name}_checkpoint.json.gz"
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as stream:
        stream.write(gzip.compress(encoded, mtime=0))
    reloaded = json.loads(gzip.decompress(path.read_bytes()))
    recovered = ctx.head(reloaded)
    assert np.array_equal(recovered.view(np.uint64), theta.view(np.uint64))
    assert np.array_equal(recovered[3].view(np.uint64), original[3].view(np.uint64))
    other = copy.deepcopy(reloaded)
    other["network"]["w2"] = base["network"]["w2"]
    other["network"]["b2"] = base["network"]["b2"]
    assert other == base
    actual_delta = recovered[:3] - original[:3]
    squared_exact = sum(((F(float(x)) - F(float(y))) ** 2 for x, y in zip(recovered[:3].ravel(), original[:3].ravel())), F(0))
    norm_pass = squared_exact <= cap * cap
    actual = ActualPolicy(reloaded)
    records = []
    total_mismatches = 0
    for world in worlds:
        predicted, scores = [], []
        for state, mask in zip(world["states"], world["masks"]):
            row = np.asarray(actual.predict(world["public"], state)["q"])
            scores.append(row)
            predicted.append(int(np.argmax(np.where(mask, row, -np.inf))))
        predicted = np.asarray(predicted, dtype=np.int64)
        mismatches = np.flatnonzero(predicted != world["target"])
        total_mismatches += len(mismatches)
        record = dict(world_id=world["public"]["id"], states=len(predicted), target_action_mismatches=len(mismatches),
            unaccepted_state_action_mismatches=int(np.count_nonzero((world["target"] == world["frozen_actions"]) & (predicted != world["frozen_actions"]))),
            selected_actions_sha256=sha(predicted.tobytes()), target_actions_sha256=sha(world["target"].tobytes()),
            mismatch_examples=[dict(state=int(i), target=int(world["target"][i]), actual=int(predicted[i])) for i in mismatches[:10]])
        if len(mismatches) == 0:
            local = [world["action_map"][i].index(int(action)) for i, action in enumerate(predicted)]
            baseline = [world["action_map"][i].index(int(action)) for i, action in enumerate(world["frozen_actions"])]
            evaluations = {}
            for law, point in world["points"].items():
                values = follow.value_report(point, world["raw"][law], local, baseline, world["action_map"])
                previous = world["old_results"]["results"]["fixed_learned_interval"]["arms"]["direct_ridge/learned_head"]["evaluations"][law]["guarded"]
                assert values["exact_value_sha256"] == previous["exact_value_sha256"]
                assert values["original_float_root_utility"] == previous["original_float_root_utility"]
                evaluations[law] = dict(root_utility=values["root_utility"], root_delta=values["root_delta"],
                    all_state_min_delta=values["all_state_min_delta"], all_state_negative_count=values["all_state_negative_count"],
                    exact_value_sha256=values["exact_value_sha256"], prior_gate_value_hash_match=True,
                    original_float_root_utility=values["original_float_root_utility"])
            record["evaluations"] = evaluations
        records.append(record)
    return dict(name=name, serialized_checkpoint_sha256=sha(encoded), checkpoint_gzip_sha256=sha(path.read_bytes()),
                changed_binary64_words=int(np.count_nonzero(recovered.view(np.uint64) != original.view(np.uint64))),
                delta_frobenius=float(np.sqrt(float(squared_exact))), exact_cap_squared_check=norm_pass,
                delta_linf=float(np.max(np.abs(actual_delta))),
                numerical_constraint_violation_max=float(max(0., np.max(A @ actual_delta.ravel() - b))),
                serialization_roundtrip_exact=True, original_complete_numpy_forward=True,
                target_action_mismatches=total_mismatches,
                accepted_as_capped_compile=bool(norm_pass and total_mismatches == 0 and all(w["baseline_arithmetic_action_mismatches"] == 0 for w in worlds)),
                worlds=records)


def infeasible_diagnostics(A, b, strict, terms, theta, cap, options):
    zero_b = b + strict * float(F(1, 16777216))
    # Zero margin is a closed outer relaxation of the desired tie-broken policy.
    slack, slack_record = run_lp(np.r_[np.zeros(147), 1.], np.c_[A, -np.ones(len(A))], zero_b,
        [(None, None)] * 147 + [(0., None)], options)
    margin, margin_record = run_lp(np.r_[np.zeros(147), -1.], np.c_[A, strict], zero_b,
        [(None, None)] * 148, options)
    dual, dual_record = run_lp(zero_b, None, None, [(0., None)] * len(A), options,
        A_eq=np.vstack([A.T, np.ones(len(A))]), b_eq=np.r_[np.zeros(147), 1.])
    report = dict(closed_relaxation_minimum_uniform_slack=slack_record,
                  maximum_strict_margin=margin_record, normalized_separation_dual=dual_record)
    if margin.success:
        report["maximum_strict_margin"]["margin"] = float(margin.x[-1])
    if slack.success:
        report["closed_relaxation_minimum_uniform_slack"]["slack"] = float(slack.x[-1])
        report["closed_relaxation_minimum_uniform_slack"]["delta_frobenius"] = float(np.linalg.norm(slack.x[:147]))
    if dual.success:
        y = [F(float(x)) for x in dual.x]
        assert all(x >= 0 for x in y)
        r = [F(0)] * 147
        yb = F(0)
        support = []
        for i, multiplier in enumerate(y):
            if multiplier:
                support.append(i)
                yb += multiplier * exact_rhs(terms[i], theta, F(0))
                for j in np.flatnonzero(A[i]):
                    r[int(j)] += multiplier * F(float(A[i, j]))
        residual_l1 = sum(map(abs, r), F(0))
        cap_upper = yb + cap * residual_l1
        witness = dict(nonnegative_exact=True, multiplier_count=len(support),
            sum_multipliers_exact=str(sum(y, F(0))), rhs_dot_exact=str(yb),
            residual_l1_exact=str(residual_l1), cap_contradiction_upper_exact=str(cap_upper),
            exact_uncapped_affine_infeasibility=bool(yb < 0 and residual_l1 == 0),
            exact_cap_affine_infeasibility=bool(cap_upper < 0),
            interpretation="Exact certificate for the frozen real affine-score relaxation at serialized floating features; not automatically a proof about every implementation-specific floating reduction.")
        report["exact_witness"] = witness
        save(HERE / "private/FARKAS_MULTIPLIERS.json.gz", dict(support=support, weights=[str(y[i]) for i in support], witness=witness))
    return report


def main():
    begin_cpu, begin_wall = time.process_time(), time.perf_counter()
    protocol_bytes = (HERE / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    for relative, expected in protocol["input_sha256"].items():
        assert sha((HERE.parent / relative).read_bytes()) == expected, relative
    save(HERE / "RUN_STARTED.json", dict(protocol_sha256=sha(protocol_bytes), run_source_sha256=sha(Path(__file__).read_bytes()),
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), python=sys.version, numpy=np.__version__, scipy=scipy.__version__))
    (HERE / "private").mkdir(exist_ok=True)
    old_protocol = json.loads((FIRST / "PROTOCOL_FROZEN.json").read_text())
    models = audit.load_bound_inputs(old_protocol)
    ctx = audit.p.load_context(audit.SOURCE / "vendor/frozen_joint")
    ActualPolicy = actual_policy_class(ctx)
    schedules = {x["public"]["id"]: x["public"] for x in json.loads((FIRST / "FRESH_SCHEDULES.json").read_text())}
    previous = json.loads((FOLLOW / "RESULTS.json").read_text())
    worlds = [prepare_world(ctx, ActualPolicy, models["A"], schedules[row["world_id"]], row) for row in previous["worlds"]]
    assert sum(len(w["states"]) for w in worlds) == 1004
    theta = ctx.head(models["A"])[:3]
    margin, cap = F(protocol["solver"]["strict_margin"]), F(protocol["solver"]["cap_frobenius"])
    A, b, strict, metas, terms, fixed_checks = constraints(worlds, theta, margin)
    save(HERE / "private/CONSTRAINT_METADATA.json.gz", metas)
    np.savez_compressed(HERE / "private/CONSTRAINTS.npz", A=A, b=b, strict=strict)
    setup = dict(states=1004, inequalities=len(A), fixed_terminal_comparisons=fixed_checks,
        strict_inequalities=int(strict.sum()), weak_inequalities=int(len(strict) - strict.sum()),
        A_sha256=sha(A.tobytes()), b_sha256=sha(b.tobytes()),
        baseline_arithmetic_action_mismatches=sum(w["baseline_arithmetic_action_mismatches"] for w in worlds),
        original_forward_vs_checked_score_max=max(w["original_forward_vs_checked_score_max"] for w in worlds),
        desired_changes_from_A=sum(int(np.count_nonzero(w["target"] != w["frozen_actions"])) for w in worlds))
    print(json.dumps(dict(stage="prepared", **setup)), flush=True)
    options = dict(primal_feasibility_tolerance=protocol["solver"]["feasibility_tolerance"],
                   dual_feasibility_tolerance=protocol["solver"]["feasibility_tolerance"],
                   time_limit=protocol["solver"]["linprog_time_limit_seconds"],
                   maxiter=protocol["solver"]["linprog_maxiter"])
    lp_A = np.vstack([np.c_[A, np.zeros(len(A))],
                      np.c_[np.eye(147), -np.ones(147)], np.c_[-np.eye(147), -np.ones(147)]])
    lp_b = np.r_[b, np.zeros(294)]
    primary, primary_record = run_lp(np.r_[np.zeros(147), 1.], lp_A, lp_b,
        [(None, None)] * 147 + [(0., None)], options)
    print(json.dumps(dict(stage="primary_lp", **primary_record)), flush=True)
    candidates, diagnostics, qp_record = [], None, None
    if primary.success:
        candidates.append(inspect_candidate("uncapped_min_linf", primary.x[:147], models["A"], ctx,
                                            ActualPolicy, worlds, A, b, cap))
        qp_cpu, qp_wall = time.process_time(), time.perf_counter()
        def callback(_x):
            if time.process_time() - qp_cpu > 45.:
                raise TimeoutError("frozen QP CPU budget exceeded")
        try:
            qp = minimize(lambda d: .5 * float(d @ d), primary.x[:147], jac=lambda d: d,
                constraints=[LinearConstraint(A, -np.inf, b)], method="SLSQP", callback=callback,
                options=dict(maxiter=400, ftol=1e-12, disp=False))
            qp_record = dict(success=bool(qp.success), status=int(qp.status), message=str(qp.message),
                iterations=int(qp.nit), objective=float(qp.fun), cpu_seconds=time.process_time() - qp_cpu,
                wall_seconds=time.perf_counter() - qp_wall,
                interpretation="Numerical convex minimum-norm solve; feasibility and actual execution independently checked.")
            if np.isfinite(qp.x).all():
                candidates.append(inspect_candidate("minimum_frobenius_qp", qp.x, models["A"], ctx,
                                                    ActualPolicy, worlds, A, b, cap))
        except TimeoutError as error:
            qp_record = dict(success=False, message=str(error), cpu_seconds=time.process_time() - qp_cpu,
                             wall_seconds=time.perf_counter() - qp_wall)
    elif primary.status == 2:
        diagnostics = infeasible_diagnostics(A, b, strict, terms, theta, cap, options)
    result = dict(protocol_sha256=sha(protocol_bytes), setup=setup, primary_lp=primary_record,
                  minimum_frobenius_qp=qp_record, infeasible_diagnostics=diagnostics, candidates=candidates,
                  any_exact_actor_policy_match=any(x["target_action_mismatches"] == 0 for x in candidates),
                  any_accepted_capped_compile=any(x["accepted_as_capped_compile"] for x in candidates),
                  total_cpu_seconds=time.process_time() - begin_cpu, total_wall_seconds=time.perf_counter() - begin_wall,
                  scope=protocol["scope"], status="completed_without_protocol_changes")
    save(HERE / "RESULTS.json", result)
    print(json.dumps(dict(stage="complete", accepted=result["any_accepted_capped_compile"],
                          cpu_seconds=result["total_cpu_seconds"], wall_seconds=result["total_wall_seconds"])), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        with (HERE / "FAILURE.txt").open("x") as stream:
            stream.write(traceback.format_exc())
        raise
