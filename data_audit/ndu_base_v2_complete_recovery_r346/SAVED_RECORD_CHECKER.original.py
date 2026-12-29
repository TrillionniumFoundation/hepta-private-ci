"""Read saved BASE V2 records only. No import or replay of candidate code."""
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent
MEMBERS = ROOT / "members"
checks = []


def check(label, condition):
    checks.append({"label": label, "passed": bool(condition)})
    if not condition:
        raise AssertionError(label)


def load(name):
    return json.loads((MEMBERS / name).read_text())


receipt = json.loads((ROOT / "READ_RECOVERY.json").read_text())
for row in receipt["members"]:
    body = (MEMBERS / row["filename"]).read_bytes()
    check("member:" + row["filename"], len(body) == row["bytes"] and
          hashlib.sha256(body).hexdigest() == row["sha256"])
q = load("results/QUALIFICATION.json")
p = load("results/PARTIAL.json")
r = load("RUN_RECEIPT.json")
freeze_path = "source/experiments/multimodal_output_portfolio/baseline_preserving_memory_20261229/SOURCE_FREEZE.json"
freeze = load(freeze_path)
for name, digest in freeze["scientific_sources"].items():
    check("freeze:" + name, hashlib.sha256((MEMBERS / "source" / name).read_bytes()).hexdigest() == digest)
check("whole-freeze-binding", hashlib.sha256((MEMBERS / freeze_path).read_bytes()).hexdigest() == q["source_freeze_sha256"] == p["source_freeze_sha256"] == r["source_freeze_sha256"])
check("partial-case-body-exact", p["cases"] == q["cases"])
check("partial-two-completed-baselines-exact-prefix", p["baselines"] == q["baselines"][:2])
check("partial-status-preserved", p["completed"] is False and p["all_passed"] is False)
check("qualification-completed", q["completed"] is True and q["all_passed"] is True)
check("record-count", len(q["cases"]) == 46)
check("group-count", dict(collections.Counter(x["group"] for x in q["cases"])) == q["group_records"])
check("individual-case-count", sum(len(x["cases"]) if x["group"] == "admission" else 1 for x in q["cases"]) == q["total_individual_cases"] == 52)
check("explicit-scope", all(q[k] == 0 for k in ["training_steps", "optimizer_steps"]) and all(q[k] is False for k in ["learned_controller", "ndu_solver_used", "natural_quality_evaluated"]))
for b in q["baselines"]:
    check("baseline-weight-preserved:" + str(b["seed"]), b["parameter_sha256_before"] == b["parameter_sha256_after"] and b["weights_unchanged"] is True and b["all_parameters_frozen"] is True and b["parameters"] == 25088)

