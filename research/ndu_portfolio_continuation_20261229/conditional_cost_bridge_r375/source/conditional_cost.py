"""Conditional finite-law / random-cost bridge. SOURCE_ONLY; no inverse H."""
from dataclasses import dataclass
from functools import cmp_to_key
import hashlib
import json

from enclosure.arithmetic import Interval, SCALE
from quantile_score.exact import Q, DomainError, total, dot
from quantile_score.law import prepare, comonotone, marginal

MAX_JOINT_ROWS = 64
MAX_COST_ATOMS = 4
MAX_WORST_ROWS = 16
SCHEMA = "ndu.conditional-cost-law.v1.1"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sha(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def label(value, limit=128):
    return (type(value) is str and 1 <= len(value) <= limit
            and all(32 <= ord(c) < 127 for c in value))


def binding(raw, old):
    fields = {"condition_id", "action_id", "unit_id", "generator_family",
              "generator_sha256", "operator_revision_sha256", "policy_generation_sha256",
              "state_snapshot_sha256", "budget_contract_sha256", "remote_cost_source_sha256",
              "evaluator_sha256", "clock_sha256", "payoff_sha256",
              "cost_coverage_sha256"}
    if type(raw) is not dict or set(raw) != fields:
        raise DomainError("common_binding_fields")
    if any(not label(raw[k]) for k in ("condition_id", "action_id", "unit_id", "generator_family")):
        raise DomainError("common_binding_labels")
    if any(not sha(raw[k]) for k in fields if k.endswith("_sha256")):
        raise DomainError("common_binding_digest")
    if raw["condition_id"] != old["condition_id"] or raw["unit_id"] != old["unit_id"]:
        raise DomainError("common_condition_and_unit")
    return dict(raw)


def provenance(raw, mode):
    fields = {"kind", "source_sha256", "population_evidence_sha256"}
    if type(raw) is not dict or set(raw) != fields:
        raise DomainError("provenance_fields")
    allowed = ({"empirical_joint", "specified_joint"} if mode == "joint"
               else {"supplied_conditional_marginals"})
    if raw["kind"] not in allowed or not sha(raw["source_sha256"]):
        raise DomainError("provenance_mode")
    if raw["population_evidence_sha256"] is not None and not sha(raw["population_evidence_sha256"]):
        raise DomainError("population_evidence_identity")
    return dict(raw)


def cost_scope(raw):
    fields = {"kind", "included_components", "unmeasured_components", "evidence_sha256"}
    if type(raw) is not dict or set(raw) != fields:
        raise DomainError("cost_scope_fields")
    if raw["kind"] not in ("synthetic_total", "partial_meter", "claimed_total"):
        raise DomainError("cost_scope_kind")
    if not sha(raw["evidence_sha256"]):
        raise DomainError("cost_scope_evidence")
    groups = []
    for key in ("included_components", "unmeasured_components"):
        values = raw[key]
        if (type(values) is not list or len(values) > 32
                or any(not label(x, 64) for x in values)
                or len(set(values)) != len(values)):
            raise DomainError("cost_scope_components")
        groups.append(set(values))
    if not groups[0] or groups[0] & groups[1]:
        raise DomainError("cost_scope_partition")
    if raw["kind"] == "partial_meter" and not groups[1]:
        raise DomainError("partial_meter_requires_unmeasured")
    if raw["kind"] != "partial_meter" and groups[1]:
        raise DomainError("total_claim_with_declared_unmeasured")
    return json.loads(canonical(raw))


def simplex(raw, m, work):
    if type(raw) is not list or len(raw) != m:
        raise DomainError("exposure_shape")
    out = tuple(Q.read(x, work) for x in raw)
    if any(x < 0 for x in out):
        raise DomainError("negative_exposure")
    if total(out, work) != 1:
        raise DomainError("exact_simplex_exposure")
    return out


def cost_margin(raw, contract, work):
    fields = {"name", "unit_id", "condition_id", "atoms"}
    if type(raw) is not dict or set(raw) != fields or raw["name"] != "paid_cost":
        raise DomainError("paid_cost_marginal_fields")
    if raw["unit_id"] != contract["unit_id"] or raw["condition_id"] != contract["condition_id"]:
        raise DomainError("cost_condition_and_unit")
    atoms = raw["atoms"]
    if type(atoms) is not list or not 1 <= len(atoms) <= MAX_COST_ATOMS:
        raise DomainError("one_to_four_cost_atoms")
    converted = []
    bound = Q(0, 1, work)
    for row in atoms:
        if type(row) is not dict or set(row) != {"value", "mass"}:
            raise DomainError("cost_atom_fields")
        value = Q.read(row["value"], work)
        if value < 0 or value > 4:
            raise DomainError("total_cost_range")
        bound = max(bound, value)
        converted.append({"value": (-value).wire(), "mass": row["mass"]})
    transformed = {"name": "paid_cost", "unit_id": raw["unit_id"],
                   "condition_id": raw["condition_id"], "atoms": converted}
    # Reuse the original exact sorting / zero-removal / mass checks for -C.
    return marginal(transformed, contract, bound, work), bound


@dataclass(frozen=True)
class Row:
    event_id: str
    mass: Q
    quality: tuple
    paid_cost: Q
    segment: object


@dataclass(frozen=True)
class NetLaw:
    context: dict
    origin: dict
    cost_scope: dict
    mode: str
    quality_spec: dict
    quality_marginals: tuple
    minus_cost_marginal: object
    weights: tuple
    rows: tuple
    quality_bound: Q
    cost_bound: Q
    profile: dict
    work: object


def _projection(rows, marginals, minus_cost, work):
    if total((r.mass for r in rows), work) != 1:
        raise DomainError("joint_mass_one")
    for i, margin in enumerate(marginals + (minus_cost,)):
        got = {}
        for row in rows:
            x = row.quality[i] if i < len(marginals) else -row.paid_cost
            key = x.key()
            got[key] = got[key] + row.mass if key in got else row.mass
        want = {x.key(): p for x, p in margin.atoms}
        if set(got) != set(want) or any(got[k] != want[k] for k in want):
            raise DomainError("quality_cost_joint_projection")
    work.hit("net_projection_complete")


def _joint_rows(raw, m, qbound, cbound, context_sha, source_sha, work):
    if type(raw) is not list or not 1 <= len(raw) <= MAX_JOINT_ROWS:
        raise DomainError("bounded_joint_trace")
    rows, seen = [], set()
    for item in raw:
        if type(item) is not dict or set(item) != {"event_id", "mass", "quality", "paid_cost", "context_sha256", "source_sha256"}:
            raise DomainError("joint_row_fields")
        if item["context_sha256"] != context_sha or item["source_sha256"] != source_sha:
            raise DomainError("same_event_context_and_source")
        ident = item["event_id"]
        if not label(ident, 64) or ident in seen:
            raise DomainError("unique_event_identity")
        seen.add(ident)
        if type(item["quality"]) is not list or len(item["quality"]) != m:
            raise DomainError("joint_quality_shape")
        p = Q.read(item["mass"], work)
        q = tuple(Q.read(x, work) for x in item["quality"])
        c = Q.read(item["paid_cost"], work)
        if p <= 0 or c < 0 or c > cbound or any(x < -qbound or x > 0 for x in q):
            raise DomainError("joint_row_domain")
        rows.append(Row(ident, p, q, c, None))
    return tuple(rows)


def _worst_rows(quality_law, minus_cost, work):
    zero, one = Q(0, 1, work), Q(1, 1, work)
    cuts = {zero.key(): zero, one.key(): one}
    for row in quality_law.atoms:
        if row.segment is None:
            raise DomainError("quality_quantile_witness_required")
        for point in row.segment:
            cuts[point.key()] = point
    at, cost_cdf = zero, []
    for value, mass in minus_cost.atoms:
        at = at + mass
        cost_cdf.append((at, value))
        cuts[at.key()] = at
    if at != one:
        raise DomainError("cost_cdf_endpoint")
    cuts = sorted(cuts.values(), key=cmp_to_key(lambda a, b: a.cmp(b)))
    if len(cuts) - 1 > MAX_WORST_ROWS:
        raise DomainError("sixteen_segment_cap")
    rows = []
    for index, (left, right) in enumerate(zip(cuts, cuts[1:])):
        if left >= right:
            raise DomainError("overlay_breakpoint_order")
        midpoint = (left + right) / 2
        qualities = None
        for qrow in quality_law.atoms:
            if qrow.segment[0] < midpoint and midpoint < qrow.segment[1]:
                qualities = qrow.quality
                break
        neg_cost = None
        for endpoint, value in cost_cdf:
            if midpoint < endpoint:
                neg_cost = value
                break
        if qualities is None or neg_cost is None:
            raise DomainError("overlay_coverage")
        rows.append(Row("quantile:" + str(index), right - left, qualities,
                        -neg_cost, (left, right)))
        work.hit("cost_overlay_segment")
    return tuple(rows)


def compile_law(spec, work):
    work.hit("cost_bridge_compile_attempt")
    fields = {"schema", "mode", "context", "provenance", "quality_law",
              "weights", "cost_marginal", "joint_rows", "profile", "cost_scope"}
    if type(spec) is not dict or set(spec) != fields or spec["schema"] != SCHEMA:
        raise DomainError("cost_bridge_spec_fields")
    mode = spec["mode"]
    if mode not in ("joint", "marginal_worst"):
        raise DomainError("cost_bridge_mode")
    if spec["cost_marginal"] is None:
        raise DomainError("random_cost_law_missing")
    old, bound, margins = prepare(spec["quality_law"], work)
    if any(m.name == "paid_cost" for m in margins):
        raise DomainError("reserved_cost_name")
    context = binding(spec["context"], old)
    origin = provenance(spec["provenance"], mode)
    scope = cost_scope(spec["cost_scope"])
    if scope["evidence_sha256"] != context["cost_coverage_sha256"]:
        raise DomainError("cost_scope_context_identity")
    w = simplex(spec["weights"], len(margins), work)
    neg_cost, cbound = cost_margin(spec["cost_marginal"], old, work)
    raw_profile = spec["profile"]
    if type(raw_profile) is not dict or set(raw_profile) != {"delta", "beta", "rho", "lambda"}:
        raise DomainError("profile_fields")
    profile = {k: Q.read(v, work) for k, v in raw_profile.items()}
    d, beta, rho, lam = (profile[k] for k in ("delta", "beta", "rho", "lambda"))
    if not (d > 0 and d <= 4 and beta >= 0 and beta <= 4 and lam >= 0 and rho > lam and rho <= 1):
        raise DomainError("fixed_profile_domain")
    if mode == "joint":
        rows = _joint_rows(spec["joint_rows"], len(margins), bound, cbound,
                           digest(context), origin["source_sha256"], work)
    else:
        if spec["joint_rows"] is not None:
            raise DomainError("no_invented_joint_in_marginal_mode")
        qlaw = comonotone(spec["quality_law"], work)
        rows = _worst_rows(qlaw, neg_cost, work)
    _projection(rows, margins, neg_cost, work)
    work.hit("cost_bridge_compile_complete")
    return NetLaw(context, origin, scope, mode, json.loads(canonical(spec["quality_law"])), margins, neg_cost,
                  w, rows, bound, cbound, profile, work)


def _iv(x):
    return Interval.ratio(x.n, x.d, x.work)


def law_wire(law):
    return {
        "context": dict(law.context), "provenance": dict(law.origin),
        "cost_scope": dict(law.cost_scope), "mode": law.mode,
        "quality_bound": law.quality_bound.wire(), "cost_bound": law.cost_bound.wire(),
        "weights": [x.wire() for x in law.weights],
        "quality_marginals": [
            {"name": m.name, "removed_zero_indices": list(m.removed_zero_indices),
             "atoms": [{"value": x.wire(), "mass": p.wire()} for x, p in m.atoms]}
            for m in law.quality_marginals],
        "minus_cost_marginal": [
            {"value": x.wire(), "mass": p.wire()} for x, p in law.minus_cost_marginal.atoms],
        "rows": [
            {"event_id": r.event_id, "mass": r.mass.wire(),
             "quality": [x.wire() for x in r.quality], "paid_cost": r.paid_cost.wire(),
             "segment": None if r.segment is None else [x.wire() for x in r.segment]}
            for r in law.rows],
        "profile": {k: v.wire() for k, v in law.profile.items()},
    }


def assess_net(law):
    if type(law) is not NetLaw:
        raise DomainError("compiled_net_law_required")
    work = law.work
    work.hit("cost_net_score_attempt")
    rvalues = tuple(dot(law.weights, row.quality, work) for row in law.rows)
    costs = tuple(row.paid_cost for row in law.rows)
    yvalues = tuple(r - c for r, c in zip(rvalues, costs))
    def mean(xs):
        return total((row.mass * x for row, x in zip(law.rows, xs)), work)
    mr, mc, my = mean(rvalues), mean(costs), mean(yvalues)
    vr = mean(tuple((x - mr) * (x - mr) for x in rvalues))
    vc = mean(tuple((x - mc) * (x - mc) for x in costs))
    vy = mean(tuple((x - my) * (x - my) for x in yvalues))
    covariance = mean(tuple((r - mr) * (c - mc) for r, c in zip(rvalues, costs)))
    expanded = vr + vc - 2 * covariance
    if my != mr - mc or vy != expanded or vy < 0:
        raise DomainError("full_cost_covariance_identity")
    d, beta = law.profile["delta"], law.profile["beta"]
    radicand = 1 + vy / d
    scale = _iv(radicand).sqrt()
    if scale.lo < SCALE:
        raise DomainError("positive_risk_scale")
    score = _iv(my) - _iv(d * beta) * (scale - 1)
    rows = []
    for row, r, y in zip(law.rows, rvalues, yvalues):
        density = 1 - _iv(beta * (y - my)) / scale
        dy = _iv(row.mass) * density
        tangent = _iv(y) - _iv(beta * (y - my) * (y - my) / 2) / scale
        rows.append({
            "event_id": row.event_id, "p": row.mass.wire(),
            "gross_readout": r.wire(), "paid_cost": row.paid_cost.wire(), "net_readout": y.wire(),
            "risk_density": density.wire(), "rhs_partial_net_y": dy.wire(),
            "rhs_partial_quality": [(_iv(w) * dy).wire() for w in law.weights],
            "rhs_partial_paid_cost": (-dy).wire(),
            "rhs_law_tangent": tangent.wire(),
        })
    inputs = law_wire(law)
    complete = {
        "schema": "ndu.conditional-cost-assessment.v1.1", "status": "conditional_calculation",
        "inputs": inputs, "net_law_sha256": digest(inputs),
        "gross_mean": mr.wire(), "cost_mean": mc.wire(), "net_mean": my.wire(),
        "gross_variance": vr.wire(), "cost_variance": vc.wire(),
        "gross_cost_covariance": covariance.wire(), "net_variance": vy.wire(),
        "expanded_net_variance": expanded.wire(),
        "mean_cost_shortcut_variance_defect": (vy - vr).wire(),
        "risk_radicand": radicand.wire(), "risk_scale": scale.wire(), "rhs_score": score.wire(),
        "rows": rows, "fee_charges_in_readout": 1, "post_risk_fee_charges": 0,
        "population_validity_verified": False,
        "physical_cost_completeness_verified": False,
        "physical_cost_adjusted_value": None,
        "physical_cost_status": "UNIDENTIFIED",
        "cost_model_scope": law.cost_scope["kind"],
        "truth_scope": ("empirical_objective_only" if law.origin["kind"] == "empirical_joint"
                        else "conditional_on_supplied_laws_and_source_claims"),
        "is_full_frechet_worst_of_supplied_marginals": law.mode == "marginal_worst",
        "upper_endpoint_bounds_every_compatible_joint_value": False,
        "monotone_common_box_by_bound": beta * (law.quality_bound + law.cost_bound) <= 1,
        "global_ndu_forward_id": None, "outer_H_slope": None, "global_NDU_value": None,
        "requires_same_net_law_and_fixed_profile_outer_forward": True,
        "gradient_scope": "RHS partials of this finite witness only; law tangent sum(dp)=0; alpha/profile fixed",
        "marginal_parameter_chain_not_implemented": law.mode == "marginal_worst",
        "quantile_sort_and_segment_mass_derivatives_included": False,
        "external_calls": {"H_inverse": 0, "model": 0, "backward": 0,
                           "sampling": 0, "optimizer": 0, "adoption": 0},
    }
    complete["risk_tape_sha256"] = digest(complete)
    work.hit("cost_net_score_complete")
    return complete


def unidentified(missing):
    allowed = {"conditional_quality_law_missing", "random_cost_law_missing",
               "common_condition_missing", "quality_unit_missing",
               "full_paid_work_coverage_missing", "population_calibration_missing"}
    if type(missing) is not list or not missing or len(missing) > len(allowed):
        raise DomainError("unidentified_reason_list")
    if len(set(missing)) != len(missing) or any(x not in allowed for x in missing):
        raise DomainError("unidentified_reason_codes")
    return {"schema": "ndu.conditional-cost-unidentified.v1", "status": "UNIDENTIFIED",
            "missing": list(missing), "rhs_score": None, "global_NDU_value": None,
            "assumed_independence": False, "assumed_zero_cost": False,
            "population_validity_verified": False, "adoption": False}
