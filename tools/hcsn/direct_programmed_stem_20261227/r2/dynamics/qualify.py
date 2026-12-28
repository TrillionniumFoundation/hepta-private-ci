"""Independent known-law episode qualification; no sampled training or fitting."""
import argparse
import copy
from decimal import Decimal, localcontext
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

from . import core

PRIORS = (.03, .19, .5, .83, .97)
TOLERANCE = 5e-12


def laws():
    base = core.default_spec()
    result = {"base": base}
    for name, rates, duration, emission in (
        ("slow", [[.13, .07], [.31, .71]], [.17, 1.23], [[.73, .27], [.11, .89]]),
        ("fast", [[1.3, .6], [.9, 2.]], [.12, .33], [[.92, .08], [.32, .68]]),
        ("long", [[.5, .2], [.5, .9]], [1.7, 2.3], [[.6, .4], [.25, .75]]),
        ("zero_limit", [[0., 0.], [0., .9]], [0., .2], [[.75, .25], [.25, .75]])):
        result[name] = dict(base, rates=rates, duration=duration, emission=emission)
    return result


def reference_law(spec):
    """60-digit closed generator exponential, separate from production phase code."""
    with localcontext() as ctx:
        ctx.prec = 60
        d = lambda x: Decimal(str(x))
        transitions, heads = [], []
        emission = [[d(v) for v in row] for row in spec["emission"]]
        for rates, duration in zip(spec["rates"], spec["duration"]):
            alpha, hit = map(d, rates)
            dt, rate = d(duration), alpha + hit
            decay = (-rate * dt).exp()
            eq = alpha / rate if rate else Decimal(0)
            ready = [eq * (1 - decay), eq + (1 - eq) * decay] if rate else [d(0), d(1)]
            transition = [[1 - r, r] for r in ready]
            transitions.append(transition)
            basis = []
            for p in (d(0), d(1)):
                ea, eh = (-alpha * dt).exp(), (-hit * dt).exp()
                transferred = alpha * dt * ea if alpha == hit else alpha * (ea - eh) / (hit - alpha)
                survival = (1 - p) * ea + p * eh + (1 - p) * transferred
                count = hit * (eq * dt + (p - eq) * (1 - decay) / rate) if rate else d(0)
                row = transition[int(p)]
                obs = [sum(row[s] * emission[s][o] for s in range(2)) for o in range(2)]
                basis.append([row[1], 1 - survival, count, *obs])
            heads.append(basis)
        reward = [[float(d(v) - d(spec["cost"][a])) for v in row]
                  for a, row in enumerate(spec["gross_utility"])]
        return dict(decimal_transition=transitions, decimal_emission=emission, heads=heads,
                    transition=[[[float(v) for v in row] for row in a] for a in transitions],
                    emission=[[float(v) for v in row] for row in emission], reward=reward,
                    discount=[math.exp(-spec["discount_rate"] * dt) for dt in spec["duration"]])


def path_sum(ref, prior, actions, observations):
    """Sum every latent path, rather than reusing the production Bayes recurrence."""
    with localcontext() as ctx:
        ctx.prec = 60
        p = Decimal(str(prior))
        total = [Decimal(0), Decimal(0)]
        for states in itertools.product(range(2), repeat=len(actions) + 1):
            mass = p if states[0] else 1 - p
            for t, (a, o) in enumerate(zip(actions, observations)):
                mass *= ref["decimal_transition"][a][states[t]][states[t + 1]]
                mass *= ref["decimal_emission"][states[t + 1]][o]
            total[states[-1]] += mass
        mass = sum(total)
        return [float(v / mass) for v in total], float(mass)


def reference_update(ref, belief, action, observation):
    p = ref["transition"][action]
    predicted = [sum(belief[s] * p[s][j] for s in range(2)) for j in range(2)]
    joint = [predicted[s] * ref["emission"][s][observation] for s in range(2)]
    z = sum(joint)
    return [v / z for v in joint], z