events = []
groups = collections.defaultdict(list)
for i, c in enumerate(q["cases"]):
    label = f"case:{i}:{c['group']}:{c['seed']}"
    check(label + ":passed", c["passed"] is True)
    group = c["group"]
    if group == "short":
        check(label + ":all-steps", len(c["tokens"]) == len(c["steps"]) and all(s["index"] == k and s["logit_error"] == 0 and s["cache_error"] == 0 for k, s in enumerate(c["steps"])))
        check(label + ":optional-zero", c["memory_constructions"] == c["memory_forwards"] == 0 and c["original_result_object_preserved"] is True)
        ev = [s["event"] for s in c["steps"]]
        groups[group].append({"case": i, "tokens": len(c["tokens"]), "one_shot_logit_error": c["one_shot_vs_stream_logit_error"], "one_shot_cache_error": c["one_shot_vs_stream_cache_error"]})
    elif group == "generation":
        direct, wrapped = c["direct"], c["wrapped"]
        check(label + ":same-output-and-rng", direct["tokens"] == wrapped["tokens"] and direct["rng_sha256"] == wrapped["rng_sha256"])
        check(label + ":same-all-step-data", len(direct["trace"]) == len(wrapped["trace"]) == 16 and all({k: v for k, v in x.items() if k != "event"} == {k: v for k, v in y.items() if k != "event"} for x, y in zip(direct["trace"], wrapped["trace"])))
        check(label + ":optional-zero", direct["memory_constructions"] == wrapped["memory_constructions"] == direct["memory_forwards"] == wrapped["memory_forwards"] == 0)
        ev = [s["event"] for s in wrapped["trace"]]
        groups[group].append({"case": i, "sampling": c["sampling"], "seed": c["rng_seed"], "prompt_tokens": len(c["prompt"]), "generated_tokens": 16, "same_all_step_cache_logits_rng": True})
    elif group == "switch":
        check(label + ":all-steps", len(c["trace"]) == len(c["tokens"]) == len(c["actions"]) == 12 and all(s["index"] == k and s["passed"] is True and s["logit_error"] == s["fast_cache_error"] == s["memory_cache_error"] == 0 and s["cache_storage_disjoint"] is True and s["base_skipped_optional_cache_unchanged"] is True and s["global_rng_unchanged"] is True for k, s in enumerate(c["trace"])))
        check(label + ":optional-positions", c["memory_consumed_positions"] == [k for k, a in enumerate(c["actions"]) if a == "MEMORY"] and c["memory_sees_inactive_tokens"] is False)
        check(label + ":fixed-parameter-scope", c["controller_parameters"] == 0 and c["optional_parameters_frozen"] is True and c["combined_model_parameters"] == 35712)
        ev = [s["event"] for s in c["trace"]]
        groups[group].append({"case": i, "memory_positions": c["memory_consumed_positions"], "active_logit_change": c["max_active_logit_change"], "calls": c["memory_calls"]})
    elif group == "fault":
        check(label + ":baseline-prefix-preserved", len(c["trace"]) == 3 and all(s["logit_error"] == s["cache_error"] == 0 and s["original_object"] is True for s in c["trace"]))
        ev = [s["event"] for s in c["trace"]]
        if c["kind"] == "budget":
            check(label + ":guard-before-optional", c["guard_rejected_before_call"] is True and c["optional_forward_calls_observed"] == c["memory_constructions_attempted"] == c["memory_forward_attempts"] == 0)
        else:
            check(label + ":one-fault-no-retry", c["optional_retry_rejected_before_call"] is True and ev[0]["optional_charge_retained"] is True and ev[0]["outcome"] == "explicit_base_fallback")
        groups[group].append({"case": i, "kind": c["kind"], "optional_attempts": c["memory_forward_attempts"], "init_attempts": c["memory_constructions_attempted"], "first_charge": ev[0]["charged"]})
    elif group == "baseline_failure":
        ev = [c["first_event"], c["failure_event"]]
        check(label + ":failed-closed", c["cache_invalidated"] is True and c["fallback_returned"] is False and c["ledger"]["terminated"] is True and all(x["rejected"] is True and x["ledger_unchanged"] is True and x["calls_unchanged"] is True for x in c["retries"]))
        check(label + ":failed-prefix-retained", c["actual_baseline_forwards"] == c["baseline_attempts"] == 2 and c["memory_constructions"] == c["memory_forwards"] == 0 and c["ledger"]["base_completed_tokens"] == 1 and c["first_cache_sha256"] != c["failed_completed_cache_sha256"])
        groups[group].append({"case": i, "actual_forwards": 2, "successfully_published": 1, "remaining": c["ledger"]["remaining"], "first_error": c["exception"]})
    else:
        check(label + ":admission-menu", group == "admission" and len(c["cases"]) == 7 and all(x["passed"] is True for x in c["cases"]))
        ev = []
        groups[group].append({"case": i, "cases": c["cases"]})
    for k, event in enumerate(ev):
        check(label + f":event:{k}:exact-ledger", event["budget_before"] - event["charged"] == event["remaining"] and event["remaining"] >= event["base_reserve"] >= 0)
        if k:
            check(label + f":event:{k}:continuity", ev[k - 1]["remaining"] == event["budget_before"] and ev[k - 1]["position_after"] + event["inputs"] == event["position_after"])
        events.append({"case": i, "index": k, **event})
    if ev:
        end = c["wrapped"]["ledger"] if group == "generation" else c["ledger"]
        check(label + ":final-ledger", end["remaining"] == ev[-1]["remaining"] and end["consumed_inputs"] == ev[-1]["position_after"])

view = json.loads((ROOT / "QUALIFICATION.rows.json").read_text())
def decode(x):
    if isinstance(x, list):
        if x[0] == "L":
            return [decode(v) for v in x[1:]]
        if x[0] == "H":
            return view["hash_dictionary"][x[1]]
        return dict(zip(view["key_schemas"][int(x[0][1:])], [decode(v) for v in x[1:]]))
    return x
check("full-lossless-reading-view-inverse", decode(view["document"]) == q)
out = {"schema": "saved-base-v2-independent-content-review.v1", "checks": checks,
       "checks_count": len(checks), "all_checks_passed": True, "events": len(events),
       "event_outcomes": dict(collections.Counter(x["outcome"] for x in events)),
       "cases": len(q["cases"]), "individual_cases": 52, "groups": groups,
       "partial_is_full_case_prefix_but_not_final_status": True,
       "new_H": 0, "new_model_forward": 0, "new_qualification_entry": 0,
       "scope": "Byte identity, saved fields and exact integer ledger joins only; no scientific replay or natural quality conclusion."}
(ROOT / "SAVED_RECORD_CHECKS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({k: v for k, v in out.items() if k not in ("checks", "groups")}, ensure_ascii=False))
