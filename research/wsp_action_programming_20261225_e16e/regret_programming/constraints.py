from collections import Counter
from fractions import Fraction
import numpy as np


def occupancy(edges, selected):
    teacher_mass = [Fraction()] * len(edges)
    upper_mass = [Fraction()] * len(edges)
    teacher_mass[0] = upper_mass[0] = Fraction(1)
    for position, choices in enumerate(edges):
        upper_mass[position] = min(Fraction(1), upper_mass[position])
        for action in (1, 2, 3):
            if choices[action] is None:
                continue
            for probability, child, _ in choices[action]:
                assert child > position and 0 <= probability <= 1
                upper_mass[child] += upper_mass[position] * probability
                if selected[position] == action:
                    teacher_mass[child] += teacher_mass[position] * probability
        assert 0 <= teacher_mass[position] <= upper_mass[position] <= 1
    return teacher_mass, upper_mass


def upward(value):
    converted = float(value)
    if Fraction(converted) < value:
        converted = float(np.nextafter(converted, np.inf))
    assert np.isfinite(converted) and Fraction(converted) >= value
    return converted


def compile_constraints(cases, reference, protocol):
    scopes = protocol["scopes"]
    margin, world_weight = Fraction(protocol["margin"]), Fraction(protocol["world_weight"])
    rows = {scope: [] for scope in scopes}
    targets = {scope: [] for scope in scopes}
    weights = {scope: [] for scope in scopes}
    constants = {scope: Fraction() for scope in scopes}
    counts = Counter()
    teacher_root_sum = Fraction()
    for case_number, case in enumerate(cases):
        augmented = dict(case["augmented"], edges=case["edges"])
        actions, teacher_targets, root_value = reference["risk"].teacher(
            case["law"], case["posterior_physical"], augmented, reference["eta"], counts)
        entry = reference["preparation"]["cases"][case_number]["case"]
        original = reference["storage"].load(reference["prepared_root"] / entry["file"], entry)
        assert actions == bytes.fromhex(original["teacher_actions_hex"])
        teacher_root_sum += world_weight * root_value
        teacher_mass, upper_mass = occupancy(case["edges"], actions)
        for position, desired in enumerate(actions):
            scale, shift, _ = reference["risk"].terms(case["fees"][position], reference["eta"])
            probability = case["posterior"][position]
            exact_scores = [Fraction(), *teacher_targets[position], -(2 * probability - 1) - shift, (2 * probability - 1) - shift]
            for competitor, legal in enumerate(case["masks"][position]):
                if not legal or competitor == desired:
                    continue
                regret = scale * (exact_scores[desired] - exact_scores[competitor])
                assert regret >= 0
                counts["legal_teacher_pairs"] += 1
                if regret == 0:
                    counts["exact_zero_regret_pairs"] += 1
                    continue
                coefficient = np.zeros((3, 53), dtype=np.float64)
                if desired in (1, 2, 3):
                    coefficient[desired - 1] += case["features"][position]
                if competitor in (1, 2, 3):
                    coefficient[competitor - 1] -= case["features"][position]
                target = margin + Fraction(float(case["scores"][position, competitor])) - Fraction(float(case["scores"][position, desired]))
                adjustable = bool(np.any(coefficient))
                for scope, mass in zip(scopes, (teacher_mass[position], upper_mass[position]), strict=True):
                    if not mass:
                        continue
                    weight = world_weight * mass * regret / margin ** 2
                    if adjustable:
                        rows[scope].append(coefficient.ravel())
                        targets[scope].append(upward(target))
                        weights[scope].append(upward(weight))
                        counts[scope + "_adjustable_pairs"] += 1
                    else:
                        constants[scope] += weight * max(target, Fraction()) ** 2
                        counts[scope + "_fixed_pairs"] += 1
        if (case_number + 1) % 32 == 0:
            print({"phase": "regret_constraints", "worlds": case_number + 1}, flush=True)
    arrays = {}
    for scope in scopes:
        arrays[scope + "_matrix"] = np.asarray(rows[scope], dtype="<f8")
        arrays[scope + "_rhs"] = np.asarray(targets[scope], dtype="<f8")
        arrays[scope + "_weights"] = np.asarray(weights[scope], dtype="<f8")
        assert arrays[scope + "_matrix"].shape == (len(targets[scope]), 159)
        assert np.all(arrays[scope + "_weights"] > 0)
    return arrays, {"counts": dict(counts), "fixed_constant": {key: reference["summary"].scalar(value) for key, value in constants.items()},
                    "teacher_F_eta": reference["summary"].scalar(teacher_root_sum - reference["eta"] / 4),
                    "global_regret_bound_scope": "Exact declared real-affine formula before numerical solver evaluation",
                    "teacher_occupancy_is_global_bound": False, "universal_occupancy_is_global_bound": True}
