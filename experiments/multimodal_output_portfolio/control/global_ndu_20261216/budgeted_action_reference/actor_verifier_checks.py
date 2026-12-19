"""Independent ledger, score-chain, and fixed-history LR engineering checks."""
import math

import numpy as np
import torch

from global_ndu_20261216.budgeted_action_reference import budgeted_four_neuron as model
from global_ndu_20261216.trajectory_partition.partition_utility import entropic_partition_utility

ATOL, RTOL, FD_ATOL, FD_RTOL = 2e-11, 2e-9, 3e-6, 3e-4
ETAS, STEPS = (0.0, 0.7, 3.0), (1e-5, 5e-6)
PARTIAL = {}


def array(value):
    return value.detach().numpy() if isinstance(value, torch.Tensor) else np.asarray(value)


def close(actual, expected, label, atol=ATOL, rtol=RTOL):
    a, b = array(actual), array(expected)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise AssertionError(label + ": shape or finite-domain mismatch")
    np.testing.assert_allclose(a, b, atol=atol, rtol=rtol, err_msg=label)
    return float(np.max(np.abs(a - b), initial=0.0))


def jacobian(value, theta):
    if not value.requires_grad:
        return np.zeros(theta.numel(), dtype=np.float64)
    gradient = torch.autograd.grad(value, theta, retain_graph=True, allow_unused=True)[0]
    return np.zeros(theta.numel()) if gradient is None else array(gradient)


def transformed(reward, eta):
    return reward if eta == 0 else -np.expm1(-eta * reward) / eta


def objective(result, eta):
    return entropic_partition_utility(result["reward"], result["joint_log_density"], eta,
                                     bounds=result["profile"].reward_bounds(), center=0.0)


def profile(fixtures, overrides):
    settings = dict(fixtures["default_profile"], **overrides)
    for name in ("cost_refine", "price_refine"):
        settings[name] = tuple(settings[name])
    return model.BudgetProfile(**settings)


