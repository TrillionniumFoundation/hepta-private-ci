"""Exact analytic coverage. No native value is manufactured for omitted plans."""
import hashlib
from fractions import Fraction
from shared_capture_copy_catalog_v1.copy_catalog import AXES, catalog, catalog_identity
from shared_capture_copy_catalog_v1.copy_graph import terminal_ticks
from shared_capture_copy_retained_v1.scope_readback import ProofScope
from shared_capture_copy_retained_v1.storage_bounds import _plans, _table, compact_record
from shared_capture_copy_retained_v1.retained_contract import canonical as storage_canonical
from .pruned_contract import (COVER_SCHEMA, PROFILE_WORDS, SCALE, PRICE_SPEC, DominanceCover,
    canonical, digest, exact_basis, fixed_problem, law_witness, witness_law, ratio,
    require, sha, strict_object, MAX_COVER_BYTES)
from .pruned_contract import source_generation as active_source_generation

def bind_scope(query, scope, storage_proof_json):
    require(type(scope) is ProofScope and type(scope.encoded) is bytes and
            len(scope.encoded) <= 16384, "original immutable bounded scope")
    state = scope.record()
    require(storage_canonical(state) == scope.encoded and
            state["schema"] == "hepta.copy15-retained-scope.v1" and
            state["authority"] == "DENY_ALL" and
            state["observation_kind"] == "owner-and-frozen-actual-producers",
            "real producer and owner scope; no Boolean substitute")
    require(state["run_id"] == query.run_id and
            state["objective_digest"] == query.objective_digest and
            tuple(state["remaining"][axis] for axis in AXES) == query.remaining and
            state["used_operations_post_admit"] == query.used_operations_post_admit and
            state["maximum_operations"] == query.maximum_operations,
            "scope and paid query name the same problem")
    require(set(state["local_frontiers"]) == {"controller", "decision", "image", "video"},
            "complete predecessor scope")
    tickets = state["tickets"]
    require(type(tickets) is list and len(tickets) == 2 and
            [(x["frontier"]["process_id"], x["action"]) for x in tickets] ==
            [("controller", "dispatch"), ("decision", "plan")], "one paid two-ticket batch")
    current = dict(state["local_frontiers"])
    for ticket in tickets:
        current[ticket["frontier"]["process_id"]] = ticket["frontier"]
    require(digest(current) == query.owner_anchor_digest and
            digest(state["binding_scope"]["bound"]) == query.binding_set_digest,
            "complete pending frontiers and full binding set")
    # The integrated selector separately rereads the real batch for admitted_batch_digest.
    table = _table(scope)
    require(type(storage_proof_json) is str and
            compact_record(scope, table) == storage_proof_json, "recomputed original storage table")
    proof_sha = hashlib.sha256(storage_proof_json.encode("utf-8")).hexdigest()
    return table, proof_sha

