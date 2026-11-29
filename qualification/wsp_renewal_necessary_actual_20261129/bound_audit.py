"""Original necessary-row filter with an obligatory pre-filter original-fraction gate.

Reconstruction is imported byte-for-byte from the prior pure component.
The classification/filter body is mechanically retained; no optimizer is added.
"""
import numpy as np
import minimum_hit as hit
import safe_q
from exact_dag_certificate import pair
from necessary_dual import reconstruct, array_digest, digest


def encode_proof(proof):
    return {k: pair(v) if hasattr(v, "denominator") and not isinstance(v, bool) else v
            for k, v in proof.items()}


def audit(worlds, parent_q, multipliers, expected_binding, work, budget=lambda: None,
          *, expected_original):
    data = reconstruct(worlds, parent_q, multipliers, work, budget)
    profiles, matrix, outer, identities, lam, support, binding = data
    if binding != expected_binding:
        raise ValueError("original inputs/source/rows/multipliers binding differs")
    original_work, filtered_work = {}, {}
    work["original_exact_dual"] = original_work
    original = safe_q.exact_dual(matrix, outer, lam, parent_q, original_work, budget)
    hit.count(work, budget, "original_fraction_identity_checks_attempted")
    if encode_proof(original) != expected_original:
        raise ValueError("original exact full dual/radius differs before filtering")
    hit.count(work, budget, "original_fraction_identity_checks_completed")
    by_id = {w["world_index"]: p for w, p in zip(worlds, profiles)}
    retained, nodes, kept = np.zeros_like(lam), {}, []
    for raw_index in support:
        index = int(raw_index); row = identities[index]
        key = row["world_index"], row["node"]
        profile = by_id[key[0]]
        if key not in nodes:
            best = profile["optimal_actions"][key[1]]
            unique = len(best) == 1 and best[0] == row["winner"]
            mass = hit.minimum_hit(profile, key[1], work, budget) if unique else None
            nodes[key] = dict(world_index=key[0], node=key[1], unique_optimal_action=unique,
                minimum_hitting_mass=None if mass is None else pair(mass),
                action_necessary=unique and mass > 0)
        hit.count(work, budget, "original_nonzero_rows_classified")
        if nodes[key]["action_necessary"]:
            retained[index] = lam[index]
            kept.append(index)
    work["filtered_exact_dual"] = filtered_work
    filtered = safe_q.exact_dual(matrix, outer, retained, parent_q, filtered_work, budget)
    kept_set = set(kept)
    scope = "JOINT_ALL_GRAPH_UPPER_EXCLUDED" if filtered["recorded_constraint_ball_excluded"] else "NO_UPGRADE"
    return dict(status=scope, binding=binding, original=encode_proof(original), filtered=encode_proof(filtered),
        retained_rows=kept, discarded_rows=[int(i) for i in support if int(i) not in kept_set],
        retained_multiplier_sha256=array_digest(retained), classified_nodes=list(nodes.values()),
        original_radius_unchanged=True, outer_enclosure_unchanged=True,
        lower_bound_monotonicity_assumed=False, source_authenticated=False,
        numerical_premises_authenticated=False, actual_head_validated=False,
        fresh_generalization_claim=False, numerical_optimizer_calls=0, model_forwards=0,
        candidates=0, production_promotions=0)
