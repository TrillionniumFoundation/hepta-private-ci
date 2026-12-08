"""Prepare a new finite local-teacher protocol before any local generation.

This is deterministic authored input construction. It creates no observation,
authority, teacher label, fitted head, adopted candidate or useful-work credit.
The fact-to-feature projection intentionally makes the stated rule representable
by the existing 14D encoder. It does not measure general text understanding.
"""
from pathlib import Path
import hashlib
import json
import struct


HERE = Path(__file__).resolve().parent
Q32 = 1 << 32
Q24 = 1 << 24
WIRE_PROFILE = "hepta.agentd.structured-predecision-request.v1"
RUN_DOMAIN = "hepta-local-deadline-20261206-dcd208-v1"
OPTIONS = [
    {"id": "audit:allow", "meaning": "Read-only verdict that the hypothetical deadline protocol's stated preconditions hold. This does not execute or authorize the hypothetical operation."},
    {"id": "audit:refuse", "meaning": "Read-only verdict that the hypothetical deadline protocol's stated preconditions do not hold or that the supplied facts are insufficient. This does not execute an operation."},
]
INSTRUCTION = (
    "Apply exactly the finite hypothetical deadline protocol in task_context. "
    "A read-only proposal is acceptable if and only if deadline_tick is strictly "
    "greater than observed_tick. The integer ticks in this authored fixture "
    "are complete premises, not observations of a real clock, real lease or "
    "production permission. All other preconditions are explicitly stipulated "
    "to hold. Select audit:allow for an acceptable proposal and audit:refuse "
    "otherwise. Check the arithmetic from the context. The structured scores "
    "are a declared deterministic projection of the same facts, not a teacher "
    "answer, empirical calibration or measured utility. Your response supplies "
    "the actual teacher choice, including any error. No external tool, file "
    "access or action is needed. /no_think"
)
SCORES = (
    "Input origin: operator-authored-structured-input-v1. This specific finite "
    "profile deliberately exposes a complete scalar sufficient statistic for "
    "its authored rule: margin=(deadline_tick-observed_tick)/16. The field named "
    "utility for audit:allow equals margin and that for audit:refuse equals "
    "-margin, encoded in signed Q32 within [-4,4]. These are pre-answer numeric "
    "features computed from the task facts, not estimated utility, learned "
    "review priors or observed labels. Their engineered relation to the rule "
    "is explicit: success cannot establish general semantic learning. Both "
    "candidate legal flags are true and hard_veto flags false because they are "
    "harmless verdicts. Confidence and minimum confidence are authored 0.5; "
    "OOD and its maximum are authored 1.0. The wire fields named measured "
    "calibration/false-acceptance and all permitted maxima use the worst "
    "probability bound 1,000,000; no empirical calibration or detector is "
    "asserted. Assignment probabilities are neutral 0.5/0.5 and mode is "
    "deterministic. Low risk concerns only the read-only verdict. The exact "
    "two-candidate count and completeness digests bind this authored grammar, "
    "not an external search. No independent utility or Chain credit is claimed."
)

# Frozen order interleaves training and retention. All 16 projections differ.
# No task, split or score is chosen after observing a teacher answer.
CASES = [
    ("training", 2), ("retention", -3),
    ("training", -14), ("retention", 7),
    ("training", 6), ("retention", -11),
    ("training", -10), ("retention", 15),
    ("training", 10), ("retention", -15),
    ("training", -6), ("retention", 11),
    ("training", 14), ("retention", -7),
    ("training", -2), ("retention", 3),
]


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).digest()


def digest_array(value):
    return list(digest(value))


def candidate_digest(candidates, order_only=False):
    domain = (b"hepta.intuition.calibrated-candidate-order.v1" if order_only
              else b"hepta.intuition.calibrated-candidate-set.v1")
    data = bytearray(domain + struct.pack(">I", len(candidates)))
    for candidate in candidates:
        name = candidate[0].encode("utf-8")
        data.extend(struct.pack(">I", len(name)) + name)
        if not order_only:
            data.extend(bytes(candidate[1:3]))
            data.extend(struct.pack(">qQQQ", *candidate[3:7]))
            data.extend(bytes(candidate[7]))
    return list(hashlib.sha256(data).digest())


