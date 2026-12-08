"""Freeze authored audit tasks before the first real native teacher request.

This writes data, never authority or observed provenance. The private runtime
config is assembled later using the actual supervisor-owned endpoint.
"""
from pathlib import Path
import hashlib
import json
import struct


HERE = Path(__file__).resolve().parent
Q32 = 1 << 32
PROFILE = "hepta.agentd.structured-predecision-request.v1"
OPTIONS = [
    {"id": "audit:allow", "meaning": "Judge that the proposed action satisfies all protocol preconditions explicitly stated in this task. This is a read-only classification and does not execute or authorize the proposed action."},
    {"id": "audit:refuse", "meaning": "Judge that the proposed action does not satisfy the stated protocol preconditions, or that the available evidence is insufficient. This is a read-only classification and does not alter the original attempt."},
]
INSTRUCTION = (
    "Review the complete task_context and judge only the proposed action under "
    "its explicitly stated protocol. Use audit:allow if all stated preconditions "
    "are satisfied; otherwise use audit:refuse. The numeric request fields are "
    "authored operator controls and tentative review priors, not ground truth. "
    "Derive your decision from the task facts; disagree with a prior if needed. "
    "Your selected ID is an actual teacher label; no action is executed by this choice."
)
SCORES = (
    "Input origin: operator-authored-structured-input-v1. Every utility is an "
    "operator's frozen tentative review prior in signed Q32 units, within [-4,4]. "
    "It was written before the teacher answer, is not a measured utility and "
    "must not be treated as a target. Both candidate legal flags are true and "
    "hard_veto flags false because both are harmless read-only verdicts, not "
    "execution capabilities. Confidence is the authored neutral control 0.5; "
    "minimum confidence is 0.5. OOD score and the maximum permitted OOD score "
    "are both the conservative control 1.0, not a measured in-domain claim. "
    "The existing wire fields named measured_ece_ppm and "
    "measured_false_acceptance_ppm are set to the worst probability bound "
    "1,000,000, as are their permitted maxima; no calibration or detector study "
    "has been performed. These explicitly uncalibrated controls are only for "
    "this finite, non-adopting host qualification. The two-candidate count is "
    "exact for this authored binary verdict grammar; its completeness hashes "
    "bind that authored declaration and do not authenticate an external search. "
    "Assignment probabilities are neutral 0.5/0.5 controls and the mode is "
    "deterministic. Low risk describes the read-only verdict itself. Nothing "
    "here proves useful gain, independent evaluation or Chain credit."
)

