"""Direct quadratic task edits, with calibration separated from held-out data."""
import hashlib
import json

import numpy as np

from ...parameter_field.mergeable_readout import leaf, merge, objective
from ...parameter_field.summary_transport import ridge_recover, transport
from .model import frozen_field, field_hash, score


PROTECTION_WEIGHTS = (0., 1., 16., 256.)
RIDGE_PER_EDIT_ROW = .01
MAX_PROTECTED_DROP = .02
MIN_EDIT_GAIN = .05
MAX_STORED_SCORE_COEFFICIENT_ERROR = 1e-3


def fit_candidates(design, labels, kinds, row_ids, prior, representation):
    """Use training rows only; return all four predetermined direct solutions."""
    if np.iscomplexobj(design) or np.iscomplexobj(labels):
        raise ValueError("Real training design and labels required before conversion")
    h, y = np.asarray(design, dtype=np.float64), np.asarray(labels, dtype=np.float64)
    kinds, row_ids = np.asarray(kinds), np.asarray(row_ids, dtype=np.int64)
    if h.ndim != 2 or h.shape[1] != 24 or y.shape != (len(h),) or not np.isfinite(h).all():
        raise ValueError("Invalid fixed training matrix")
    if len(set(map(int, row_ids))) != len(h) or not np.isin(y, (-1., 1.)).all():
        raise ValueError("Distinct row IDs and binary training labels required")
    edit = kinds == "static"
    if not edit.any() or not (~edit).any():
        raise ValueError("Both edit and protection training rows required")
    before = frozen_field(prior).astype(np.float64)
    target = h @ before.T
    target[edit] = np.column_stack((-.5 * y[edit], .5 * y[edit]))
    rms = np.sqrt(np.maximum(np.mean(h * h, axis=0), 1e-12))
    transform = np.diag(1 / rms)
    normalized_prior = before * rms
    coordinate = hashlib.sha256(h.tobytes() + rms.tobytes() + representation.encode()).hexdigest()
    fields, diagnostics = {"prior": frozen_field(before)}, {}
    for alpha in PROTECTION_WEIGHTS:
        name = "p" + str(int(alpha))
        weights = np.where(edit, 1., alpha)
        root = np.sqrt(weights)
        a, d = h * root[:, None], target * root[:, None]
        old_id = coordinate + ":raw:" + name
        try:
            left = leaf(a[edit], d[edit], row_ids[edit], old_id)
            right = leaf(a[~edit], d[~edit], row_ids[~edit], old_id)
            summary, relation = transport(merge(left, right), transform,
                                          source_coordinate_id=old_id,
                                          target_coordinate_id=old_id + ":training-rms")
            normalized, solve = ridge_recover(summary, RIDGE_PER_EDIT_ROW * int(edit.sum()),
                                              prior=normalized_prior)
            raw = normalized / rms
            stored = frozen_field(raw)
            delta = ((stored[1].astype(np.float64) - stored[0].astype(np.float64))
                     - (raw[1] - raw[0]))
            coefficient_error = float(np.sum(abs(delta)) * (1 + 1e-11))
            direct_fit = float(np.sum((a @ raw.T - d) ** 2))
            compressed_fit = objective(summary, normalized)
            objective_error = abs(direct_fit - compressed_fit)
            accepted = coefficient_error <= MAX_STORED_SCORE_COEFFICIENT_ERROR
            diagnostics[name] = dict(status="fitted" if accepted else "rejected_storage_budget",
                protection_weight=alpha, ridge=solve["ridge"], numerical=solve, transport=relation,
                direct_fit_objective=direct_fit, compressed_fit_objective=compressed_fit,
                objective_identity_abs_error=objective_error,
                score_coefficient_rounding_bound=coefficient_error,
                rounding_scope="Stored coefficients with real dot products and |raw feature|<=1+1e-11; not a whole IEEE execution enclosure.",
                maximum_training_score_rounding_error=float(np.max(abs(score(stored, h) - score(raw, h)))),
                stored_field_sha256=field_hash(stored),
                raw_readout_update_frobenius=float(np.linalg.norm(stored.astype(float) - before)))
            if accepted:
                fields[name] = stored
        except (ValueError, np.linalg.LinAlgError, FloatingPointError) as error:
            diagnostics[name] = dict(status="rejected_numeric", protection_weight=alpha, error=str(error))
    return fields, dict(representation=representation, training_rows=len(h),
                        edit_rows=int(edit.sum()), protected_rows=int((~edit).sum()),
                        rms=rms.tolist(), candidates=diagnostics,
                        gradients_used=False, iterative_optimizer_steps=0,
                        retained_row_identity_count=len(h))