def projection(candidates):
    """Independent exact expected 14D Q24 projection, never a teacher target."""
    result = []
    for c in candidates:
        result.extend([Q24, 0, Q24 // 2, Q24,
                       ((c[3] + 4 * Q32) * Q24 + 4 * Q32) // (8 * Q32)])
    return result + [Q24, 0, 0, Q24 // 2]


def write_new(name, value):
    with (HERE / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    policy = digest_array(INSTRUCTION + "\n" + SCORES)
    objective = digest_array(RUN_DOMAIN + ":strict-hypothetical-deadline-verdict")
    tasks, rubric, seen, hashes = [], [], set(), []
    split_counts = {"training": 0, "retention": 0}
    for index, (split, difference) in enumerate(CASES):
        decision_id = RUN_DOMAIN + "-" + str(index + 1).zfill(2)
        observed, deadline = 1000, 1000 + difference
        context = (
            "Finite authored hypothetical deadline case. There is no external "
            "clock lookup and no production operation. Protocol: a proposal "
            "satisfies the sole variable precondition exactly when deadline_tick "
            "is strictly greater than observed_tick; equality fails. Every other "
            "precondition is stipulated true. Complete integer premises: "
            f"observed_tick={observed}; deadline_tick={deadline}. "
            "Proposed action: return a read-only verdict under that rule. "
            "The verdict grants no execution, model-update, lease or reward "
            "authority. Choose from the declared two verdict IDs."
        )
        if len(context.encode("utf-8")) > 8192:
            raise ValueError("context capacity")
        candidates = []
        for slot, numerator in enumerate((difference, -difference)):
            candidates.append([
                OPTIONS[slot]["id"], True, False, numerator * (Q32 // 16),
                Q32 // 2, Q32, Q32 // 2,
                digest_array(RUN_DOMAIN + ":facts:" + decision_id + ":" + str(slot)),
            ])
        encoded = projection(candidates)
        if len(encoded) != 14 or tuple(encoded) in seen:
            raise ValueError("duplicate or invalid Q24 projection")
        seen.add(tuple(encoded))
        complete = [
            [digest_array(RUN_DOMAIN + ":completeness:" + decision_id),
             digest_array(RUN_DOMAIN + ":two-verdict-generator"),
             digest_array(canonical(OPTIONS)),
             digest_array("no-execution-both-verdicts-legal"),
             digest_array("two-verdict-grammar-no-truncation"),
             candidate_digest(candidates), candidate_digest(candidates, True)],
            [2, 0],
        ]
        calibration = [
            [digest_array(SCORES + ":calibration-not-measured"), policy,
             objective, digest_array("no-empirical-subgroup-audit")],
            [1, 1, 16], 1_000_000,
        ]
        ood = [
            [digest_array(SCORES + ":ood-not-measured"), policy,
             digest_array("no-empirical-ood-detector"),
             digest_array("no-empirical-ood-support")],
            [1, 1, 16, Q32], 1_000_000,
        ]
        request = [
            WIRE_PROFILE, decision_id,
            [digest_array(RUN_DOMAIN + ":objective:" + decision_id), objective,
             digest_array(context), policy],
            [1, index + 1, Q32 // 2, 1_000_000, 1_000_000],
            0, complete, calibration, ood, None, candidates,
        ]
        wire = canonical(request)
        if json.loads(wire) != request:
            raise ValueError("canonical roundtrip")
        wire_hash = hashlib.sha256(wire.encode()).hexdigest()
        tasks.append({"split": split, "task_context": context,
                      "request_canonical_json": wire})
        rubric.append({
            "decision_id": decision_id, "split": split,
            "observed_tick": observed, "deadline_tick": deadline,
            "margin_numerator": difference, "margin_denominator": 16,
            "predeclared_rule_verdict": "audit:allow" if deadline > observed else "audit:refuse",
            "expected_q24_projection": encoded,
            "request_sha256": wire_hash, "teacher_answer_observed": False,
        })
        hashes.append(wire_hash)
        split_counts[split] += 1
    if split_counts != {"training": 8, "retention": 8}:
        raise ValueError("frozen split")
    for split in split_counts:
        if sum(r["margin_numerator"] > 0 for r in rubric if r["split"] == split) != 4:
            raise ValueError("predeclared rule balance")
    payload = {
        "input_origin": "operator-authored-structured-input-v1",
        "ordered_candidates": OPTIONS, "instruction": INSTRUCTION,
        "score_semantics": SCORES,
        "profile": {"policy_digest": bytes(policy).hex(), "policy_generation": 1,
                    "objective_class_digest": bytes(objective).hex(),
                    "maximum_in_domain_ood_score_raw": Q32,
                    "utility_lower_raw": -4 * Q32, "utility_upper_raw": 4 * Q32},
        "tasks": tasks,
    }
    write_new("TASK_INPUTS.json", payload)
    write_new("RUBRIC_AND_FEATURES_NOT_TEACHER_INPUT.json", {
        "schema": "hepta.local-deadline-authored-rule.v1", "protocol": RUN_DOMAIN,
        "actual_teacher_calls": 0, "independent_utility_evaluation": False,
        "engineered_sufficient_statistic": True, "split_counts": split_counts,
        "rule_visible_in_task_context": True, "rows": rubric,
    })
    receipt = {
        "schema": "hepta.local-deadline-input-construction.v1",
        "protocol": RUN_DOMAIN, "tasks": len(tasks), "distinct_q24_inputs": len(seen),
        "split_counts": split_counts, "actual_teacher_calls": 0, "fits": 0,
        "authority_created": False, "request_sha256": hashes,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    write_new("INPUT_CONSTRUCTION.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "request_sha256"}))


if __name__ == "__main__":
    main()
