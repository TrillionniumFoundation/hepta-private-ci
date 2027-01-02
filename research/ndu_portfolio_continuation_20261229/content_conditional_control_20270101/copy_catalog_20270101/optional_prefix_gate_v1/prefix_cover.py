"""Optional Copy5 prefix proof; original Copy15 coverage is always revalidated."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from shared_capture_copy_catalog_v1.copy_catalog import catalog, catalog_identity
from shared_capture_copy_catalog_v1.copy_graph import terminal_ticks
from shared_capture_copy_pruned_v1.pruned_contract import (
    DominanceCover, canonical, digest, fixed_problem, require, strict_object)
from shared_capture_copy_pruned_v1.pruned_cover import validate_cover
from prefix_identity import (ORIGINAL_SOURCE_GENERATION, ORIGINAL_SOURCE_FREEZE_SHA256,
                             check_generation)
from prefix_bounds import KEYS, SCALE, prefix_bounds, ratio

SCHEMA = "hepta.copy5-optional-prefix-cover.v1"
MAX_COVER_BYTES = 32768
WORK = dict(attempts=0, base_validations_attempted=0, base_validations_completed=0,
            video_atoms_checked=0, quantized_pairs_checked=0, dominance_edges=0,
            certified=0, fallback=0, completed=0)

@dataclass(frozen=True)
class PrefixCover:
    encoded: bytes

    def __post_init__(self):
        require(type(self.encoded) is bytes and 0 < len(self.encoded) <= MAX_COVER_BYTES,
                "bounded immutable prefix cover")

    def record(self):
        return strict_object(self.encoded.decode("utf-8"), MAX_COVER_BYTES)

    def identity(self):
        return hashlib.sha256(self.encoded).hexdigest()

def build_prefix_cover(base_cover, query, law, scope, storage_proof_json,
                       base_source_generation, expected_new_source, plans):
    """Source/scope failures reject; failure of the extra sufficient gate keeps all five."""
    WORK["attempts"] += 1
    require(base_source_generation == ORIGINAL_SOURCE_GENERATION,
            "original frozen Copy5 runtime generation")
    WORK["base_validations_attempted"] += 1
    verified = validate_cover(base_cover, query, law, scope, storage_proof_json,
                              base_source_generation)
    WORK["base_validations_completed"] += 1
    check_generation(expected_new_source)
    base = verified.record()
    query_before = query.identity()
    require(type(plans) is list and len(plans) == 15 and
            len(canonical(plans)) <= 131072, "bounded complete physical catalog")
    require(canonical(plans) == canonical(catalog(query)), "original complete plan bytes")
    require(base["catalog_identity"] == catalog_identity() and
            base["evaluated_keys"] == list(KEYS), "original five-copy frontier")
    all_keys = [p["key"] for p in plans]
    require(all_keys == base["full_catalog_keys"], "complete original fifteen-key order")
    copies = [p for p in plans if p["image_mode"] == "copy"]
    require([p["key"] for p in copies] == list(KEYS) and
            [digest(p) for p in copies] == base["evaluated_plan_sha256"],
            "same five priced and storage-qualified plans")
    d, upper = fixed_problem(query)
    require(ratio(d) == base["derivative_lower"] and ratio(upper) == base["derivative_upper"],
            "same actual coefficient derivative bounds")
    threshold_ok = True
    for row in law.video_losses:
        for value in row:
            WORK["video_atoms_checked"] += 1
            atom_passed = value <= Fraction(1, 32)
            threshold_ok = threshold_ok and atom_passed
    bounds = prefix_bounds(copies, d, upper)
    ticks = [terminal_ticks(law, "copy", k) for k in range(5)]
    bridges, quantization_ok = [], True
    for k, row in enumerate(bounds["margins"]):
        differences = []
        for other, full in zip(ticks[k], ticks[4]):
            WORK["quantized_pairs_checked"] += 1
            differences.append(full-other)
        require(len(differences) == len(law.capture_ids), "complete paired terminal support")
        delta_ticks = row["minimum_terminal_gain_ticks"]
        passed = all(x >= delta_ticks for x in differences)
        quantization_ok = quantization_ok and passed
        bridges.append(dict(key=KEYS[k], target=KEYS[4],
            required_gain_ticks=delta_ticks, verified=passed,
            paired_gain_ticks_sha256=digest(differences)))
    if not threshold_ok:
        status, reason = "KEEP_ORIGINAL_FIVE", "paired_video_atom_exceeds_fixed_one_over_32"
    elif not quantization_ok:
        status, reason = "KEEP_ORIGINAL_FIVE", "integer_terminal_difference_bridge_not_established"
    elif not bounds["all_four_strictly_positive"]:
        status, reason = "KEEP_ORIGINAL_FIVE", "one_or_more_prefix_margins_are_not_strict"
    else:
        status, reason = "CERTIFIED_SINGLE_PREFIX", "four_strict_exact_prefix_margins"
    success = status == "CERTIFIED_SINGLE_PREFIX"
    edges = []
    if success:
        margin_by_key = {row["key"]: Fraction(*map(int, row["strict_generation_advantage_lower"]))
                         for row in bounds["margins"]}
        margin_by_key[KEYS[4]] = Fraction(0)
        old_edges = {row["omitted_key"]: row for row in base["omitted"]}
        require(set(old_edges) == set(all_keys[:10]), "complete original omitted-edge support")
        by_key = {p["key"]: p for p in plans}
        for key in all_keys[:-1]:
            if key in old_edges:
                prior = old_edges[key]
                middle = prior["mapped_key"]
                require(middle in KEYS and
                        prior["omitted_plan_sha256"] == digest(by_key[key]) and
                        prior["mapped_plan_sha256"] == digest(by_key[middle]),
                        "old dominance edge names the exact original plans")
                first = Fraction(*map(int, prior["strict_generation_advantage_lower"]))
                value = first + margin_by_key[middle]
                route = [key, middle] if middle == KEYS[4] else [key, middle, KEYS[4]]
                original_rule = prior["rule"]
            else:
                value, route, original_rule = margin_by_key[key], [key, KEYS[4]], None
            require(value > 0, "strict complete direct or transitive dominance")
            edges.append(dict(omitted_key=key, mapped_key=KEYS[4], route=route,
                omitted_plan_sha256=digest(by_key[key]), mapped_plan_sha256=digest(copies[4]),
                original_rule=original_rule, strict_generation_advantage_lower=ratio(value)))
            WORK["dominance_edges"] += 1
        require(len(edges) == 14 and [e["omitted_key"] for e in edges] == all_keys[:-1],
                "each omitted physical candidate is covered exactly once")
    evaluated = [copies[4]] if success else copies
    record = dict(schema=SCHEMA, authority="DENY_ALL", status=status, reason=reason,
        new_runtime_generation=expected_new_source,
        original_source_generation=base_source_generation,
        original_source_freeze_sha256=ORIGINAL_SOURCE_FREEZE_SHA256,
        original_cover_sha256=verified.identity(),
        original_basis_identity_sha256=base["basis_identity_sha256"],
        query_sha256=query_before, law_generation=law.generation,
        law_witness_sha256=base["law_witness_sha256"],
        catalog_identity=base["catalog_identity"], full_catalog_keys=all_keys,
        full_plan_sha256=[digest(p) for p in plans],
        profile_words=base["profile_words"], prices_digest=base["prices_digest"],
        storage_scope_sha256=scope.identity(), storage_proof_sha256=base["storage_proof_sha256"],
        original_evaluated_keys=list(KEYS), evaluated_keys=[p["key"] for p in evaluated],
        evaluated_plan_sha256=[digest(p) for p in evaluated],
        paired_video_threshold=ratio(Fraction(1, 32)),
        paired_video_threshold_passed=threshold_ok, prefix_bounds=bounds,
        integer_quantization_bridges=bridges, dominance_edges=edges,
        unique_generation_plan_certified=success,
        comparison="same exact empirical law, original four-process scope, prices and eight slots",
        native_values_for_pruned_plans=None, native_work_for_new_graph=None,
        full_setup_ndu_value=None, setup_is_separate=True,
        original_absolute_value_quantization_allowance_is_unchanged=True,
        host_proof_work_is_measured_separately_and_not_priced_by_original_tariff=True,
        natural_conditional_calibration_claim=False, live_owner_authority=False)
    require(query.identity() == query_before, "unchanged original paid query")
    result = PrefixCover(canonical(record))
    WORK["certified" if success else "fallback"] += 1
    WORK["completed"] += 1
    return result

def validate_prefix_cover(cover, base_cover, query, law, scope, storage_proof_json,
                          base_source_generation, expected_new_source, plans):
    require(type(cover) is PrefixCover, "nominal immutable prefix cover")
    expected = build_prefix_cover(base_cover, query, law, scope, storage_proof_json,
                                  base_source_generation, expected_new_source, plans)
    require(expected.encoded == cover.encoded, "complete prefix proof exact recomputation")
    return expected
