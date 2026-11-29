"""Represented-head admission and independent old-GEN upper-value verification."""
import copy
from fractions import Fraction
import numpy as np
from cell_data import count
from cell_io import array_hash, bound, save, save_arrays, sync


def completed(work, budget, **counts):
    for name, amount in counts.items():
        work[name] = work.get(name, 0) + amount
    budget()


def rational_pair(pair):
    return Fraction(int(pair["numerator"]), int(pair["denominator"]))


def validate_candidate(base, point, worlds, original, directory, modules,
                       work, budget, method_sha256):
    value_graph, data_contract, exact = modules
    parent = data_contract.head(base)
    point = np.asarray(point, dtype=np.float64)
    if point.shape != (147,) or not np.isfinite(point).all():
        raise ValueError("finite one147-coordinate proposal")
    represented = parent.copy()
    represented[:3] = parent[:3] + point.reshape(3, 49)
    count(work, budget, "represented_parameter_additions", 147)
    raw_pin = save_arrays(directory / "REPRESENTED_CANDIDATE_HEAD.npz", head=represented)
    count(work, budget, "represented_head_archives_written")
    count(work, budget, "exact_radius_checks_attempted")
    radius = data_contract.exact_radius(parent, represented)
    count(work, budget, "exact_radius_checks_completed")
    answer = dict(status="REPRESENTED_RADIUS_REJECTED", radius=radius,
        represented_head=raw_pin, initial_upper_attained_all_graphs=False,
        fixed_support_cell_realized_all_graphs=None, exact_initial_upper_equal_all_graphs=None,
        fixed_support_cell_qualified=False,
        original_generation_quality_gate=False, production_promotions=0)
    if not radius["within_shared_ball"]:
        return answer
    count(work, budget, "model_builder_radius_checks_attempted")
    model, _ = data_contract.model_with_head(base, represented, "Q")
    count(work, budget, "model_builder_radius_checks_completed")
    path = directory / "CANDIDATE.model.json.gz"
    pin = data_contract.save(path, model)
    sync(path)
    bound(path, pin["sha256"])
    restored = data_contract.read(path)
    candidate = data_contract.head(restored)
    if candidate.tobytes() != represented.tobytes() or candidate[3].tobytes() != parent[3].tobytes():
        raise ArithmeticError("actual saved represented head or B49 bytes differ")
    protected = copy.deepcopy(restored)
    protected["network"]["w2"] = base["network"]["w2"]
    protected["network"]["b2"] = base["network"]["b2"]
    if (data_contract.canonical(protected).encode()
            != data_contract.canonical(base).encode()):
        raise ArithmeticError("actual saved nonhead fields changed")
    count(work, budget, "exact_radius_checks_attempted")
    restored_radius = data_contract.exact_radius(parent, candidate)
    count(work, budget, "exact_radius_checks_completed")
    if not restored_radius["within_shared_ball"]:
        raise ArithmeticError("saved F64 head escaped original ball")
    seal = dict(method_sha256=method_sha256, head_sha256=array_hash(candidate),
        parent_head_sha256=array_hash(parent), raw_head=raw_pin,
        model_sha256=pin["sha256"], model_bytes=pin["bytes"],
        original_exact_radius=restored_radius, B49_bytes_preserved=True,
        other_model_fields_preserved=True, validation_started=False)
    save(directory / "CANDIDATE_SEAL.json", seal)
    reports, changes, actions_archive = [], [], {}
    for world in worlds:
        budget()
        index = world["world_index"]
        count(work, budget, "candidate_score_calls_attempted")
        scores, _, _ = value_graph.strict_scores(candidate, world["H"])
        completed(work, budget, candidate_score_calls_completed=1,
            candidate_score_rows_completed=len(scores))
        if (np.ascontiguousarray(scores[:, [0, 4, 5]]).tobytes()
                != np.ascontiguousarray(world["original_scores"][:, [0, 4, 5]]).tobytes()):
            raise ArithmeticError("actual fixed terminal score bytes changed")
        count(work, budget, "candidate_F64_DP_attempts")
        observed, detail = value_graph.evaluate(world["graph"], scores)
        count(work, budget, "candidate_F64_DPs_completed")
        actions = detail["actions"].tolist()
        support_match = all(actions[node] == world["desired"][node]
                            for node in world["target_support"])
        count(work, budget, "exact_value_certificate_attempts")
        certificate = exact.certify(world["graph"], world["desired"], actions)
        completed(work, budget, exact_value_certificates_completed=1,
            independent_exact_policy_DPs_completed=2,
            independent_exact_occupancy_passes_completed=1)
        upper = rational_pair(world["upper_initial"])
        if rational_pair(certificate["old_initial_value"]) != upper:
            raise ArithmeticError("independent fixed-policy value differs from rebuilt UB")
        value_match = rational_pair(certificate["new_initial_value"]) == upper
        if support_match and not value_match:
            raise ArithmeticError("positive-support implication contradicted independent DP")
        change = observed["utility"] - world["old_report"]["utility"]
        changes.append(change)
        row = dict(world_index=index, graph_sha256=world["graph_sha256"],
            candidate_head_sha256=seal["head_sha256"], candidate_score_sha256=array_hash(scores),
            candidate_action_sha256=observed["action_sha256"],
            candidate_action_report_dtype=detail["actions"].dtype.str,
            candidate_action_int8_sha256=array_hash(np.asarray(actions, dtype=np.int8), "i1"),
            target_action_dtype="int8",
            target_action_sha256=array_hash(np.asarray(world["desired"], dtype=np.int8), "i1"),
            support_match=support_match, exact_initial_value_equals_upper=value_match,
            f64_utility_delta=change, f64_parent_utility=world["old_report"]["utility"],
            f64_candidate_utility=observed["utility"], exact=certificate)
        save(directory / ("WORLD_" + str(index) + ".json"), row)
        count(work, budget, "world_certificate_records_written")
        reports.append(row)
        actions_archive[str(index)+"/candidate"] = np.asarray(actions, dtype=np.int8)
        actions_archive[str(index)+"/fixed_target"] = np.asarray(world["desired"], dtype=np.int8)
    if not reports:
        raise ValueError("no qualified old-GEN worlds")
    action_pin = save_arrays(directory / "CANDIDATE_ACTIONS.npz", **actions_archive)
    count(work, budget, "bound_action_archives_written")
    mean, worst = float(np.mean(changes)), min(changes)
    cell_realized = all(r["support_match"] for r in reports)
    value_equal = all(r["exact_initial_value_equals_upper"] for r in reports)
    attained = cell_realized and value_equal
    quality = mean > original["mean_improvement_threshold"] and worst >= -original["maximum_selection_world_loss"]
    answer.update(status="FIXED_B_UPPER_ATTAINED" if attained else "SAVED_HEAD_DOES_NOT_REALIZE_FIXED_CELL",
        initial_upper_attained_all_graphs=value_equal,
        fixed_support_cell_realized_all_graphs=cell_realized,
        exact_initial_upper_equal_all_graphs=value_equal, fixed_support_cell_qualified=attained,
        model_sha256=pin["sha256"],
        head_sha256=seal["head_sha256"], bound_actions=action_pin,
        mean_f64_utility_delta=mean, worst_f64_world_delta=worst,
        original_generation_quality_gate=quality, world_count=len(reports),
        all_state_optimality_claim=False, fresh_generalization_claim=False,
        optimum_scope="Initial values on supplied old graphs within the fixed-B original ball family")
    return answer