def audit_batch(result, expected=None):
    p, totals = result["profile"], {"policy": 0, "reset": 0}
    init, policy, *tail = p.fees()
    for index, path in enumerate(result["trajectories"]):
        spent, reserve, remaining = p.cost_init, p.cost_decoder, p.budget-p.cost_init-p.cost_decoder
        gaps, counts, k = list(result["initial_gaps"]), [0]*4, 0
        payoff, loglaw, physical_time = -init, 0.0, 0.0
        explicit = False
        def ledger(s, r, left):
            assert min(s, r, left) >= 0 and s+r+left == p.budget
            return {"spent": s, "reserved": r, "remaining": left}
        for event in path["trace"]:
            assert not explicit and k < p.horizon
            assert any(p.cost_policy+c <= remaining for c in p.cost_refine)
            assert event["ledger_before_policy"] == ledger(spent, reserve, remaining)
            assert event["decision_index"] == k and event["state_before"]["last_count"] == tuple(counts)
            assert all(x is y for x, y in zip(event["state_before"]["gap"], gaps))
            spent, remaining = spent+p.cost_policy, remaining-p.cost_policy
            assert event["ledger_after_policy"] == ledger(spent, reserve, remaining)
            legal = tuple(j for j, c in enumerate(p.cost_refine) if c <= remaining)+(4,)
            action = model.ACTIONS.index(event["action"])
            assert event["legal_indices"] == legal and action in legal
            assert event["action_index"] == action
            feature = np.concatenate((array(result["encoded"]), np.tanh([float(x.detach()) for x in gaps]),
                np.tanh([float((b-g).detach()) for b, g in zip(result["barriers"], gaps)]),
                np.tanh(counts), [remaining/max(1, p.budget), k/max(1, p.horizon)]))
            close(event["policy_features"], feature, "full-state policy features")
            discount = p.gamma**k
            close(event["discount"], discount, "decision discount")
            close(event["policy_fee"], policy, "policy fee")
            payoff -= discount*policy
            loglaw += float(event["selected_policy_log_density"].detach())
            totals["policy"] += 1
            if action == 4:
                assert event["reset"] is None and "state_after" not in event
                close(event["refine_fee"], 0.0, "STOP refinement fee")
                explicit = True
            else:
                reset, physical = event["reset"], event["reset"]["physical"]
                assert physical[0] is gaps[action] and physical[3] is result["barriers"][action]
                assert physical[0].requires_grad == (counts[action] == 0 and gaps[action] is result["initial_gaps"][action])
                assert not reset["sample"]["gap"].requires_grad and not reset["sample"]["count"].requires_grad
                close(event["refine_fee"], tail[action], "selected refinement fee")
                payoff -= discount*tail[action]
                spent, remaining = spent+p.cost_refine[action], remaining-p.cost_refine[action]
                loglaw += float(reset["log_density"].detach())
                physical_time += float(physical[-1].detach())
                gaps[action], counts[action] = reset["sample"]["gap"], int(reset["sample"]["count"])
                assert all(x is y for x, y in zip(event["state_after"]["gap"], gaps))
                assert event["state_after"]["last_count"] == tuple(counts)
                k += 1
                totals["reset"] += 1
            assert event["ledger_after_action"] == ledger(spent, reserve, remaining)
        reason = "stop" if explicit else "horizon" if k == p.horizon else "budget"
        if reason == "budget":
            assert not any(p.cost_policy+c <= remaining for c in p.cost_refine)
        assert path["terminal_reason"] == reason and path["terminal_step"] == k
        assert path["explicit_stop"] == explicit
        assert path["ledger_before_decoder"] == ledger(spent, reserve, remaining)
        spent, reserve = spent+reserve, 0
        assert path["ledger_final"] == ledger(spent, reserve, remaining)
        assert path["terminal_last_count"] == tuple(counts)
        assert all(x is y for x, y in zip(path["terminal_gap"], gaps))
        heads = array(path["heads"])
        quality = 0.55*heads.mean()+0.45*heads.prod()
        close(path["quality"], quality, "four-head joint surrogate")
        close(path["reward"], payoff+p.gamma**k*(quality-tail[4]), "net reward fees and timing")
        close(path["joint_log_density"], loglaw, "one factor per policy/reset, including STOP")
        close(path["physical_time"], physical_time, "physical duration sum")
        close(path["terminal_discount"], p.gamma**k, "terminal discount")
        assert path["modeled_deployment_calls"] == dict(encoder=1, policy=len(path["trace"]),
            physical=k, reset=k, state_update=k, decoder=1)
        if expected is not None:
            e = expected[index]["expected"]
            assert (reason, k, len(path["trace"]), k, spent, remaining, 1) == tuple(
                e[name] for name in ("terminal_reason", "terminal_step", "policy_calls",
                                    "reset_calls", "spent", "remaining", "decoder_calls"))
            if e.get("another_text_would_fit_budget"):
                assert remaining >= p.cost_policy+p.cost_refine[0] and k == p.horizon
    m, policy_count, reset_count = len(result["trajectories"]), totals["policy"], totals["reset"]
    assert result["actual_reference_calls"] == dict(cached_encoder_calls=1, policy_calls=policy_count,
        physical_parameter_calls=reset_count, reset_sample_calls=reset_count if result["mode"] == "sample_from_supplied_bases" else 0,
        reset_log_density_calls=reset_count, state_update_calls=reset_count, decoder_calls=m, scalar_head_outputs=4*m)
    return dict(trajectories=m, policy=policy_count, reset=reset_count, modeled_encoders=m, actual_encoders=1)


def independent_parts(result, theta):
    raw, policy_rows, reset_rows, events = [], [], [], []
    for path in result["trajectories"]:
        raw.append(jacobian(path["reward"], theta))
        ps, rs = np.zeros(147), np.zeros(147)
        detail = []
        for event in path["trace"]:
            legal, selected = event["legal_indices"], event["action_index"]
            logits = array(event["policy_logits"])[list(legal)]
            prob = np.exp(logits-logits.max()); prob /= prob.sum()
            close(event["legal_probabilities"], prob, "independent normalized softmax")
            close(event["selected_policy_log_density"], np.log(prob[legal.index(selected)]), "selected policy log")
            jlogit = np.stack([jacobian(event["policy_logits"][j], theta) for j in legal])
            policy_score = jlogit[legal.index(selected)]-prob@jlogit
            ps += policy_score
            row = {"action": event["action"], "policy_score": policy_score}
            if event["reset"] is not None:
                reset = event["reset"]
                physical = [float(x.detach()) for x in reset["physical"]]
                law = model.gap_bridge.reference.initial_gap_log_density_score(
                    int(reset["sample"]["count"]), float(reset["sample"]["gap"]), *physical)
                close(reset["log_density"], law["log_density"], "NumPy density forward")
                physical_jacobian = np.stack([jacobian(x, theta) for x in reset["physical"]])
                if reset["physical"][0] is result["initial_gaps"][selected]:
                    assert np.linalg.norm(physical_jacobian[0]) > 1e-10
                else:
                    assert np.count_nonzero(physical_jacobian[0]) == 0
                score = array(law["score"])
                reset_score = score@physical_jacobian
                rs += reset_score
                row.update(analytic_score=score, physical_jacobian=physical_jacobian, reset_score=reset_score)
            detail.append(row)
        close(jacobian(path["joint_log_density"], theta), ps+rs, "independent full joint score")
        policy_rows.append(ps); reset_rows.append(rs); events.append(detail)
    return {"payoff_jacobian": np.stack(raw), "policy_score": np.stack(policy_rows),
            "reset_score": np.stack(reset_rows), "event_pullbacks": events}