def bellman(ref, belief, horizon):
    """Scalar recursive planning, independent of alpha-vector compilation."""
    if horizon == 0:
        return 0., [0., 0.]
    values = []
    for action in range(2):
        value = sum(belief[s] * ref["reward"][action][s] for s in range(2))
        for observation in range(2):
            posterior, mass = reference_update(ref, belief, action, observation)
            value += ref["discount"][action] * mass * bellman(ref, posterior, horizon - 1)[0]
        values.append(value)
    return max(values), values


def best_latest_observation(ref, joint_by_observation, horizon):
    """Enumerate all 4**H time-dependent, latest-observation-only policies."""
    best, winner = -math.inf, None
    maps = tuple(itertools.product(range(2), repeat=2))
    for policy in itertools.product(maps, repeat=horizon):
        value = [[0., 0.], [0., 0.]]
        for mapping in reversed(policy):
            future = value
            value = [[0., 0.], [0., 0.]]
            for old_observation, action in enumerate(mapping):
                for state in range(2):
                    continuation = sum(ref["transition"][action][state][next_state]
                        * sum(ref["emission"][next_state][o] * future[o][next_state] for o in range(2))
                        for next_state in range(2))
                    value[old_observation][state] = (ref["reward"][action][state]
                                                   + ref["discount"][action] * continuation)
        score = sum(joint_by_observation[o][s] * value[o][s] for o in range(2) for s in range(2))
        if score > best:
            best, winner = score, policy
    return best, winner