def select_candidate(fields, calibration, prior_scores):
    """One fixed calibration rule; no held-out values are accepted here."""
    evaluations = {}
    eligible = []
    labels = np.asarray(calibration["labels"])
    kinds = np.asarray(calibration["kinds"])
    prior_prediction = np.where(np.asarray(prior_scores) > 0, 1, -1)
    for name, field in fields.items():
        if name == "prior":
            continue
        prediction = np.where(score(field, calibration["design"]) > 0, 1, -1)
        changes = {}
        for family in ("static", "markov", "forced"):
            mask = kinds == family
            changes[family] = float(np.mean(prediction[mask] == labels[mask])
                                    - np.mean(prior_prediction[mask] == labels[mask]))
        valid = (changes["static"] >= MIN_EDIT_GAIN
                 and min(changes["markov"], changes["forced"]) >= -MAX_PROTECTED_DROP)
        evaluations[name] = dict(accuracy_changes=changes, eligible=valid)
        if valid:
            # Maximize edit gain, then worst protected change, then protection weight.
            eligible.append((changes["static"], min(changes["markov"], changes["forced"]),
                             float(name[1:]), name))
    selected = max(eligible)[-1] if eligible else "prior"
    return dict(selected=selected,
                status="candidate_frozen_before_holdout" if eligible else "no_candidate_met_calibration_budget",
                candidates=evaluations, selected_field_sha256=field_hash(fields[selected]),
                fixed_order="descending static gain; descending worst protected change; descending alpha",
                heldout_used_for_selection=False)


def exact_stored_rank_witness(matrix):
    """Full rank modulo a fixed prime certifies full rank of stored dyadic rows.

    This is only linear algebra on a finite panel. It is not a rank certificate
    for an unrounded state map or for an unknown population of histories.
    """
    if np.iscomplexobj(matrix):
        raise ValueError("Real stored rows required before conversion")
    h = np.asarray(matrix, dtype=np.float64)
    modulus = 2147483647
    rows = []
    for row in h:
        reduced = []
        for value in row:
            numerator, denominator = float(value).as_integer_ratio()
            reduced.append((numerator % modulus) * pow(denominator % modulus, modulus - 2, modulus) % modulus)
        rows.append(reduced)
    original = list(range(len(rows)))
    rank, pivots = 0, []
    for column in range(h.shape[1]):
        found = next((i for i in range(rank, len(rows)) if rows[i][column]), None)
        if found is None:
            continue
        rows[rank], rows[found] = rows[found], rows[rank]
        original[rank], original[found] = original[found], original[rank]
        inverse = pow(rows[rank][column], modulus - 2, modulus)
        rows[rank] = [(entry * inverse) % modulus for entry in rows[rank]]
        for i in range(rank + 1, len(rows)):
            coefficient = rows[i][column]
            if coefficient:
                rows[i] = [(a - coefficient * b) % modulus for a, b in zip(rows[i], rows[rank])]
        pivots.append(original[rank])
        rank += 1
        if rank == h.shape[1]:
            break
    return dict(modulus=modulus, rank_lower_bound=rank, original_pivot_rows=pivots,
                full_column_rank_certified_for_stored_rows=rank == h.shape[1])


def retention_geometry(design, kinds):
    if np.iscomplexobj(design):
        raise ValueError("Real protected design required before decomposition")
    protected = np.asarray(design)[np.asarray(kinds) != "static"]
    rms = np.sqrt(np.maximum(np.mean(protected * protected, axis=0), 1e-12))
    singular = np.linalg.svd(protected / rms, compute_uv=False)
    numerical_rank = int(np.sum(singular > 1e-10 * singular[0]))
    witness = exact_stored_rank_witness(protected)
    return dict(protected_rows=len(protected), features=24,
                singular_values_in_protected_rms_coordinates=singular.tolist(),
                numerical_rank_rtol=1e-10, numerical_rank=numerical_rank,
                numerical_nullity=24 - numerical_rank, exact_stored_witness=witness,
                exact_nonzero_score_edit_impossible_on_this_protected_panel=witness[
                    "full_column_rank_certified_for_stored_rows"],
                claim="For exact real dot products on these stored rows, H_protected delta=0 and full column rank force delta=0. Numerical rank truncation is not an exact nullspace proof.")


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
