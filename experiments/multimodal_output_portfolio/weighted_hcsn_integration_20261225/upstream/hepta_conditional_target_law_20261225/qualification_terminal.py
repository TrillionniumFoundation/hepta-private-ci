"""Fixed joint-law terminal directions and analytic noncommutativity examples."""
import numpy as np
import conditional_core as core
from conditional_dependencies import driver, kernel, model
from conditional_terminal import terminal, pullback
from conditional_qualification_support import STEPS, check, generic_law, rebind
from target_law import JointTargetLaw, digest_arrays


def local_checks(observed):
    law = generic_law(observed)
    outputs = .4*np.sin(.11*np.arange(len(observed)*42).reshape(len(observed), 42))
    weight = np.array([.2, .5, .3])
    leaf = terminal(outputs, observed, law)
    output_bar, copy_bar, logits_bar, support_bar = pullback(leaf, weight)
    rng = np.random.default_rng(2026122591)
    records = []

    def value(out, x, item):
        return float(-np.sum(weight*terminal(out, x, item).value))

    coordinates = ((0, 0), (0, 4), (1, 6), (2, 8), (0, 10), (1, 19), (2, 30), (2, 41))
    directions = []
    for row, col in coordinates:
        direction = np.zeros_like(outputs)
        direction[row, col] = 1.
        directions.append((f"output_{row}_{col}", direction))
    for j in range(2):
        direction = rng.normal(size=outputs.shape)
        directions.append((f"all_outputs_{j}", direction/np.linalg.norm(direction)))
    for name, direction in directions:
        analytic = np.sum(output_bar*direction)
        for h in STEPS:
            records.append(check(analytic, (value(outputs+h*direction, observed, law)
                -value(outputs-h*direction, observed, law))/(2*h), name, h, 3e-8))
    for j in range(2):
        direction = rng.normal(size=observed.shape)
        direction[:, core.MISSING] = 0.
        direction /= np.linalg.norm(direction)
        for h in STEPS:
            plus, minus = observed+h*direction, observed-h*direction
            central = (value(outputs, plus, rebind(law, plus))-value(outputs, minus, rebind(law, minus)))/(2*h)
            records.append(check(np.sum(copy_bar*direction), central, f"direct_copy_{j}", h, 3e-8))
    log_probability = np.log(law.probabilities)
    for row in range(3):
        for col in range(3):
            direction = np.zeros_like(log_probability)
            direction[row, col] = 1.
            for h in STEPS:
                _, plus = model.log_softmax(log_probability+h*direction)
                _, minus = model.log_softmax(log_probability-h*direction)
                central = (value(outputs, observed, rebind(law, observed, probability=plus))
                    -value(outputs, observed, rebind(law, observed, probability=minus)))/(2*h)
                records.append(check(logits_bar[row, col], central, f"law_logit_{row}_{col}", h, 3e-8))
    visible, missing = np.flatnonzero(core.VISIBLE), np.flatnonzero(core.MISSING)
    image_coordinates = ((0, 0, visible[0]), (0, 2, missing[3]), (1, 0, visible[7]),
                         (1, 1, missing[9]), (2, 1, visible[15]), (2, 2, missing[21]))
    image_directions = []
    for index in image_coordinates:
        direction = np.zeros_like(law.images)
        direction[index] = 1.
        image_directions.append(("support_"+"_".join(map(str, index)), direction))
    for j in range(2):
        direction = rng.normal(size=law.images.shape)
        image_directions.append((f"all_support_{j}", direction/np.linalg.norm(direction)))
    for name, direction in image_directions:
        for h in STEPS:
            plus = rebind(law, observed, images=law.images+h*direction)
            minus = rebind(law, observed, images=law.images-h*direction)
            records.append(check(np.sum(support_bar*direction),
                (value(outputs, observed, plus)-value(outputs, observed, minus))/(2*h), name, h, 3e-8))
    if len(records) != 58 or np.max(np.abs(logits_bar.sum(axis=1))) > 2e-15:
        raise AssertionError("local law-simplex extent or score centering differs")
    wrong, _, _, _ = pullback(leaf, weight, use_prior=True)
    if np.linalg.norm(wrong-output_bar) <= 1e-7:
        raise AssertionError("tilted posterior and prior weighting were not distinguished")
    return {"central_comparisons": 58, "directions": records,
            "prior_instead_of_posterior_output_error_norm": float(np.linalg.norm(wrong-output_bar)),
            "direct_visible_copy_norm": float(np.linalg.norm(copy_bar)),
            "law_logit_cotangent_norm": float(np.linalg.norm(logits_bar))}


def examples():
    observed = np.zeros((1, 64))
    probabilities = np.array([[.6, .2, *([.025]*8)]])
    outputs = np.concatenate((np.log(probabilities), np.full((1, 32), -np.log(3.))), axis=1)
    images = np.zeros((1, 2, 64))
    images[0, 1, core.MISSING] = 1.
    labels = np.array([[0, 1]])
    mass = np.full((1, 2), .5)
    identity = digest_arrays("declared.correlation-example.v1", (labels, images))
    law_a = JointTargetLaw.bind(observed, mass, labels, images, source_id=identity, contract="masked_completion")
    law_b = JointTargetLaw.bind(observed, mass, labels, images[:, ::-1], source_id=identity, contract="masked_completion")
    a, b = terminal(outputs, observed, law_a), terminal(outputs, observed, law_b)
    c = -np.expm1(-2.)
    analytic_difference = .5*(np.exp(-31/16)-np.exp(-23/16))*((1-c*.6)-(1-c*.2))
    actual_difference = np.exp(a.log_moment[0])-np.exp(b.log_moment[0])
    if analytic_difference <= 0 or abs(actual_difference-analytic_difference) > 3e-15 or a.value[0] >= b.value[0]:
        raise AssertionError("identical marginals with different joint dependence were collapsed")
    independent_images = images[:, [0, 1, 0, 1]]
    independent_labels = np.array([[0, 0, 1, 1]])
    law_i = JointTargetLaw.bind(observed, np.full((1, 4), .25), independent_labels,
                                independent_images, source_id=identity, contract="masked_completion")
    independent = terminal(outputs, observed, law_i)
    if abs(np.exp(independent.log_moment[0])-.5*(np.exp(a.log_moment[0])+np.exp(b.log_moment[0]))) > 3e-15:
        raise AssertionError("independent-marginal negative example differs")
    child_values = np.array([[.2, .8]])
    visible_terminal, _, _ = kernel.entropic(np.log(mass), child_values, core.ETA)
    correct = driver.implicit_pair(np.repeat(visible_terminal[:, None], 2, axis=1), np.zeros((1, 8))).value[0]
    per_target = driver.implicit_pair(np.repeat(child_values.ravel()[:, None], 2, axis=1), np.zeros((2, 8))).value
    wrong, _, _ = kernel.entropic(np.log(mass), per_target[None, :], core.ETA)
    if wrong[0]-correct < 1e-5:
        raise AssertionError("declared fixed-driver anticipating-order counterexample disappeared")
    return {"joint_correlation": {"ce_a": float(a.value[0]), "ce_b": float(b.value[0]),
        "independent_ce": float(independent.value[0]), "moment_difference": float(actual_difference),
        "analytic_moment_difference": float(analytic_difference), "same_label_and_image_marginals": True},
        "noncommuting_fixed_driver": {"visible_value": float(correct), "anticipating_value": float(wrong[0]),
            "overstatement": float(wrong[0]-correct), "target_values": [.2, .8], "source_features": [0.]*8}}