def aliasing_comparison(skill, ref, prior):
    histories, joint = [], np.zeros((2, 2))
    for observations in itertools.product(range(2), repeat=3):
        p, mass = path_sum(ref, prior, [0, 0, 0], observations)
        session = core.start_session(skill, prior, "aliasing")
        for o in observations:
            session.observe("hold", core.fc.OBSERVATIONS[o])
        joint[observations[-1]] += mass * np.asarray(p)
        histories.append(dict(observations=list(observations), mass=mass, posterior=p,
                              action=session.decide()["action"], value=session.decide()["expected_utility"]))
    group_mass = joint.sum(axis=1)
    latest_forecast = joint[:, 1] / group_mass
    excess_brier = sum(h["mass"] * (h["posterior"][1] - latest_forecast[h["observations"][-1]]) ** 2
                       for h in histories)
    rows = []
    for horizon in (1, 2, 3):
        full = sum(h["mass"] * bellman(ref, h["posterior"], horizon)[0] for h in histories)
        candidate = sum(h["mass"] * core.fc.value(skill.generation, core.fc.Belief(*h["posterior"]), horizon)
                        for h in histories)
        latest, policy = best_latest_observation(ref, joint, horizon)
        rows.append(dict(horizon=horizon, stateful_utility=candidate, independent_optimal_utility=full,
                         best_latest_observation_utility=latest, memoryless_policy=policy,
                         utility_gap=full-latest, candidate_oracle_error=abs(candidate-full)))
    aliases = [(a, b) for a in histories for b in histories
               if a["observations"] < b["observations"] and a["observations"][-1] == b["observations"][-1]
               and a["action"] != b["action"]]
    return dict(prior=prior, prediction_excess_brier=excess_brier, control=rows,
                opposite_action_aliases=aliases, histories=histories)


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    specs = laws()
    protocol = dict(schema="hepta.hcsn.stateful-skill-protocol.v1", laws=specs, priors=PRIORS,
                    lengths=[1, 2, 3, 4, 5], action_schedules=["all_hold", "alternating_hold_emit"],
                    all_binary_observation_histories=True, horizons=[0, 1, 2, 3], tolerance=TOLERANCE,
                    compiler_has_evaluation_data_argument=False, fixture_results_before_freeze=0,
                    rate_shifts="declared model recompilation; not unknown-law adaptation",
                    sources={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in (Path(__file__), Path(core.__file__), Path(core.fc.__file__), Path(core.phase.__file__))})
    (output / "PROTOCOL.json").write_bytes(core._canonical(protocol) + b"\n")
    skills = {name: core.compile_skill(spec, generation_id="r2-"+name) for name, spec in specs.items()}
    manifests = {name: core.save_skill(skill, output / ("model_"+name)) for name, skill in skills.items()}
    candidate = core.edit_cost(skills["base"], [0., .15], "r2-cost-edit")
    manifests["cost_edit"] = core.save_skill(candidate, output / "model_cost_edit")
    (output / "CONSTRUCTION.json").write_bytes(core._canonical(dict(manifests=manifests,
        torch_imported="torch" in sys.modules, training_examples=0, optimizer_steps=0,
        gpu_weight_updates=0, source_protocol_sha256=hashlib.sha256((output / "PROTOCOL.json").read_bytes()).hexdigest())) + b"\n")
    errors = dict(posterior=0., log_evidence=0., prediction=0., value=0., reload=0., rollback=0.)
    counts = dict(histories=0, predictions=0, values=0, separated_actions=0, snapshot_roundtrips=0)
    comparison, edit_differences, frozen_arrays = {}, 0, 0
    for name, skill in skills.items():
        ref = reference_law(specs[name])
        loaded = core.load_skill(output / ("model_"+name))
        assert loaded.model_digest == skill.model_digest
        arrays = list(skill.generation.tensors.values()) + [a for level in skill.generation.levels for a in level]
        arrays += [skill.event_weights, skill.prediction_weights]
        for array in arrays:
            try:
                array.setflags(write=True)
            except ValueError:
                frozen_arrays += 1
            else:
                raise AssertionError("a supposedly immutable model array became writable")
        for prior, length, schedule in itertools.product(PRIORS, range(1, 6), range(2)):
            actions = [0 if schedule == 0 else t % 2 for t in range(length)]
            for observations in itertools.product(range(2), repeat=length):
                session = core.start_session(skill, prior, name)
                for a, o in zip(actions, observations):
                    session.observe(core.fc.ACTIONS[a], core.fc.OBSERVATIONS[o])
                truth, mass = path_sum(ref, prior, actions, observations)
                errors["posterior"] = max(errors["posterior"], max(abs(a-b) for a,b in zip(session.posterior,truth)))
                errors["log_evidence"] = max(errors["log_evidence"], abs(session.log_evidence-math.log(mass)))
                for action in range(2):
                    forecast = session.predict(core.fc.ACTIONS[action])
                    expected = [sum(Decimal(str(truth[s]))*ref["heads"][action][s][j] for s in range(2))
                                for j in range(len(core.COLUMNS))]
                    errors["prediction"] = max(errors["prediction"], max(abs(forecast[k]-float(v))
                        for k,v in zip(core.COLUMNS,expected)))
                    counts["predictions"] += 1
                for horizon in range(4):
                    value, q = bellman(ref, truth, horizon)
                    decision = session.decide(horizon)
                    errors["value"] = max(errors["value"], abs(value-decision["expected_utility"]))
                    if horizon and abs(q[0]-q[1]) > TOLERANCE:
                        assert decision["action"] == core.fc.ACTIONS[int(q[1]>q[0])]
                        counts["separated_actions"] += 1
                    counts["values"] += 1
                snapshot = json.loads(json.dumps(session.snapshot(), allow_nan=False))
                restored = core.restore_session(loaded, snapshot, name)
                assert restored.snapshot() == session.snapshot()
                assert restored.decide() == session.decide()
                counts["snapshot_roundtrips"] += 1
                if name == "base":
                    edited = session.rebind(candidate)
                    assert edited.posterior == session.posterior
                    assert all(edited.predict(a) == session.predict(a) for a in core.fc.ACTIONS)
                    edit_differences += edited.decide()["action"] != session.decide()["action"]
                    rollback = edited.rebind(loaded)
                    assert rollback.snapshot() == snapshot
                    assert rollback.decide() == session.decide()
                counts["histories"] += 1
        comparison[name] = [aliasing_comparison(skill, ref, prior) for prior in PRIORS]
    invalid = []
    session = core.start_session(skills["base"], .5, "strict-state")
    session.observe("hold", "active")
    mutations = {"bool_revision": lambda s: s.update(revision=True),
                 "huge_revision": lambda s: s.update(revision=core.MAX_EVENTS+1),
                 "bool_posterior": lambda s: s.update(posterior=[False,1.]),
                 "nan_posterior": lambda s: s.update(posterior=[float("nan"),1.]),
                 "negative_posterior": lambda s: s.update(posterior=[-.1,1.1]),
                 "wrong_shape": lambda s: s.update(posterior=[1.]),
                 "wrong_clock": lambda s: s.update(internal_time=500.),
                 "positive_evidence": lambda s: s.update(log_evidence=1.),
                 "wrong_generation": lambda s: s.update(generation="wrong"),
                 "wrong_scope": lambda s: s.update(scope="other"),
                 "extra_field": lambda s: s.update(extra=0)}
    for name, mutate in mutations.items():
        snapshot = copy.deepcopy(session.snapshot()); mutate(snapshot)
        try:
            body = {k:v for k,v in snapshot.items() if k != "snapshot_digest"}
            snapshot["snapshot_digest"] = hashlib.sha256(core._canonical(body)).hexdigest()
            core.restore_session(skills["base"], snapshot, "strict-state")
        except (ValueError, TypeError):
            invalid.append(name)
        else:
            raise AssertionError("invalid snapshot accepted: "+name)
    for name, call in (
        ("bool_prior",lambda:core.start_session(skills["base"],True,"x")),
        ("bool_spec",lambda:core.compile_skill(dict(core.default_spec(),duration=[True,.8]))),
        ("bool_cost",lambda:core.edit_cost(skills["base"],[False,.1],"bad")),
        ("bool_horizon",lambda:session.decide(True)),
        ("wrong_physics_rebind",lambda:session.rebind(skills["slow"]))):
        try:call()
        except (ValueError,TypeError):invalid.append(name)
        else:raise AssertionError("invalid request accepted: "+name)
    impossible = core.compile_skill(dict(core.default_spec(),emission=[[1.,0.],[1.,0.]]),generation_id="impossible")
    imp = core.start_session(impossible,.5,"impossible"); before=imp.snapshot()
    try:imp.observe("hold","active")
    except ValueError:invalid.append("impossible_observation")
    else:raise AssertionError("impossible observation accepted")
    assert imp.snapshot()==before
    all_comparisons=[x for rows in comparison.values() for x in rows]
    all_control=[r for c in all_comparisons for r in c["control"]]
    checks=dict(independent_errors=max(errors.values())<TOLERANCE,
                independent_decisions=True, immutable_weights=True, cold_state_replay=True,
                cost_edit_preserves_dynamics=skills["base"].protected_digest==candidate.protected_digest,
                cost_edit_changes_actions=edit_differences>0, rollback_exact=True,
                full_information_not_worse=all(c["utility_gap"]>=-TOLERANCE for c in all_control),
                base_aliasing_proved=any(c["opposite_action_aliases"] for c in comparison["base"]),
                no_torch_or_training="torch" not in sys.modules)
    report=dict(schema="hepta.hcsn.stateful-skill-qualification.v1", checks=checks,
                passed=all(checks.values()), counts=counts, max_absolute_errors=errors,
                cost_edit_changed_actions=edit_differences, immutable_array_checks=frozen_arrays,
                rejected_requests=invalid, comparisons=comparison, elapsed_seconds=time.monotonic()-started,
                protocol_sha256=hashlib.sha256((output/"PROTOCOL.json").read_bytes()).hexdigest(),
                scope="Known two-state laws and explicit recompilations; no dense-stem advantage, unknown-law adaptation or foundation claim",
                exact_filter_baseline="Candidate agrees with independent latent-path summation and Bellman recursion; no advantage claimed over them",
                memoryless_baseline="Latest observation and decision index only; does not include previous actions, clock-derived memory or recurrent state",
                aggregate=dict(min_control_gap=min(c["utility_gap"] for c in all_control),
                               max_control_gap=max(c["utility_gap"] for c in all_control),
                               mean_control_gap=float(np.mean([c["utility_gap"] for c in all_control])),
                               min_prediction_excess=min(c["prediction_excess_brier"] for c in all_comparisons),
                               max_prediction_excess=max(c["prediction_excess_brier"] for c in all_comparisons)))
    (output/"QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="comparisons"},indent=2,allow_nan=False))
    if not report["passed"]:raise AssertionError("stateful skill qualification failed")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    qualify(parser.parse_args().output)