def replay_check(fixtures, cases):
    p = profile(fixtures, cases[0]["profile_overrides"])
    theta = model.deterministic_parameters(True)
    prompt = torch.tensor(fixtures["prompt"], dtype=torch.float64)
    histories = [case["history"] for case in cases]
    result = model.replay(theta, prompt, histories, p)
    PARTIAL.update(trace=model.detached_trace(result))
    ledger, parts = audit_batch(result, cases), independent_parts(result, theta)
    PARTIAL["independent_parts"] = parts
    reward, ell0 = array(result["reward"]), array(result["joint_log_density"])
    directions = np.array([[1.0]*147, [(-1.0)**i for i in range(147)],
                           [(-1.0)**i.bit_count() for i in range(147)]])
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    assert np.count_nonzero(directions) == 3*147
    rows = []
    for eta in ETAS:
        value = objective(result, eta)
        actual = jacobian(value, theta)
        weight, u = np.exp(-eta*reward), transformed(reward, eta)
        expected = np.mean(weight[:, None]*parts["payoff_jacobian"]+
            u[:, None]*(parts["policy_score"]+parts["reset_score"]), axis=0)
        PARTIAL["last_vjp"] = dict(eta=eta, actual=actual, expected=expected)
        error = close(actual, expected, "full 147-coordinate score plus payoff VJP")
        close(value, u.mean(), "degree-one utility forward")
        differences = []
        for direction in directions:
            predicted = float(actual@direction)
            for h in STEPS:
                values = []
                for sign in (-1, 1):
                    shifted = torch.tensor(array(theta)+sign*h*direction, dtype=torch.float64)
                    probe = model.replay(shifted, prompt, histories, p)
                    values.append(float(np.mean(np.exp(array(probe["joint_log_density"])-ell0)*
                                                transformed(array(probe["reward"]), eta))))
                fd = (values[1]-values[0])/(2*h)
                PARTIAL["last_fd"] = dict(eta=eta, step=h, direction=direction, probe_values=values, finite_difference=fd, vjp=predicted)
                close(fd, predicted, "fixed-history LR central difference", FD_ATOL, FD_RTOL)
                differences.append(dict(step=h, finite_difference=fd, vjp=predicted, absolute_error=abs(fd-predicted)))
        rows.append(dict(eta=eta, utility=float(value.detach()), gradient=actual,
                         independent_gradient=expected, max_vjp_error=error, lr_differences=differences))
    n0 = None
    if cases[0]["profile_overrides"] == {}:
        reset = result["trajectories"][2]["trace"][0]["reset"]
        physical = reset["physical"]
        score = model.gap_bridge.reference.initial_gap_log_density_score(
            int(reset["sample"]["count"]), float(reset["sample"]["gap"]), *[float(x.detach()) for x in physical])["score"]
        assert int(reset["sample"]["count"]) == 0 and float(score[3]) == 0.0
        mu, duration = float(physical[1].detach()), float(physical[4].detach())
        sigmoid_t = (duration-0.8)/0.05
        predicted = score[1]*0.015*(1-(mu/0.3)**2)+score[4]*0.0025*sigmoid_t*(1-sigmoid_t)
        observed = float(torch.autograd.grad(reset["log_density"], physical[3], retain_graph=True)[0])
        close(observed, predicted, "n0 direct barrier zero versus full mu/time chain")
        assert abs(observed) > 1e-10
        n0 = dict(direct_barrier_partial=float(score[3]), full_barrier_partial=observed, independent_chain=float(predicted))
    return dict(names=[c["name"] for c in cases], center=0.0, bounds=p.reward_bounds(), ledger=ledger,
                trace=model.detached_trace(result), independent_parts=parts, directions=directions,
                utility_checks=rows, n0_partial_check=n0)


