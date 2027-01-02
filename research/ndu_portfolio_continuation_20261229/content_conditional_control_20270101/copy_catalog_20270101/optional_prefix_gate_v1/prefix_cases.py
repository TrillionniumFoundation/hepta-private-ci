"""Fixed finite qualification cases. No model, native process, root or owner is invoked."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import math
from shared_capture_copy_catalog_v1.copy_catalog import catalog
from shared_capture_copy_pruned_v1.pruned_contract import (
    PaidQuery, DominanceCover, canonical, digest, fixed_problem, require, witness_law)
from shared_capture_copy_pruned_v1.pruned_cover import build_cover as original_build_cover
from shared_capture_copy_retained_v1.scope_readback import ProofScope
from shared_capture_copy_retained_v1.retained_contract import canonical as storage_canonical
from prefix_cover import PrefixCover, build_prefix_cover, validate_prefix_cover
from prefix_graph import encode_prefix_group
from prefix_bounds import prefix_bounds

WORK = dict(cases_attempted=0, cases_passed=0, synthetic_base_builds_attempted=0,
            synthetic_base_builds_completed=0, constructor_refusals=0)
CASE_ORDER = (
    "original_real_law", "exact_cover_readback", "singleton_graph",
    "all_video_at_threshold", "all_video_zero", "one_word_above_threshold",
    "all_video_one", "fallback_five_graph", "changed_prefix_margin",
    "changed_evaluated_keys", "wrong_new_generation", "wrong_original_generation",
    "missing_full_budget", "invalid_operation_limit", "changed_storage_text",
    "changed_actual_fee", "missing_physical_plan", "changed_original_margin",
    "substituted_law_lineage", "hypothetical_fee_reversal",
    "negative_fee_refusal", "reversed_derivative_bounds")
EXPECTED_WORK = {
    "cases": {"cases_attempted": 22, "cases_passed": 22,
              "synthetic_base_builds_attempted": 4, "synthetic_base_builds_completed": 4,
              "constructor_refusals": 1},
    "cover": {"attempts": 18, "base_validations_attempted": 17,
              "base_validations_completed": 13, "video_atoms_checked": 400,
              "quantized_pairs_checked": 400, "dominance_edges": 98,
              "certified": 7, "fallback": 3, "completed": 10},
    "bounds": {"bound_attempts": 13, "completed_bounds": 11, "fee_terms": 352, "margins": 44},
    "identity": {"source_identity_attempts": 13, "source_files_read": 52},
    "graph": {"attempts": 2, "original_encodings": 2, "encoded_actions": 48,
              "encoded_terminal_atoms": 60, "completed": 2}}

def run_cases(packet, new_generation, emit):
    raw_query = deepcopy(packet["query"])
    raw_query["remaining"] = tuple(raw_query["remaining"])
    query = PaidQuery(**raw_query)
    base = DominanceCover(canonical(packet["base_cover"]))
    law = witness_law(packet["base_cover"]["law_witness"], query)
    require(len(law.capture_ids) == 10, "the exact original ten-atom request")
    import json
    proof_text = packet["storage_proof_json"]
    scope = ProofScope(storage_canonical(json.loads(proof_text)["scope"]))
    old_generation = packet["base_source_generation"]
    plans = catalog(query)
    require(len(plans) == 15, "original physical catalog")
    original_query_digest = query.identity()
    original_plans_digest = digest(plans)
    originals = dict(base=base, law=law, query=query, proof=proof_text, plans=plans,
                     old=old_generation, new=new_generation)
    results, built = [], {}

    def args(**changes):
        current = dict(originals); current.update(changes)
        return (current["base"], current["query"], current["law"], scope, current["proof"],
                current["old"], current["new"], current["plans"])

    def cover_summary(value):
        record = value.record()
        return dict(prefix_cover_sha256=value.identity(), record=record)

    def graph_summary(value):
        return dict(raw_sha256=__import__("hashlib").sha256(value.raw).hexdigest(),
            raw_bytes=len(value.raw), bindings=list(value.bindings), profile_words=list(value.profile_words),
            plan_keys=list(value.plan_keys), states=len(value.layers),
            actions=sum(map(len, value.actions)), terminal_sha256=digest(list(value.terminal)),
            native_invocations=0)

    def case(name, fn, predicate=None, refusal=None, kind="qualification"):
        require(name == CASE_ORDER[len(results)], "predeclared case order")
        WORK["cases_attempted"] += 1
        try:
            value = fn()
        except ValueError as error:
            if refusal is None or refusal not in str(error):
                raise
            result = dict(name=name, kind=kind, passed=True, refused=True,
                          error_type=type(error).__name__, reason=str(error))
        else:
            require(refusal is None and predicate(value), "predeclared finite case assertion: "+name)
            result = dict(name=name, kind=kind, passed=True, refused=False, value=value)
        WORK["cases_passed"] += 1
        results.append(result); emit(result)

    def build_actual():
        built["actual"] = build_prefix_cover(*args())
        return cover_summary(built["actual"])

    yes = lambda x: (x["record"]["status"] == "CERTIFIED_SINGLE_PREFIX" and
        x["record"]["evaluated_keys"] == ["copy_video4"] and
        len(x["record"]["dominance_edges"]) == 14 and
        x["record"]["authority"] == "DENY_ALL")
    fallback = lambda x: (x["record"]["status"] == "KEEP_ORIGINAL_FIVE" and
        x["record"]["evaluated_keys"] == ["copy_video"+str(k) for k in range(5)] and
        x["record"]["dominance_edges"] == [] and not x["record"]["unique_generation_plan_certified"])
    case("original_real_law", build_actual, yes, kind="original_committed_empirical_law")
    case("exact_cover_readback", lambda: cover_summary(validate_prefix_cover(built["actual"], *args())), yes)
    case("singleton_graph", lambda: graph_summary(encode_prefix_group(
        query, law, scope, proof_text, old_generation, new_generation, base, built["actual"], plans)),
        lambda x: x["plan_keys"] == ["copy_video4"] and x["actions"] == 8)

    def synthetic(name, videos):
        changed = replace(law, generation=digest(dict(schema="hepta.prefix-synthetic-law.v1",
            original=law.generation, case=name)), video_losses=tuple(tuple(row) for row in videos))
        WORK["synthetic_base_builds_attempted"] += 1
        changed_base = original_build_cover(query, changed, scope, proof_text, old_generation)
        WORK["synthetic_base_builds_completed"] += 1
        value = build_prefix_cover(*args(base=changed_base, law=changed))
        built[name] = (changed, changed_base, value)
        return cover_summary(value)

    n = len(law.capture_ids)
    case("all_video_at_threshold", lambda: synthetic("boundary", [[Fraction(1, 32)]*4 for _ in range(n)]),
         yes, kind="synthetic_exact_f64_boundary")
    case("all_video_zero", lambda: synthetic("zero", [[Fraction(0)]*4 for _ in range(n)]),
         yes, kind="synthetic_exact_f64_boundary")
    above = [list(row) for row in law.video_losses]
    above[0][0] = Fraction.from_float(math.nextafter(1/32, math.inf))
    case("one_word_above_threshold", lambda: synthetic("above", above), fallback,
         kind="synthetic_next_binary64_word")
    case("all_video_one", lambda: synthetic("one", [[Fraction(1)]*4 for _ in range(n)]),
         fallback, kind="synthetic_unit_boundary")
    fail_law, fail_base, fail_cover = built["one"]
    case("fallback_five_graph", lambda: graph_summary(encode_prefix_group(
        query, fail_law, scope, proof_text, old_generation, new_generation, fail_base, fail_cover, plans)),
        lambda x: x["plan_keys"] == ["copy_video"+str(k) for k in range(5)] and x["actions"] == 40)

    changed = built["actual"].record()
    changed["prefix_bounds"]["margins"][0]["strict_generation_advantage_lower"][0] = "0"
    case("changed_prefix_margin", lambda: validate_prefix_cover(PrefixCover(canonical(changed)), *args()),
         refusal="complete prefix proof exact recomputation")
    changed = built["actual"].record(); changed["evaluated_keys"] = ["copy_video0"]
    case("changed_evaluated_keys", lambda: validate_prefix_cover(PrefixCover(canonical(changed)), *args()),
         refusal="complete prefix proof exact recomputation")
    case("wrong_new_generation", lambda: build_prefix_cover(*args(new="0"*64)),
         refusal="new runtime generation differs")
    case("wrong_original_generation", lambda: build_prefix_cover(*args(old="0"*64)),
         refusal="original frozen Copy5 runtime")
    reduced = replace(query, remaining=(query.remaining[0]-1, *query.remaining[1:]))
    case("missing_full_budget", lambda: build_prefix_cover(*args(query=reduced)),
         refusal="fresh full-capacity paid query")

    def bad_limit():
        try:
            replace(query, maximum_operations=31)
        except ValueError:
            WORK["constructor_refusals"] += 1
            raise
    case("invalid_operation_limit", bad_limit, refusal="fresh setup plus one two-ticket decision")
    case("changed_storage_text", lambda: build_prefix_cover(*args(proof=proof_text+" ")),
         refusal="recomputed original storage table")
    changed_plans = deepcopy(plans); changed_plans[-1]["steps"][0]["fee_rate_ticks"] += 1
    case("changed_actual_fee", lambda: build_prefix_cover(*args(plans=changed_plans)),
         refusal="original complete plan bytes")
    case("missing_physical_plan", lambda: build_prefix_cover(*args(plans=plans[:-1])),
         refusal="bounded complete physical catalog")
    changed_base_record = base.record()
    changed_base_record["omitted"][0]["strict_generation_advantage_lower"][0] = "0"
    changed_base = DominanceCover(canonical(changed_base_record))
    case("changed_original_margin", lambda: build_prefix_cover(*args(base=changed_base)),
         refusal="all analytic cover fields recomputed")
    case("substituted_law_lineage", lambda: build_prefix_cover(*args(law=replace(law, generation="f"*64))),
         refusal="all analytic cover fields recomputed")
    d, upper = fixed_problem(query)
    copies = deepcopy(plans[10:])
    for k, plan in enumerate(copies):
        for step in plan["steps"]:
            step["fee_rate_ticks"] = 10_000_000_000//32 if k == 4 else 0
    case("hypothetical_fee_reversal", lambda: prefix_bounds(copies, d, upper),
         lambda x: not x["all_four_strictly_positive"] and x["authority"] == "DENY_ALL",
         kind="kernel_only_hypothetical_prices_not_original_catalog")
    copies = deepcopy(plans[10:]); copies[0]["steps"][0]["fee_rate_ticks"] = -1
    case("negative_fee_refusal", lambda: prefix_bounds(copies, d, upper),
         refusal="actual or hypothetical in-domain slot fee")
    case("reversed_derivative_bounds", lambda: prefix_bounds(deepcopy(plans[10:]), Fraction(1), Fraction(1, 2)),
         refusal="exact inverse derivative bounds")
    require(query.identity() == original_query_digest and digest(plans) == original_plans_digest,
            "original query and full catalog stayed unchanged")
    require([row["name"] for row in results] == list(CASE_ORDER), "all fixed cases completed")
    return results
