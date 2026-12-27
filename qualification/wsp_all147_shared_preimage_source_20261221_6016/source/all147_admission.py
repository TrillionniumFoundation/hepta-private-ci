"""Full-artifact factory for a new real-world all147 inverse compilation.

The preserved Q56 readers are only provenance readers. Their frozen identity
is retained in a reference view; no old entry, claim or execution is reused.
This factory is not called by a command-line entry at source preparation time.
"""
import hashlib
from collections import Counter
from io_support import need, checked_file, parse_unique, encoded
from planning_contracts import (BoundPlanningProblem, FixedState, PARENT_SHA256,
    FAMILIES_SHA256, H48_SHA256)
from provenance_binding import bind_producer_and_family, KEY as LEGACY_READER_KEY
from catalog_binding import bind_qualified_safe_sets, WORLD_SHA
from outer_binding import bind_outer
from exact_input_words import prepare_words, lift32
from exact_rounding import Arithmetic
from family_metadata import bind_all_families
from qualification_binding import bind_retained_qualification, MATH_SOURCE_NAMES

KEY = "wsp601614-old33-all147-shared-preimages-20261221-v1"
LEGACY_PROTOCOL_SHA = "0efcadd0711a58871eef4b867d7920265a7887ad103282d32ec3252ae33d2fec"
QUALIFIED_MATH = {
    "planning_contracts.py": "65abf5c55d70929c332c2aafd0718a0802e5ab878248c14bf14cc512d49c8929",
    "f32_direct_projection.py": "fa1f679f7fb060e2ec1ef7f5ee69eeb465c1d11869d6c760e4f8e80a4dd0ac28",
    "software_backend.py": "5dd05715be9633a851bee098affcda13948220c09b4d337af398c72972ce82d0",
    "shared147_inverse.py": "fcf41149a2abd946816a1e94f6cb3283c12ea2d77b5081538bbe0fb559c89ed4",
    "exact_rounding.py": "efdd76e5abdbc3e1d29eb542524c3dcc1845b72052bbe047965855e6d1441d7e",
    "exact_words.py": "c29b4d73540fac81e52f3e415460f609c56ca5ab2de3c76cc2aba3db88cd0b11"}


def _reference_view(protocol, counters):
    need(protocol["scientific_key"] == KEY and protocol["source_only_at_preparation"] is True,
         "new fixed all147 contract, never the old Q56 scientific identity")
    original_pin = protocol["references"]["legacy_provenance_protocol"]
    need(original_pin["sha256"] == LEGACY_PROTOCOL_SHA, "original whole59 reader protocol")
    raw = checked_file(original_pin)
    counters["legacy_reference_protocols_read"] += 1
    original = parse_unique(raw)
    need(original["scientific_key"] == LEGACY_READER_KEY and
         set(protocol["inputs"]) == set(original["inputs"]) and len(protocol["inputs"]) == 59,
         "exact original59 role namespace; no previous inverse answers supplied")
    for role, old in original["inputs"].items():
        new = protocol["inputs"][role]
        need(new["bytes"] == old["bytes"] and new["sha256"] == old["sha256"],
             "only path relocation is allowed for the immutable role " + role)
    # This copied dictionary is never written back as an old protocol and has
    # no launcher. The original reader's source and checks remain unchanged.
    view = dict(original)
    view["inputs"] = protocol["inputs"]
    return view


def _bind_numeric_source_contract(protocol, counters):
    need(set(protocol["qualified_original_math_sources"]) == set(MATH_SOURCE_NAMES),
         "complete retained original6 mathematical source identities")
    for name in MATH_SOURCE_NAMES:
        pin = protocol["qualified_original_math_sources"][name]
        need(pin["sha256"] == QUALIFIED_MATH[name], "qualified original math source " + name)
        checked_file(pin)
        counters["qualified_original_math_source_files_read"] += 1
        if name != "planning_contracts.py":
            live_pin = protocol["sources"][name]
            need(live_pin["bytes"] == pin["bytes"] and live_pin["sha256"] == pin["sha256"],
                 "unchanged qualified math implementation, not just a named backend")
    # The one changed function in planning_contracts is the source-reviewed
    # factory dispatch. Full current bytes are independently pinned by entry.
    need(protocol["contract_revision"] ==
         "only admit_real_saved_inputs dispatches to the bound factory; mathematical definitions unchanged",
         "explicit narrow source amendment rather than a bypass of admission")
    profile_pin = protocol["numeric_profile"]
    profile_raw = checked_file(profile_pin)
    counters["numeric_profile_files_read"] += 1
    need(protocol["backend_source_sha256"] == protocol["sources"]["software_backend.py"]["sha256"],
         "actual bound software implementation identity")
    need(protocol["numeric_profile_sha256"] == hashlib.sha256(profile_raw).hexdigest(),
         "whole semantic profile bytes")
    return profile_pin["sha256"]


