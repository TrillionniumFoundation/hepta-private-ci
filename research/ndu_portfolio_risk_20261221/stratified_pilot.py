import json
import time

import numpy as np
import torch

from followup_pilot import checked_step, finite_parameters, save_state
from model import JointLowCost, ROUTES, WIDTHS
from stratified_objective import estimator_variances, loss_from_selection, partition_bounds, stratified_draws
from torch_objective import conditional_utility, terminal_law
from train_pilot import evaluate, parameter_digest
from verify_pilot import tensors


def initial_gradient_diagnostic(model, data):
    inputs, targets, labels = (data[name][:32] for name in ("x", "target", "label"))
    tree = model.tree(inputs)
    actions = model.action_probabilities(tree)
    mass = model.terminal_mass(tree, actions)
    reward = model.flat_rewards(tree, targets, labels) - 5e-6 * model.costs
    exact = conditional_utility(mass, reward, 5)
    root_stop, text_stop, image_stop = (probabilities[..., 0] for probabilities in actions)
    parts = (1 - root_stop, -root_stop[..., None] + 1 - text_stop,
             -root_stop[..., None] - text_stop, -root_stop + 1 - image_stop,
             (-root_stop - image_stop)[..., None].expand(-1, -1, 10))
    score = torch.cat([part.reshape(len(inputs), -1) for part in parts], -1)
    contribution = -(-5 * (reward - exact.detach()[:, None])).expm1() * score / 5
    analytic = (mass * contribution).sum(-1).mean()
    autodiff = torch.autograd.grad(exact.mean(), model.beta)[0][0]
    error = abs(float(analytic.detach() - autodiff.detach()))
    score_error = float((mass * score).sum(-1).detach().abs().max())
    if error > 1e-10 or score_error > 1e-10:
        raise ValueError("The shared STOP-bias score identity failed")
    iid, stratified = estimator_variances(mass.detach(), contribution.detach(), WIDTHS)
    batch_iid = float(iid.sum() / len(inputs) ** 2)
    batch_stratified = float(stratified.sum() / len(inputs) ** 2)
    return dict(inputs=32, parameter="beta[0], shared STOP logit bias at all decision nodes",
        oracle_critic=True, exact_population_gradient=float(autodiff), analytic_gradient_error=error,
        expected_score_max_absolute_error=score_error, independent_draws_per_input=5,
        iid_batch_mean_gradient_variance=batch_iid, stratified_batch_mean_gradient_variance=batch_stratified,
        stratified_to_iid_variance_ratio=batch_stratified / batch_iid,
        inputs_with_lower_stratified_variance=int((stratified < iid).sum()),
        family_probability_mean=[float(part.sum(-1).mean()) for part in mass.detach().split(WIDTHS, -1)],
        full_model_covariance_measured=False, exact_finite_law_calculation=True)


def run(data, generator_arrays, actor_arrays, output):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = tensors(data, torch.device("cpu"))
    output.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.ndu.stratified-oce-pilot.v1", completed=False, device="cpu", torch=torch.__version__,
        initialization="same retained 1103_joint initial weights as v2", training_inputs=len(data["x"]),
        batch_seeds=[4103, 5207, 6301], arms=["oracle_iid5_zero", "oracle_family5_zero"],
        batch_size=32, model_steps_per_fit=60, selected_draws=5, learned_critic=False,
        family_names=list(ROUTES), family_sizes=list(WIDTHS), evaluation="same training subset only",
        full_graph_enumerated=True, speedup_claim=False, within_family_baseline=False,
        adaptive_followup_after_observing_previous_results=True, fits=[])
    started = time.monotonic()
    bounds = partition_bounds(WIDTHS, 320)
    with (output / "updates.jsonl").open("x") as journal:
        for seed in result["batch_seeds"]:
            batches = np.random.default_rng(seed).integers(0, len(data["x"]), size=(60, 32))
            for arm in result["arms"]:
                torch.manual_seed(seed)
                model = JointLowCost(generator_arrays, actor_arrays)
                model.set_arm("joint")
                if not result["fits"]:
                    result["initial_gradient_diagnostic"] = initial_gradient_diagnostic(model, data)
                initial_parameters = {name: value.detach().clone() for name, value in model.named_parameters()}
                fit_started = time.monotonic()
                fit = dict(seed=seed, arm=arm, before_digest=parameter_digest(model),
                    initial=evaluate(model, data, None), model_updates=0, critic_only_updates=0)
                groups = [dict(params=list(model.theta.values()), lr=1e-4),
                          dict(params=[model.alpha, model.beta], lr=3e-4)]
                optimizer = torch.optim.Adam(groups, foreach=False, fused=False)
                active = finite_parameters(groups)
                sampling = torch.Generator().manual_seed(seed + 10000)
                family_counts = [0] * len(WIDTHS)
                for step, indices in enumerate(batches, 1):
                    positions = torch.from_numpy(indices)
                    inputs, targets, labels = (data[name][positions] for name in ("x", "target", "label"))
                    optimizer.zero_grad(set_to_none=True)
                    mass, reward, _ = terminal_law(model, inputs, targets, labels)
                    estimate = conditional_utility(mass, reward, 5).detach()
                    if arm == "oracle_family5_zero":
                        selected, weights = stratified_draws(mass, WIDTHS, sampling)
                    else:
                        selected = torch.multinomial(mass.detach(), 5, replacement=True, generator=sampling)
                        weights = torch.full_like(selected, 0.2, dtype=mass.dtype)
                    loss, _ = loss_from_selection(mass, reward, estimate, 5, selected, weights)
                    checked_step(loss, optimizer, active)
                    counts = [int(((selected >= start) & (selected < end)).sum()) for start, end in bounds]
                    family_counts = [total + count for total, count in zip(family_counts, counts)]
                    fit["model_updates"] = step
                    journal.write(json.dumps(dict(seed=seed, arm=arm, step=step,
                        surrogate_loss=float(loss.detach()), selected_family_counts=counts)) + "\n")
                    journal.flush()
                fit.update(after_digest=parameter_digest(model), final=evaluate(model, data, None),
                    selected_family_counts=family_counts, selected_paths=sum(family_counts),
                    training_full_graph_input_evaluations=60 * 32,
                    diagnostic_full_graph_input_evaluations=4 * len(data["x"]),
                    model_parameter_delta_l2={name: float((value.detach() - initial_parameters[name]).norm())
                                              for name, value in model.named_parameters()},
                    **save_state(output, f"{seed}_{arm}", model, None, optimizer, sampling))
                fit["seconds"] = time.monotonic() - fit_started
                result["fits"].append(fit)
                print(json.dumps(fit), flush=True)
                (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    result.update(completed=True, elapsed_seconds=time.monotonic() - started,
        completed_model_updates=sum(fit["model_updates"] for fit in result["fits"]),
        completed_critic_only_updates=0, gradient_diagnostic_extra_full_graph_inputs=32)
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
