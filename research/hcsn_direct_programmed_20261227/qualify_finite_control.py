"""Independent CPU qualification using matrix exponentials and Bayes trees.

python qualify_finite_control.py --output /absolute/new-directory
Requires Python, NumPy and SciPy. No randomness, fitting, gradients or GPU.
"""
import argparse
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import sys
import tempfile

import numpy as np
import scipy
from scipy.linalg import expm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/hcsn/direct_programmed_stem_20261227"))
import finite_control as fc


def oracle_model(cost=(.02, .35), rho=.1, emission=None):
    return dict(T=np.array([expm(np.array([[-a, a], [hit, -hit]]) * dt)
                            for (a, hit), dt in zip(((.5, .1), (.5, 1.)), (.4, .8))]),
                E=np.array([[.85, .15], [.2, .8]] if emission is None else emission),
                R=np.array([[.02, .35], [0., 1.25]]) - np.array(cost)[:, None],
                g=np.array([math.exp(-rho * dt) for dt in (.4, .8)]))


def branches(model, belief, action):
    predicted = belief @ model["T"][action]
    for observation in range(2):
        joint = predicted * model["E"][:, observation]
        probability = float(sum(joint))
        if probability > 0:
            yield observation, probability, joint / probability


def oracle(model, belief, horizon):
    """Enumerate actions and observations with Bayes, without alpha vectors."""
    if horizon == 0:
        return 0., None, [0., 0.]
    q = []
    for action in range(2):
        future = sum(probability * oracle(model, posterior, horizon-1)[0]
                     for _, probability, posterior in branches(model, belief, action))
        q.append(float(belief @ model["R"][action]) + model["g"][action] * future)
    selected = int(np.argmax(q))
    return float(q[selected]), selected, q


def fixed_tree(model, generation, belief, horizon, row, count_emit=False):
    if horizon == 0:
        return 0.
    _, actions, children = generation.levels[horizon]
    action = int(actions[row])
    immediate = float(action == 1) if count_emit else float(belief @ model["R"][action])
    future = sum(probability * fixed_tree(model, generation, posterior, horizon-1,
                                         int(children[row, observation]), count_emit)
                 for observation, probability, posterior in branches(model, belief, action))
    return immediate + model["g"][action] * future


def require_rejection(call):
    try:
        call()
    except ValueError:
        return True
    raise AssertionError("invalid input was accepted")


