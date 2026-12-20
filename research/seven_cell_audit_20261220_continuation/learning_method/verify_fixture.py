"""Deterministic analytic/functional qualification, never formal study data.

The independent finite-difference oracle implements its own GRU forward, loss,
and Adam equations. It does not call the learner's scoring or gradient helpers.
"""

import argparse
from pathlib import Path
import hashlib
import inspect
import json
import shutil
import traceback

import numpy as np

from learning_core import (Budget, binary_loss_gradient, fit_linear, linear_budget,
                           prepare_batch, two_logit_loss_gradient)
from neural_fit import (arrays, fit_pair, initial_pair, neural_budget, pair_identity,
                        predict, restore)
from hepta_pred1.models import Model


def episodes(task_ids):
    tasks = np.array(task_ids, dtype=np.int64)
    index = np.arange(len(tasks) * 12, dtype=np.float64).reshape(-1, 6, 2)
    numbers = np.sin(index / 7.0) + 0.4 * np.cos(index / 3.0)
    context = np.broadcast_to(np.eye(3)[tasks, None, :], (len(tasks), 6, 3))
    return np.concatenate((numbers, context), axis=2)


def oracle_forward(p, x):
    state = np.zeros((len(x), 6), dtype=np.float64)
    sig = lambda value: np.exp(-np.logaddexp(0.0, -value))
    for instant in range(6):
        value = x[:, instant]
        update = sig(value @ p["Wz"] + state @ p["Uz"] + p["bz"])
        reset = sig(value @ p["Wr"] + state @ p["Ur"] + p["br"])
        proposed = np.tanh(value @ p["Wn"] + (reset * state) @ p["Un"] + p["bn"])
        state = (1.0 - update) * state + update * proposed
    head_input = np.concatenate((state, np.zeros((len(x), 1))), axis=1)
    hidden = np.tanh(head_input @ p["Wh"] + p["bh"])
    return hidden @ p["Wy"] + p["by"]


def oracle_loss(logits, labels, weights):
    signed = (1 - 2 * labels) * (logits[:, 1] - logits[:, 0])
    return float(np.sum(weights * np.logaddexp(0.0, signed)) / np.sum(weights))


def finite_pred_gradient(parent, batch, offset):
    p = {key: value.copy() for key, value in parent.pred.params.items()}
    grads = {key: np.zeros_like(value) for key, value in p.items()}
    for key, value in p.items():
        for index in np.ndindex(value.shape):
            original = value[index]
            step = 1e-6 * max(1.0, abs(original))
            value[index] = original + step
            plus = oracle_loss(oracle_forward(p, batch.episodes) + offset,
                               batch.labels, batch.weights)
            value[index] = original - step
            minus = oracle_loss(oracle_forward(p, batch.episodes) + offset,
                                batch.labels, batch.weights)
            value[index] = original
            grads[key][index] = (plus - minus) / (2 * step)
    return grads


def expected_adam(parent, gradients, clip):
    norm = np.sqrt(sum(float(np.sum(value * value)) for value in gradients.values()))
    scale, clock = min(1.0, clip / max(norm, 1e-12)), parent.pred.steps + 1
    expected = {}
    for key, gradient in gradients.items():
        gradient = gradient * scale
        moment = 0.9 * parent.pred.m[key] + 0.1 * gradient
        velocity = 0.999 * parent.pred.v[key] + 0.001 * gradient**2
        corrected = (moment / (1 - 0.9**clock)) / (np.sqrt(velocity / (1 - 0.999**clock)) + 1e-8)
        expected[key] = (parent.pred.params[key] - 0.01 * corrected, moment, velocity)
    return expected