def base_check(fixtures, case):
    p, theta = profile(fixtures, case["profile_overrides"]), model.deterministic_parameters(True)
    prompt = torch.tensor(fixtures["prompt"], dtype=torch.float64)
    bases = [torch.tensor(case[name], dtype=torch.float64) for name in ("action_uniform", "normal", "exponential")]
    sampled = model.rollout(theta, prompt, *bases, p)
    PARTIAL["sampled_trace"] = model.detached_trace(sampled)
    histories = model.freeze_histories(sampled)
    assert [[r["action"] for r in path] for path in histories] == case["expected_actions"]
    assert [p["terminal_reason"] for p in sampled["trajectories"]] == case["expected_terminal_reasons"]
    replayed = model.replay(theta, prompt, histories, p)
    PARTIAL["replay_trace"] = model.detached_trace(replayed)
    ledger = audit_batch(sampled); audit_batch(replayed)
    for key in ("reward", "joint_log_density"):
        close(sampled[key], replayed[key], "supplied-base versus fixed replay "+key)
    for a, b in zip(sampled["trajectories"], replayed["trajectories"]):
        for key in ("heads", "quality", "physical_time", "terminal_discount"):
            close(a[key], b[key], "sample/replay "+key)
        assert a["ledger_final"] == b["ledger_final"]
        for x, y in zip(a["terminal_gap"], b["terminal_gap"]):
            close(x, y, "sample/replay final gap")
    comparisons = [dict(eta=eta, gradient_error=close(jacobian(objective(sampled, eta), theta),
        jacobian(objective(replayed, eta), theta), "sample/replay full utility gradient")) for eta in ETAS]
    return dict(name=case["name"], ledger=ledger, frozen_histories=histories, comparisons=comparisons,
                sampled_trace=model.detached_trace(sampled), replay_trace=model.detached_trace(replayed))


def static_check(fixtures):
    p, theta = profile(fixtures, {}), model.deterministic_parameters(True)
    prompt = torch.tensor(fixtures["prompt"], dtype=torch.float64)
    static = model.static_stop(theta, prompt, p)
    learned = model.replay(theta, prompt, [[{"action": "STOP"}]], p)
    PARTIAL.update(static_trace=model.detached_trace(static), learned_trace=model.detached_trace(learned))
    audit_batch(learned)
    a, b = static["trajectories"][0], learned["trajectories"][0]
    assert a["trace"] == [] and a["terminal_reason"] == "static_stop" and a["terminal_step"] == 0
    assert a["ledger_final"] == dict(spent=4, reserved=0, remaining=10)
    assert a["ledger_before_decoder"] == dict(spent=2, reserved=2, remaining=10)
    assert a["modeled_deployment_calls"] == dict(encoder=1, policy=0, physical=0, reset=0, state_update=0, decoder=1)
    close(a["heads"], b["heads"], "static and learned STOP decode the same state")
    close(a["reward"], float(a["quality"].detach())-p.fees()[0]-p.fees()[-1], "static init/decode-only payoff")
    close(a["physical_time"], 0.0, "static physical time")
    close(a["terminal_discount"], 1.0, "static terminal discount")
    assert static["actual_reference_calls"] == dict(cached_encoder_calls=1, policy_calls=0,
        physical_parameter_calls=0, reset_sample_calls=0, reset_log_density_calls=0,
        state_update_calls=0, decoder_calls=1, scalar_head_outputs=4)
    close(static["joint_log_density"], [0.0], "deterministic static joint law")
    fee = p.fees()[1]
    difference = float((a["reward"]-b["reward"]).detach())
    assert difference > 0
    close(difference, fee, "static minus learned STOP raw return")
    ja, jb = jacobian(a["reward"], theta), jacobian(b["reward"], theta)
    close(ja, jb, "equal raw payoff path derivatives")
    rows = []
    for eta in ETAS:
        wa, wb = np.exp(-eta*float(a["reward"].detach())), np.exp(-eta*float(b["reward"].detach()))
        close(wb/wa, math.exp(eta*fee), "fee shift changes transformed path weights")
        path_difference = float(np.linalg.norm(wa*ja-wb*jb))
        ga, gb = jacobian(objective(static, eta), theta), jacobian(objective(learned, eta), theta)
        PARTIAL["last_static_comparison"] = dict(eta=eta, raw_static=ja, raw_learned=jb, gradient_static=ga, gradient_learned=gb)
        full_difference = float(np.linalg.norm(ga-gb))
        if eta > 0:
            assert path_difference > 1e-12
        assert full_difference > 1e-10
        rows.append(dict(eta=eta, raw_static_jacobian=ja, raw_learned_jacobian=jb,
            static_gradient=ga, learned_gradient=gb, transformed_path_difference=path_difference,
            full_law_gradient_difference=full_difference, weight_ratio=wb/wa))
    return dict(raw_reward_difference=difference, policy_fee=fee, checks=rows,
                static_trace=model.detached_trace(static), learned_trace=model.detached_trace(learned))