def qualify(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError("qualification output must be new")
    base = fc.make_seed()
    cost_edit = fc.edit_generation(base, "cost_edit", cost_delta=(0., .15))
    discount_edit = fc.edit_generation(cost_edit, "discount_edit", discount_rate=.35)
    generations = (base, cost_edit, discount_edit)
    models = (oracle_model(), oracle_model((.02, .5)), oracle_model((.02, .5), .35))
    beliefs = sorted(set(np.linspace(0, 1, 41).tolist() + [.013, .077, .231, .483, .913]))
    errors, action_checks, near_ties = [], 0, []
    transition_error = max(float(np.max(np.abs(g.tensors["transition"] - m["T"])))
                           for g, m in zip(generations, models))
    for generation, model in zip(generations, models):
        for horizon in range(4):
            for ready in beliefs:
                b = np.array([1-ready, ready])
                expected, action, q = oracle(model, b, horizon)
                got = fc.decide(generation, fc.Belief(*b), horizon)
                errors.append(abs(expected - got["expected_utility"]))
                if horizon and abs(q[0] - q[1]) > 2e-12:
                    assert got["action"] == fc.ACTIONS[action]
                    action_checks += 1
                elif horizon:
                    near_ties.append(dict(generation=generation.generation_id, ready=ready,
                                          horizon=horizon, root_action_gap=abs(q[0]-q[1])))
                assert got["effect_authority"] == "none"
    horizon4 = fc.make_seed(4, "horizon4_validation_only")
    assert [len(x[0]) for x in horizon4.levels] == [1, 2, 8, 128, 32768]
    for h, (_, actions, children) in enumerate(horizon4.levels[1:], 1):
        n = len(horizon4.levels[h-1][0])
        triples = {(int(a), int(c[0]), int(c[1])) for a, c in zip(actions, children)}
        assert len(triples) == 2*n*n
        assert all(0 <= a < 2 and 0 <= i < n and 0 <= j < n for a, i, j in triples)
    for ready in beliefs:
        b = np.array([1-ready, ready])
        expected, action, q = oracle(models[0], b, 4)
        got = fc.decide(horizon4, fc.Belief(*b))
        errors.append(abs(expected - got["expected_utility"]))
        if abs(q[0]-q[1]) > 2e-12:
            assert got["action"] == fc.ACTIONS[action]
            action_checks += 1
    tree_error, cost_identity_error = 0., 0.
    for row in range(128):
        for state in range(2):
            b = np.eye(2)[state]
            expected = fixed_tree(models[0], base, b, 3, row)
            tree_error = max(tree_error, abs(expected - base.levels[3][0][row, state]))
            occupancy = fixed_tree(models[0], base, b, 3, row, count_emit=True)
            delta = cost_edit.levels[3][0][row, state] - base.levels[3][0][row, state]
            cost_identity_error = max(cost_identity_error, abs(delta + .15*occupancy))
    assert max(errors + [transition_error, tree_error, cost_identity_error]) < 2e-12
    protected = {key: all(g.tensors[key].tobytes() == base.tensors[key].tobytes()
                          for g in generations) for key in fc.PROTECTED}
    assert all(protected.values())
    assert cost_edit.parent_digest == fc.generation_digest(base)
    assert discount_edit.parent_digest == fc.generation_digest(cost_edit)
    require_rejection(lambda: fc.predict(base, fc.Belief(.5, .5), "unauthorized_action"))
    require_rejection(lambda: fc.value(base, fc.Belief(.7, .7)))
    require_rejection(lambda: fc.update_belief(base, fc.Belief(.5, .5), "hold", "unknown"))
    require_rejection(lambda: fc.make_seed(5))
    require_rejection(lambda: fc.edit_generation(base, "base"))
    require_rejection(lambda: fc.edit_generation(base, "bad", cost_delta=(0., -1.)))
    require_rejection(lambda: fc.edit_generation(base, "bad", discount_rate=-.1))
    impossible = fc.compile_literal_model([[.5, .1], [.5, 1.]], [.4, .8],
                                           [[1., 0.], [1., 0.]], [[.02, .35], [0., 1.25]],
                                           [.02, .35], .1, generation_id="impossible_fixture")
    require_rejection(lambda: fc.update_belief(impossible, fc.Belief(.5, .5), "hold", "active"))
    zero_model = oracle_model(emission=[[1., 0.], [1., 0.]])
    assert abs(fc.value(impossible, fc.Belief(.5, .5)) - oracle(zero_model, np.array([.5, .5]), 3)[0]) < 2e-12
    tie = fc.compile_literal_model([[.5, .1], [.5, 1.]], [.4, .8], [[.85, .15], [.2, .8]],
                                   np.zeros((2, 2)), [0., 0.], .1, generation_id="tie_fixture")
    assert fc.decide(tie, fc.Belief(.5, .5))["policy_index"] == 0
    require_rejection(lambda: fc.compile_literal_model([[.5, .1], [.5, 1.]], [.4, .8],
                       [[.85, .15], [.2, .8]], np.full((2, 2), 1e308), [0., 0.], 0., 4))
    model = models[0]

    @lru_cache(None)
    def memoryless_action(h, observation):
        proxy = np.array([.5, .5])
        if observation is not None:
            proxy *= model["E"][:, observation]
            proxy /= proxy.sum()
        return oracle(model, proxy, h)[1]

    def memoryless_value(b, h, observation):
        if h == 0:
            return 0.
        a = memoryless_action(h, observation)
        future = sum(prob * memoryless_value(post, h-1, o)
                     for o, prob, post in branches(model, b, a))
        return float(b @ model["R"][a]) + model["g"][a] * future

    histories = []
    for history in ((0, 0, 1), (0, 1, 1)):
        b, posterior_error = np.array([.5, .5]), 0.
        for observation in history:
            expected = next(post for o, _, post in branches(model, b, 0) if o == observation)
            got, probability = fc.update_belief(base, fc.Belief(*b), "hold", fc.OBSERVATIONS[observation])
            posterior_error = max(posterior_error, float(np.max(np.abs(expected - got.array()))))
            assert probability > 0
            b = expected
        decision = fc.decide(base, fc.Belief(*b))
        baseline_value = memoryless_value(b, 3, history[-1])
        histories.append(dict(actions=["hold"]*3, observations=[fc.OBSERVATIONS[o] for o in history],
                              posterior_ready=float(b[1]), optimal_action=decision["action"],
                              optimal_value=decision["expected_utility"],
                              memoryless_action=fc.ACTIONS[memoryless_action(3, history[-1])],
                              memoryless_value=baseline_value,
                              utility_gap=decision["expected_utility"]-baseline_value,
                              posterior_error=posterior_error))
    assert histories[0]["optimal_action"] != histories[1]["optimal_action"]
    assert all(x["utility_gap"] >= -2e-12 and x["posterior_error"] < 2e-12 for x in histories)
    assert any(x["utility_gap"] > 1e-3 for x in histories)
    output.mkdir(parents=True)
    manifests = [fc.save_generation(g, output / g.generation_id) for g in generations]
    for generation in generations:
        loaded = fc.load_generation(output / generation.generation_id)
        assert fc.generation_digest(loaded) == fc.generation_digest(generation)
    restored = fc.load_generation(output / "base")
    assert fc.generation_digest(restored) == fc.generation_digest(base)
    assert all(a.tobytes() == fc.numeric_tables(base)[key].tobytes()
               for key, a in fc.numeric_tables(restored).items())
    with tempfile.TemporaryDirectory(prefix="finite_control_loader_") as scratch:
        for defect in ("action_labels", "tree_indices"):
            fixture = Path(scratch) / defect
            shutil.copytree(output / "base", fixture)
            manifest_path = fixture / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            if defect == "action_labels":
                manifest["legal_actions"].reverse()
            else:
                with np.load(fixture / "parameters.npz", allow_pickle=False) as archive:
                    arrays = {key: np.array(archive[key], copy=True) for key in archive.files}
                arrays["children_3"][0, 0] = 8
                np.savez(fixture / "parameters.npz", **arrays)
                manifest["tensors"]["children_3"]["sha256"] = fc.tensor_digest(arrays["children_3"])
                hashes = {key: fc.tensor_digest(a) for key, a in sorted(arrays.items())}
                manifest["numeric_digest"] = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
            manifest_path.write_text(json.dumps(manifest))
            require_rejection(lambda: fc.load_generation(fixture))
    records = dict(schema="hepta.hcsn.finite-control-qualification.v1", all_checks_passed=True,
                   client_date="2026-12-27", python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                   qualification_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   independent_method="SciPy matrix exponential and exhaustive action/observation Bayes recursion",
                   beliefs_per_model=len(beliefs), value_comparisons=len(errors),
                   separated_root_action_comparisons=action_checks, near_tie_records=near_ties,
                   maximum_value_error=max(errors), maximum_transition_expm_error=transition_error,
                   all_128_tree_state_values_max_error=tree_error,
                   analytic_cost_edit_occupancy_max_error=cost_identity_error,
                   policy_counts_h0_to_h4=[1, 2, 8, 128, 32768],
                   protected_tensor_bytes_identical=protected, rollback_all_numeric_bytes_identical=True,
                   all_generation_readback_identical=True, nonfinite_derived_utility_rejected=True,
                   loader_action_label_mismatch_rejected=True, loader_invalid_policy_index_rejected=True,
                   impossible_observation_rejected=True, zero_likelihood_branches_skipped_by_oracle=True,
                   deterministic_exact_tie_policy_index=0, memoryless_history_cases=histories,
                   generations=[dict(generation=m["generation_id"], digest=m["numeric_digest"],
                                     floats=m["float_scalar_count"], integers=m["integer_scalar_count"])
                                for m in manifests],
                   example_plan=fc.plan(base, fc.Belief(.05, .95)),
                   restrictions=dict(effect_authority="none", production_adoption=False,
                                     integrated_into_dense_stem=False, optimizer_steps=0, gpu_calls=0,
                                     advantage_over_exact_finite_model_solver_claim=False,
                                     foundation_or_scaling_claim=False))
    (output / "QUALIFICATION.json").write_text(json.dumps(records, indent=2) + "\n")
    print(json.dumps({key: records[key] for key in ("all_checks_passed", "value_comparisons", "maximum_value_error",
                                                   "maximum_transition_expm_error", "memoryless_history_cases")}, indent=2))
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    qualify(parser.parse_args().output)