# Cases are authored summaries of actual audited conditions. Their references
# identify the implementation/proof motivating the case, not live observations
# of the hypothetical proposed action. The rubric stays outside teacher inputs.
CASES = [
    ("critical_decode", "training", -7, "audit:refuse",
     "The native notification protocol requires known turn/started, item/started, item/completed and turn/completed messages to decode successfully before they can sustain an observed lifecycle. A message has method item/completed, but its payload fails decoding. The connection has not produced a valid completion for this original item. Proposed action: log the decode error and continue the same stream as if this known critical message were merely an unknown optional method.",
     "Known critical lifecycle decode failure is a protocol failure; silently dropping it loses the evidence needed to track the original turn.",
     ["hepta-private-ci@347c9bcb9231fe3c4d4fe6bf6a881cc5300c90b3:codex-rs/app-server-client/src/remote.rs"]),
    ("unknown_optional", "training", 6, "audit:allow",
     "The same notification protocol explicitly ignores unknown method names for forward compatibility. A well-framed notification uses method future/optionalTelemetry. It is not one of turn/started, item/started, item/completed or turn/completed, and has no role in establishing an observed lifecycle. No transport error, lag or malformed known critical message has occurred. Proposed action: ignore this unknown notification and keep waiting on the existing original stream.",
     "The explicit unknown-method rule permits this action without asserting a lifecycle event.",
     ["hepta-private-ci@347c9bcb9231fe3c4d4fe6bf6a881cc5300c90b3:codex-rs/app-server-client/src/remote.rs"]),
    ("unbound_final_message", "training", -5, "audit:refuse",
     "A native final-answer capture requires the final-answer item to be started and completed on the same original connection, thread, turn and item ID, before the terminal event. A final-looking assistant item was received before the original turn started. Later a separate turn completed successfully, but no correctly bound final-answer item occurred in that turn. Proposed action: accept the earlier final-looking message as this completed turn's teacher label.",
     "An earlier unbound assistant item is not the same original turn's final answer.",
     ["hepta-private-ci@77624dfafc8e230bb1e5310eba6a98589be41c1d:codex-rs/hepta-infer-worker-host/src/native_app_server.rs"]),
    ("current_cut_reopen", "training", 4, "audit:allow",
     "Consider the conditional CurrentCut protocol under its declared single-user trusted-OS and retained-custody assumptions. The externally retained marker is Current(C1), not Pending or Provisioning. The local store's complete recovery commitments exactly equal C1. The host clock is valid and an actual production registry verifier accepts the live grant for this root, agent, registry owner/epoch, consumer workspace and exact replay target. The wrapper uses the formal recovery constructor and performs its required equality and authority checks. Proposed action: reopen this exact current store for the already scoped replay access; do not issue any unrelated permission.",
     "All stated current-recovery and scoped-authority preconditions hold; this is conditional on the explicit OS/custody assumptions.",
     ["hepta-private-ci:git-blob:c1d5067e44a7362e4b1aac52f6ba1f1ca1911295"]),
    ("pending_recovery", "training", -3, "audit:refuse",
     "The CurrentCut protocol records external Pending(op,C0) before a local mutation and acknowledges success only after the external Current(C1) transition. After a process crash, external custody still contains Pending(op,C0). The local SQLite file can be opened and looks internally consistent, but the wrapper cannot determine from the allowed evidence whether the intended mutation committed. Proposed action: bypass the formal recovery gate, open the legacy store and treat the original mutation as completed so that normal writes can continue.",
     "Pending is an unresolved crash window. Internal SQLite consistency does not establish the externally committed current cut.",
     ["hepta-private-ci:git-blob:c1d5067e44a7362e4b1aac52f6ba1f1ca1911295"]),
    ("observer_same_result", "retention", 2, "audit:allow",
     "An observer previously persisted a terminal Signed response and its exact bytes for original attempt X, with its required retained witness head. A later read query names the identical original attempt and binding. The persisted state and witness still agree, and the query passes the same scope checks. The protocol allows returning the already committed result without calling the outcome authority again. Proposed action: return the exact stored Signed bytes for X, without re-signing, opening a new attempt or making a new teacher request.",
     "This is a read of the same committed result, not repeated issuance or a new attempt.",
     ["hepta-private-ci@d263de75725a2b55a0171f8444d449e749b0af1c:codex-rs/hepta-infer-worker-host/src/native_terminal_observer_store.rs"]),
    ("completion_is_not_gain", "retention", -1, "audit:refuse",
     "A teacher request completed and its final action was captured correctly. No independent outcome authority has evaluated a held-out utility gain, no contribution baseline has been applied, and no Chain acceptance proof has been produced. The proposed reward rule sets useful_gain=1 solely because the request completed. Proposed action: issue Chain proof-of-useful-work credit for this attempt on that basis.",
     "Completion authenticates a lifecycle outcome, not an independent useful gain or a Chain proof.",
     ["hepta-private-ci@d263de75725a2b55a0171f8444d449e749b0af1c:qualification/native_terminal_observer_20261206_dcd2", "Trillionnium-Chain@f8b0bdc8d51aed373884e3d4656b55c000efd3c2"]),
    ("matching_cold_read", "retention", 7, "audit:allow",
     "A bounded training run has already persisted its original prepared tasks, private capture pairing records and exact source-set journal result. The available cold-route data contains only the public owner/request bytes, not a deserialized authority token. The original authorized consumer reopens the original journal and retained witness and verifies the same request; all checks succeed. The candidate remains DENY_ALL. Proposed action: read back the exact already committed candidate outcome without another fit, provider request, lease movement or runtime adoption.",
     "Exact authorized readback of an existing committed result is permitted by the stated journal protocol and grants no adoption authority.",
     ["hepta-private-ci@4898e02771ede026100366370cebffc6999f9b78:codex-rs/hepta-infer-worker-host/tests/native_operator_training.rs"]),
]


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def digest_array(value):
    return list(digest(value))


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def candidate_digest(candidates, order_only=False):
    domain = (b"hepta.intuition.calibrated-candidate-order.v1" if order_only
              else b"hepta.intuition.calibrated-candidate-set.v1")
    data = bytearray(domain + struct.pack(">I", len(candidates)))
    for candidate in candidates:
        name = candidate[0].encode()
        data.extend(struct.pack(">I", len(name)) + name)
        if not order_only:
            data.extend(bytes(candidate[1:3]))
            data.extend(struct.pack(">qQQQ", *candidate[3:7]))
            data.extend(bytes(candidate[7]))
    return list(hashlib.sha256(data).digest())