def qualify_neural_gradient(batch):
    parent = initial_pair(82591)
    parent.mem_weight[:] = np.arange(22).reshape(11, 2) * 0.002
    parent.mem_bias[:] = [-0.03, 0.02]
    parent.pred.steps = 7
    for key in parent.pred.params:
        shape, count = parent.pred.params[key].shape, parent.pred.params[key].size
        parent.pred.m[key][:] = np.linspace(-0.02, 0.03, count).reshape(shape)
        parent.pred.v[key][:] = np.linspace(0.01, 0.04, count).reshape(shape)
    before, results, candidates = pair_identity(parent), {}, {}
    old_m = batch.mem_features @ parent.mem_weight + parent.mem_bias
    old_q = oracle_forward(parent.pred.params, batch.episodes)
    margin = (old_m + old_q)[:, 1] - (old_m + old_q)[:, 0]
    probability = np.exp(-np.logaddexp(0, -margin))
    residual = (probability - batch.labels) * batch.weights / batch.weights.sum()
    derivative = np.column_stack((-residual, residual))
    expected_w = parent.mem_weight - 0.1 * (batch.mem_features.T @ derivative)
    expected_b = parent.mem_bias - 0.1 * derivative.sum(axis=0)
    for mode in ("parallel_joint", "coupled_joint"):
        offset = old_m if mode == "parallel_joint" else batch.mem_features @ expected_w + expected_b
        numerical = finite_pred_gradient(parent, batch, offset)
        _, analytic = parent.pred.loss_and_grads(
            batch.episodes, np.zeros((batch.rows, 1)), np.eye(2, dtype=bool)[batch.labels],
            batch.weights, logit_offset=offset)
        grad_error = max(float(np.max(abs(numerical[key] - analytic[key]))) for key in numerical)
        assert grad_error < 2e-8
        # This small fixture deliberately exercises clipping, without changing
        # the formal preset of clip=5 or using any study outcome to choose it.
        expected = expected_adam(parent, numerical, clip=0.001)
        need = neural_budget(batch.rows, 1, mode)
        child, receipt = fit_pair(parent, batch, 1, mode, Budget(**need), clip=0.001)
        assert np.max(abs(child.mem_weight - expected_w)) < 1e-14
        assert np.max(abs(child.mem_bias - expected_b)) < 1e-14
        max_error = 0.0
        for key, (weight, moment, velocity) in expected.items():
            for actual, target in ((child.pred.params[key], weight),
                                   (child.pred.m[key], moment), (child.pred.v[key], velocity)):
                max_error = max(max_error, float(np.max(abs(actual - target))))
        assert max_error < 2e-9
        assert child.pred.steps == 8 and parent.pred.steps == 7
        assert pair_identity(parent) == before
        event = receipt["iterations"][0]
        assert event["pred_peer_mem_identity"] == event["mem_before" if mode == "parallel_joint" else "mem_after"]
        results[mode] = dict(finite_difference_gradient_max_error=grad_error,
                             independent_Adam_max_error=max_error, parent_unchanged=True,
                             actual_peer_binding=True, costs=receipt["costs"])
        candidates[mode] = child
    difference = max(float(np.max(abs(candidates["parallel_joint"].pred.params[key] -
                                          candidates["coupled_joint"].pred.params[key])))
                     for key in parent.pred.params)
    assert difference > 1e-10
    results["updated_peer_changes_actual_parameters"] = difference
    return parent, results


def qualify_core(batch):
    beta = np.linspace(-0.2, 0.2, 26)
    need = linear_budget(batch.rows, 16)
    child, receipt = fit_linear(beta, batch, 16, Budget(**need))
    assert np.array_equal(beta, np.linspace(-0.2, 0.2, 26))
    a = batch.weights / batch.weights.sum()
    x = batch.linear_features
    eigen_bound = np.linalg.eigvalsh(0.25 * x.T @ (a[:, None] * x) + 0.1 * np.eye(26))[-1]
    assert eigen_bound <= receipt["smoothness_bound"] + 1e-12
    objectives = [row["objective"] for row in receipt["iterations"]] + [receipt["final"]["objective"]]
    cert = np.diff(objectives) + 0.5 * receipt["learning_rate"] * np.array([
        row["gradient_squared"] for row in receipt["iterations"]])
    assert cert.max() <= 1e-12
    one, one_receipt = fit_linear(beta, batch, 1, Budget(**linear_budget(batch.rows, 1)))
    observed_gradient = (beta - one) / one_receipt["learning_rate"]
    def objective(value):
        z = np.column_stack((np.zeros(batch.rows), x @ value))
        return oracle_loss(z, batch.labels, a) + 0.05 * np.sum(value**2)
    numerical = np.zeros(26)
    for i in range(26):
        plus, minus = beta.copy(), beta.copy()
        plus[i] += 1e-6
        minus[i] -= 1e-6
        numerical[i] = (objective(plus) - objective(minus)) / 2e-6
    assert np.max(abs(numerical - observed_gradient)) < 2e-9
    logits = np.column_stack((-0.5 * (x @ beta), 0.5 * (x @ beta)))
    _, g_two = two_logit_loss_gradient(logits, batch.labels, a)
    _, g_margin = binary_loss_gradient(x @ beta, batch.labels, a)
    w_two = np.column_stack((-0.5 * beta, 0.5 * beta)) - 0.1 * x.T @ g_two
    w_margin = beta - 0.2 * x.T @ g_margin
    assert np.max(abs(w_two[:, 1] - w_two[:, 0] - w_margin)) < 1e-14
    mem_indices = np.array([0, 1, 2, 13, 14, 15])
    pred_indices = np.array([i for i in range(26) if i not in mem_indices])
    combined = x[:, mem_indices] @ beta[mem_indices] + x[:, pred_indices] @ beta[pred_indices]
    combined_residual = (np.exp(-np.logaddexp(0.0, -combined)) - batch.labels) * a
    split = beta.copy()
    for index in (mem_indices, pred_indices):
        block_gradient = x[:, index].T @ combined_residual + 0.1 * beta[index]
        split[index] -= one_receipt["learning_rate"] * block_gradient
    assert np.max(abs(split - one)) < 1e-14
    return dict(linear_finite_difference_max_error=float(np.max(abs(numerical - observed_gradient))),
                trace_bound=receipt["smoothness_bound"], spectral_bound=float(eigen_bound),
                descent_certificate_max=float(cert.max()), margin_factor_two_verified=True,
                partitioned_Jacobi_equals_monolithic=True)