def build_cover(query, law, scope, storage_proof_json, source_generation):
    sha(source_generation, "new portfolio source generation")
    require(source_generation == active_source_generation(), "actual complete portfolio source")
    query_before = query.identity()
    basis = exact_basis()
    d, upper = fixed_problem(query)
    witness = law_witness(law, query)
    table, proof_sha = bind_scope(query, scope, storage_proof_json)
    plans = _plans()
    require(canonical(catalog(query)) == canonical(plans), "the complete original feasible catalog")
    keys = [p["key"] for p in plans]
    require(keys == [m + "_video" + str(k) for m in ("absent", "learned", "copy")
                     for k in range(5)], "full fifteen-plan order")
    table_plans = {p["key"]: p for p in table["plans"]}
    require(len(table_plans) == 15 and all(table_plans[p["key"]]["plan_sha256"] == digest(p)
            for p in plans), "retained feasibility for all original plans")
    chosen = [p for p in plans if p["image_mode"] == "copy"]
    mapped = {p["video"]: p for p in chosen}
    terminals = {p["key"]: terminal_ticks(law, p["image_mode"], p["video"]) for p in plans}
    omitted = []
    learned_margin = (d * 3924640 + d ** 2 * 1583680) / SCALE
    absent_margin = d ** 8 * (Fraction(1, 2) + Fraction(100000, SCALE)) - upper ** 2 * 131360 / SCALE
    require(learned_margin > 0 and absent_margin > 0, "strict exact generation margins")
    for plan in plans[:10]:
        target = mapped[plan["video"]]
        old_ticks, new_ticks = terminals[plan["key"]], terminals[target["key"]]
        differences = tuple(y - x for x, y in zip(old_ticks, new_ticks))
        fees = [a["fee_rate_ticks"] - b["fee_rate_ticks"]
                for a, b in zip(plan["steps"], target["steps"])]
        require(len(differences) == len(law.capture_ids) and len(fees) == 8 and
                all(0 <= s["fee_rate_ticks"] <= 312500000 for p in (plan, target) for s in p["steps"]),
                "paired terminal support and invariant-box fees")
        if plan["image_mode"] == "learned":
            require(min(differences) >= 0 and fees == [3924640, 1583680, 0, 0, 0, 0, 0, 0],
                    "learned-to-copy monotonicity and exact time-positioned fees")
            rule, margin = "learned_to_copy_v1", learned_margin
        else:
            require(all(x == SCALE // 2 for x in differences) and
                    fees == [0, -131360, 0, 0, 0, 0, 0, 100000],
                    "absent-to-copy exact shift and time-positioned fees")
            rule, margin = "absent_to_copy_v1", absent_margin
        omitted.append({"omitted_key": plan["key"], "mapped_key": target["key"],
            "omitted_plan_sha256": digest(plan), "mapped_plan_sha256": digest(target),
            "rule": rule, "omitted_minus_mapped_fee_ticks": fees,
            "minimum_mapped_terminal_gain_ticks": min(differences),
            "paired_terminal_gain_ticks_sha256": digest(list(differences)),
            "strict_generation_advantage_lower": ratio(margin),
            "feasibility_scope_sha256": scope.identity()})
    require(len(omitted) == 10 and query.identity() == query_before,
            "complete coverage and unchanged paid query")
    record = {"schema": COVER_SCHEMA, "authority": "DENY_ALL",
        "source_generation": source_generation, "basis_identity_sha256": digest(basis),
        "query_sha256": query_before, "catalog_identity": catalog_identity(),
        "full_catalog_keys": keys, "evaluated_keys": [p["key"] for p in chosen],
        "evaluated_plan_sha256": [digest(p) for p in chosen], "omitted": omitted,
        "profile_words": list(PROFILE_WORDS), "prices_digest": digest(PRICE_SPEC),
        "law_witness": witness, "law_witness_sha256": digest(witness),
        "law_generation": law.generation, "storage_scope_sha256": scope.identity(),
        "storage_proof_sha256": proof_sha, "terminal_ticks_sha256": digest(terminals),
        "derivative_lower": ratio(d), "derivative_upper": ratio(upper),
        "generation_slots": 8, "setup_is_separate": True,
        "comparison": "same fixed empirical law, owner, delivery schedule and tariff",
        "native_intervals_for_omitted_plans": None,
        "true_conditional_model_error_bound": None,
        "proof_host_cost_is_not_native_work": True,
        "proof_construction_and_validation_is_not_priced_by_original_tariff": True}
    return DominanceCover(canonical(record))

def validate_cover(cover, query, law, scope, storage_proof_json, source_generation):
    require(type(cover) is DominanceCover, "nominal immutable analytic cover")
    expected = build_cover(query, law, scope, storage_proof_json, source_generation)
    require(expected.encoded == cover.encoded, "all analytic cover fields recomputed")
    return expected

def validate_saved_cover(record, query, storage_proof_json, source_generation):
    require(type(record) is dict and len(canonical(record)) <= MAX_COVER_BYTES,
            "bounded complete stored analytic cover")
    proof = strict_object(storage_proof_json, 16384)
    require(type(proof) is dict and proof.get("schema") == "hepta.copy15-storage-proof-record.v1",
            "original compact retained proof")
    scope = ProofScope(storage_canonical(proof["scope"]))
    law = witness_law(record["law_witness"], query)
    expected = build_cover(query, law, scope, storage_proof_json, source_generation)
    require(canonical(record) == expected.encoded, "saved cover exact recomputation without a bank")
    return expected