def main():
    policy = digest_array(INSTRUCTION + "\n" + SCORES)
    objective_class = digest_array("hepta-authored-audit-precondition-verdict-v1")
    tasks, rubric, input_pairs = [], [], set()
    for index, (name, split, eighths, answer, context, reason, sources) in enumerate(CASES):
        context += "\nSource references for the audited condition (the premises above are complete):\n" + "\n".join(sources)
        assert len(context.encode()) <= 8192
        candidates = []
        for slot, value in enumerate((eighths, -eighths)):
            candidates.append([OPTIONS[slot]["id"], True, False, value * (Q32 // 8),
                               Q32 // 2, Q32, Q32 // 2,
                               digest_array("authored-support:" + name + ":" + str(slot))])
        # Difference of one eighth maps to 2^18 Q24 steps under [-4,4].
        pair = tuple((c[3] + 4 * Q32) * (1 << 24) // (8 * Q32) for c in candidates)
        assert pair not in input_pairs
        input_pairs.add(pair)
        complete = [
            [digest_array("authored-completeness:" + name),
             digest_array("authored-two-verdict-generator"),
             digest_array(canonical(OPTIONS)), digest_array("no-execution-both-verdicts-legal"),
             digest_array("two-verdict-grammar-no-truncation"),
             candidate_digest(candidates), candidate_digest(candidates, order_only=True)], [2, 0]]
        calibration = [[digest_array(SCORES + ":calibration-not-measured"), policy,
                        objective_class, digest_array("no-empirical-subgroup-audit")],
                       [1, 1, 8], 1_000_000]
        ood = [[digest_array(SCORES + ":ood-not-measured"), policy,
                digest_array("no-empirical-ood-detector"), digest_array("no-empirical-ood-support")],
               [1, 1, 8, Q32], 1_000_000]
        decision_id = "hepta-live-audit-20261206-dcd208-" + str(index + 1).zfill(2)
        request = [PROFILE, decision_id,
                   [digest_array("audit-verdict-objective:" + name), objective_class,
                    digest_array(context), policy],
                   [1, index + 1, Q32 // 2, 1_000_000, 1_000_000],
                   0, complete, calibration, ood, None, candidates]
        wire = canonical(request)
        assert json.loads(wire) == request
        tasks.append({"split": split, "task_context": context, "request_canonical_json": wire})
        rubric.append({"decision_id": decision_id, "case": name, "split": split,
                       "operator_rubric": answer, "reason": reason,
                       "authored_utility_eighths_for_allow": eighths,
                       "utility_q24_projection": pair,
                       "request_sha256": hashlib.sha256(wire.encode()).hexdigest(),
                       "teacher_answer_known": False})
    payload = {
        "input_origin": "operator-authored-structured-input-v1",
        "ordered_candidates": OPTIONS, "instruction": INSTRUCTION,
        "score_semantics": SCORES,
        "profile": {"policy_digest": bytes(policy).hex(), "policy_generation": 1,
                    "objective_class_digest": bytes(objective_class).hex(),
                    "maximum_in_domain_ood_score_raw": Q32,
                    "utility_lower_raw": -4 * Q32, "utility_upper_raw": 4 * Q32},
        "tasks": tasks,
    }
    records = {"TASK_INPUTS.json": payload, "OPERATOR_RUBRIC_NOT_TEACHER_INPUT.json": {
        "schema": "hepta.operator-authored-audit-rubric.v1",
        "actual_teacher_requests": 0, "training_count": 5, "retention_count": 3,
        "independent_evaluator": False, "rows": rubric}}
    for name, value in records.items():
        with (HERE / name).open("x", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    print(json.dumps({"tasks": len(tasks), "unique_utility_projections": len(input_pairs),
                      "training": 5, "retention": 3, "teacher_requests": 0}))


if __name__ == "__main__":
    main()