def analytic_examples(batch):
    true_probability = 0.8
    odds_log = np.log(true_probability / (1 - true_probability))
    expected = lambda margin: float(true_probability * np.logaddexp(0, -margin)
                                   + (1 - true_probability) * np.logaddexp(0, margin))
    calibrated, duplicated = expected(odds_log), expected(2 * odds_log)
    assert duplicated > calibrated
    pooled_probability = (64 * 0.2 + 24 * 0.8) / 88
    macro_risk = lambda probability: float(-0.5 * np.log(probability) - 0.5 * np.log1p(-probability))
    assert macro_risk(pooled_probability) > macro_risk(0.5)
    coefficients = np.zeros(26)
    axes = (np.array([1.0, 0.0]), np.array([0.0, 1.0]))
    histories = (np.array([0.6, 0.8]), np.array([-0.8, 0.6]))
    target = np.zeros(batch.rows)
    for task in (0, 1):
        coefficients[13 * task + 1:13 * task + 3] = 1.2 * axes[task]
        for step in range(1, 6):
            start = 13 * task + 1 + 2 * step
            coefficients[start:start + 2] = 1.2 * (-1)**(step - 1) * histories[task] / np.sqrt(5)
        selected = batch.tasks == task
        numbers = batch.episodes[selected, :, :2]
        history = (numbers[:, 1:] * np.array([1, -1, 1, -1, 1])[None, :, None]).sum(axis=1) / np.sqrt(5)
        target[selected] = 1.2 * (numbers[:, 0] @ axes[task] + history @ histories[task])
    error = float(np.max(abs(batch.linear_features @ coefficients - target)))
    assert error < 2e-15
    return dict(duplicate_experts=dict(optimal_risk=calibrated, summed_risk=duplicated,
                                       exact_repair_alpha=0.5, scope="analytic counterexample, not study attribution"),
                shared_intercept=dict(pooled_optimum=pooled_probability, macro_optimum=0.5,
                                      pooled_macro_risk=macro_risk(pooled_probability),
                                      optimal_macro_risk=macro_risk(0.5),
                                      caveat="unregularized independent task blocks need not change their optima"),
                public_linear_teacher_representation_max_error=error,
                teacher_parameters_used_for_formal_learning=False)