def admit_real_saved_inputs(protocol, check_budget, retain_json, progress):
    """Verify full original chains and retain receipt before exposing a problem.

    retain_json is the bounded create-only sink supplied by the reviewed worker.
    It must return the full byte pin for the JSON it actually wrote/read back.
    No digest-only, bool-only, or unbound dataclass is accepted as an input.
    """
    need(type(progress) is dict and not progress, "new caller-owned admission progress")
    counters = Counter()
    progress.update(stage="source_and_reference_binding", counts=counters)
    check_budget()
    view = _reference_view(protocol, counters)
    numeric_profile_sha = _bind_numeric_source_contract(protocol, counters)
    qualification = bind_retained_qualification(protocol["references"], counters)
    progress["stage"] = "producer_and_saved_action_sets"
    blobs, case, producer_binding = bind_producer_and_family(view, counters)
    inner, masks, inner_binding = bind_qualified_safe_sets(view, blobs, counters)
    outer, outer_binding = bind_outer(view, blobs, inner, masks, counters)
    need(counters["data_files_pinned"] == 59 and counters["data_bytes_pinned"] == 3645400,
         "all original59 read through their normal complete-byte validators")
    check_budget()
    # The294 original decimal-to-RN64 source bindings use their own ledger.
    # They are real new exact arithmetic work and must not be called zero cost.
    numeric_binding = Arithmetic(294, check_budget)
    progress.update(stage="original_numeric_bindings", arithmetic=numeric_binding)
    rows, _e6_q_words_not_used_for_compilation, number_binding = prepare_words(
        blobs, masks, numeric_binding, counters)
    families, geometry = bind_all_families(blobs, counters)
    progress["stage"] = "all147_domains_and_parent_words"
    parent_q = []
    raw_q = blobs["family_base_q147_f32"]
    for coordinate in range(147):
        check_budget()
        parent_q.append(lift32(int.from_bytes(raw_q[4*coordinate:4*coordinate+4], "little")))
        counters["new_factory_parent_F32_lifts"] += 1
    states = tuple(FixedState(s, hidden, fixed, mask, tuple(inner[s]), tuple(outer[s]))
                   for s, (hidden, fixed, mask) in enumerate(rows))
    pins = protocol["inputs"]
    need(pins["family_base_checkpoint"]["sha256"] == PARENT_SHA256 and
         pins["family_results"]["sha256"] == FAMILIES_SHA256 and
         pins["H48"]["sha256"] == H48_SHA256 and pins["world_gzip"]["sha256"] == WORLD_SHA,
         "fixed real source commitments are the mathematical contract")
    geometry.update(parent_sha256=PARENT_SHA256, original_family_report_sha256=FAMILIES_SHA256,
                    original_parent_Q147_sha256=pins["family_base_q147_f32"]["sha256"])
    geometry_pin = retain_json("GEOMETRY_DOMAINS.json", geometry)
    receipt = {"schema": "hepta.shared147.full-saved-artifact-admission.v1",
        "scientific_key": KEY, "original_reader_identity_only": LEGACY_READER_KEY,
        "old_execution_or_claim_reused": False, "case_id": case["case_id"], "states": 319,
        "complete_inputs": {r: {"bytes": p["bytes"], "sha256": p["sha256"]}
                            for r, p in sorted(pins.items())},
        "parent_sha256": PARENT_SHA256, "world_sha256": WORLD_SHA, "H48_sha256": H48_SHA256,
        "producer": producer_binding, "inner": inner_binding, "outer": outer_binding,
        "source_numbers": number_binding, "qualified_math": qualification,
        "qualified_original_math_source_sha256": dict(QUALIFIED_MATH),
        "actual_current_source_sha256": {n: p["sha256"] for n, p in sorted(protocol["sources"].items())},
        "backend_sha256": protocol["backend_source_sha256"], "numeric_profile_sha256": numeric_profile_sha,
        "geometry": geometry_pin, "counts": dict(counters),
        "source_number_arithmetic": {"counts": dict(numeric_binding.counts),
            "total": numeric_binding.total, "max_numerator_bits": numeric_binding.max_numerator_bits,
            "max_denominator_bits": numeric_binding.max_denominator_bits},
        "new_body_native_Actor_DP_or_optimizer_calls": 0,
        "new_complete_inverse_compilation_performed_by_factory": False,
        "previous_family_objective_and_selected_word_exposed_to_compiler": False,
        "old_Q56_inverse_or_query_outputs_exposed_to_compiler": False,
        "full4324_typed_lexemes_bound_but_only294_numeric_projection_checks_repeated": True,
        "complete_data_scope": "old33_08_train_07; both already qualified fixed law action sets",
        "actual_BLAS_family_equivalence_or_NDU_adoption_claimed": False}
    raw_receipt = encoded(receipt)
    receipt_pin = retain_json("ADMISSION.json", receipt)
    need(receipt_pin["bytes"] == len(raw_receipt) and
         receipt_pin["sha256"] == hashlib.sha256(raw_receipt).hexdigest(),
         "admission byte identity comes from completed durable readback")
    progress["stage"] = "complete_receipt_retained"
    problem = BoundPlanningProblem(PARENT_SHA256, FAMILIES_SHA256, WORLD_SHA, H48_SHA256,
        receipt_pin["sha256"], tuple(parent_q), families, states,
        pins["catalog_result"]["sha256"], pins["outer_result"]["sha256"], True)
    return problem, {"receipt": receipt_pin, "geometry": geometry_pin,
        "counts": dict(counters), "numeric_source_counts": dict(numeric_binding.counts),
        "numeric_source_total": numeric_binding.total, "geometry_records": geometry["families"]}
