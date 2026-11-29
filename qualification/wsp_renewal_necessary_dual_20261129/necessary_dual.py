"""Read-only necessary-row certificate filtering; no neural or numerical optimizer."""
import hashlib
import json
from pathlib import Path
import numpy as np
import optimal_support
import policy_cell
import exact_dag_certificate
import safe_q
import minimum_hit as hit

pair = exact_dag_certificate.pair


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(raw) > 32 << 20:
        raise ValueError("bounded canonical input/identity bytes")
    return hashlib.sha256(raw).hexdigest()


def array_digest(value):
    return hashlib.sha256(np.asarray(value, dtype="<f8").tobytes(order="C")).hexdigest()


def reconstruct(worlds, parent_q, multipliers, work, budget=lambda: None):
    """Rebuild original row order, source identities and full unfiltered multiplier binding."""
    if not 1 <= len(worlds) <= 32 or sum(len(w["graph"]["states"]) for w in worlds) > 20000:
        raise ValueError("one original bounded parent family")
    ids = [w["world_index"] for w in worlds]
    if any(type(v) is not int for v in ids) or len(set(ids)) != len(ids):
        raise ValueError("unique original world identifiers")
    profiles, rows, rhs, identities = [], [], [], []
    for world in worlds:
        for hidden in world["hidden"]:
            values = [policy_cell.rational(v) for v in hidden]
            if len(values) != 49 or values[-1] != 1 or any(abs(v) > 1 for v in values):
                raise ValueError("complete original H49 profile")
            hit.count(work, budget, "hidden_rows_checked")
        profile = optimal_support.prepare(world["graph"], world["terminal_scores"], work, budget)
        if world["target"] != profile["chosen"]:
            raise ValueError("original lowest-index Bellman target changed")
        cell = policy_cell.build_cell(world["graph"], world["hidden"], world["terminal_scores"],
                                      world["target"], parent_q, work, budget)
        if tuple(cell["support"]) != profile["support"]:
            raise ValueError("independent original support mismatch")
        rows.extend(cell["matrix"]); rhs.extend(cell["outer_rhs"])
        identities.extend(dict(world_index=world["world_index"], **r) for r in cell["identities"])
        profiles.append(profile)
    matrix = np.asarray(rows, dtype=np.float64).reshape(-1, 147)
    outer = np.asarray(rhs, dtype=np.float64)
    lam = np.asarray(multipliers)
    if lam.dtype != np.dtype("float64") or lam.shape != outer.shape or not np.isfinite(lam).all() or np.any(lam < 0):
        raise ValueError("complete original nonnegative finite F64 multipliers")
    support = np.flatnonzero(lam)
    if len(support) > 4096:
        raise ValueError("bounded original sparse multiplier support")
    sources = {}
    for name, path in (("audit", __file__), ("minimum_hit", hit.__file__),
            ("support", optimal_support.__file__), ("policy_cell", policy_cell.__file__),
            ("exact_graph", exact_dag_certificate.__file__), ("dual", safe_q.__file__)):
        raw = Path(path).read_bytes()
        hit.count(work, budget, "source_bytes_read", len(raw))
        sources[name] = hashlib.sha256(raw).hexdigest()
    binding = dict(family_sha256=digest(dict(worlds=worlds, parent_q=parent_q)),
        matrix_sha256=array_digest(matrix), outer_rhs_sha256=array_digest(outer),
        row_identity_sha256=digest(identities), multiplier_sha256=array_digest(lam),
        rows=len(rhs), source_sha256=sources)
    hit.count(work, budget, "original_rows_bound", len(rhs))
    return profiles, matrix, outer, identities, lam, support, binding


def audit(worlds, parent_q, multipliers, expected_binding, work, budget=lambda: None):
    data = reconstruct(worlds, parent_q, multipliers, work, budget)
    profiles, matrix, outer, identities, lam, support, binding = data
    if binding != expected_binding:
        raise ValueError("original inputs/source/rows/multipliers binding differs")
    original_work, filtered_work = {}, {}
    work["original_exact_dual"] = original_work
    original = safe_q.exact_dual(matrix, outer, lam, parent_q, original_work, budget)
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
    def encode(proof):
        return {k: pair(v) if hasattr(v, "denominator") and not isinstance(v, bool) else v
                for k, v in proof.items()}
    return dict(status=scope, binding=binding, original=encode(original), filtered=encode(filtered),
        retained_rows=kept, discarded_rows=[int(i) for i in support if int(i) not in kept_set],
        retained_multiplier_sha256=array_digest(retained), classified_nodes=list(nodes.values()),
        original_radius_unchanged=True, outer_enclosure_unchanged=True,
        lower_bound_monotonicity_assumed=False, source_authenticated=False,
        numerical_premises_authenticated=False, actual_head_validated=False,
        fresh_generalization_claim=False, numerical_optimizer_calls=0, model_forwards=0,
        candidates=0, production_promotions=0)