def qualify_contracts(parent, batch):
    missing = prepare_batch(batch.episodes, np.full(batch.rows, -999, dtype=np.int64),
                            {0: 0.5, 1: 0.5}, np.zeros(batch.rows, dtype=bool))
    child, result = fit_pair(parent, missing, 3, "coupled_joint", Budget(0, 0))
    assert pair_identity(parent) == pair_identity(child) and result["costs"] == {}
    linear = np.arange(26, dtype=np.float64)
    got, result = fit_linear(linear, missing, 3, Budget(0, 0))
    assert np.array_equal(got, linear) and result["costs"] == {}
    rejected = 0
    before = pair_identity(parent)
    exact = neural_budget(batch.rows, 2, "coupled_joint")
    for budget in (Budget(exact["gradient_loss_rows"] - 1, exact["dense_mac"]),
                   Budget(exact["gradient_loss_rows"], exact["dense_mac"] - 1)):
        try:
            fit_pair(parent, batch, 2, "coupled_joint", budget)
        except ValueError:
            rejected += 1
    assert rejected == 2 and pair_identity(parent) == before
    try:
        prepare_batch(batch.episodes, batch.labels, {0: 0.5, 1: 0.5}, batch.tasks == 0)
    except ValueError:
        rejected += 1
    assert rejected == 3
    for task in (0, 1):
        assert abs(batch.weights[batch.tasks == task].sum() - 0.5) < 1e-15
    return dict(zero_supervision_identical_parameters_and_Adam=True,
                whole_candidate_budget_rejections=2, missing_task_rejected=True,
                equal_task_mass=True)


def qualify_full_preset(output):
    x = episodes([0] * 64 + [1] * 24)
    y = (np.arange(88) % 3 == 1).astype(np.int64)
    warm = prepare_batch(x[:64], y[:64], {0: 1.0})
    replay = prepare_batch(x, y, {0: 0.5, 1: 0.5})
    np.savez(output / "SYNTHETIC_INPUTS.npz", episodes=x, labels=y)
    source, warm_receipt = fit_pair(initial_pair(82592), warm, 64, "parallel_joint",
                                    Budget(**neural_budget(64, 64, "parallel_joint")))
    ordinary_source, linear_warm = fit_linear(np.zeros(26), warm, 128,
                                              Budget(**linear_budget(64, 128)))
    _, linear_new = fit_linear(ordinary_source, replay, 256,
                               Budget(**linear_budget(88, 256)))
    source_id, result = pair_identity(source), {}
    for mode in ("parallel_joint", "coupled_joint"):
        child, receipt = fit_pair(source, replay, 128, mode,
                                  Budget(**neural_budget(88, 128, mode)))
        assert pair_identity(source) == source_id and source.pred.steps == 64
        assert child.pred.steps == 192
        path = output / (mode + ".npz")
        np.savez(path, **arrays(child))
        with np.load(path, allow_pickle=False) as stored:
            restored = restore(dict(stored), child.pred.config)
        assert pair_identity(restored) == pair_identity(child)
        assert np.array_equal(predict(restored, x, replay.mem_features),
                              predict(child, x, replay.mem_features))
        result[mode + "_new"] = receipt["costs"]
    result.update(shared_neural_warmup=warm_receipt["costs"],
                  ordinary_warmup=linear_warm["costs"], ordinary_new=linear_new["costs"])
    protocol = json.loads(Path(__file__).with_name("protocol.json").read_text())
    for name, expected in protocol["budget"]["expected_executed_dense_mac"].items():
        assert result[name]["dense_mac"] == expected
    assert sum(value["dense_mac"] for value in result.values()) == protocol["budget"]["total_training_dense_mac_per_case_with_shared_source_once"]
    return dict(costs=result, parent_source_unchanged=True, complete_checkpoint_restore=True,
                scope="deterministic functional fixture only, no benchmark quality claim")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source_dir = args.output / "SOURCE"
    source_dir.mkdir()
    sources = [Path(__file__), Path(__file__).with_name("learning_core.py"),
               Path(__file__).with_name("neural_fit.py"), Path(__file__).with_name("protocol.json"),
               Path(inspect.getfile(Model))]
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    for p in sources:
        shutil.copyfile(p, source_dir / p.name)
    try:
        small = prepare_batch(episodes([0] * 5 + [1] * 3),
                              np.array([0, 1, 1, 0, 1, 1, 0, 0]), {0: 0.5, 1: 0.5})
        parent, neural = qualify_neural_gradient(small)
        result = dict(status="PASS", formal_study_data_generated=False, sources=hashes,
                      neural=neural, core=qualify_core(small),
                      analytic_examples=analytic_examples(small),
                      contracts=qualify_contracts(parent, small),
                      full_preset=qualify_full_preset(args.output))
        assert hashes == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
        (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        print(json.dumps(dict(status=result["status"], output=str(args.output))))
    except Exception as error:
        (args.output / "FAILURE.json").write_text(json.dumps(
            dict(error=repr(error), traceback=traceback.format_exc(), sources=hashes), indent=2) + "\n")
        raise


if __name__ == "__main__":
    main()
