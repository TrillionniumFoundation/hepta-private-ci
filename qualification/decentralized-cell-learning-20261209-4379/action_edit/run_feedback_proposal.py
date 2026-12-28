"""One frozen proposal on an already exposed recorded feedback workload."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

from q24_policy_lp import Q, native_integer_reference, solve_proposal


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    data = json.loads(Path(args.input).read_text())
    profile = json.loads(Path(args.profile).read_text())
    head = profile["router"]
    if data["expert_order"] != ["A", "B"] or head["action_width"] != 2:
        raise ValueError("unexpected fixed routing roster")
    rows = data["splits"]["router_fit"] + data["splits"]["router_select"]
    if len(rows) != 16 or len({r["episode"]["episode_id"] for r in rows}) != 16:
        raise ValueError("unexpected frozen workload")
    target_id = "router_select-sql_counts-01"
    target_rows = [r for r in rows if r["episode"]["episode_id"] == target_id]
    if len(target_rows) != 1 or target_rows[0]["success"] != [False, True]:
        raise ValueError("feedback identity/result drift")
    if data["encoder_digest"] != profile["encoder_digest"]:
        raise ValueError("encoder drift")
    features = np.array([r["features_q24"] for r in rows], dtype=np.float64) / Q
    if features.shape != (16, head["input_width"]):
        raise ValueError("feature shape drift")
    # The entire cohort was already exposed. No labels enter this fixed selector.
    variance = np.var(features, axis=0)
    selected = sorted(sorted(range(head["input_width"]), key=lambda k: (-variance[k], k))[:31])
    mask = [{"kind": "feature", "index": k} for k in selected] + [{"kind": "bias"}]
    tolerance, margin = Q // 4, Q // 256
    guards, targets, index, observations = [], [], [], []
    parent_success = 0
    for row in rows:
        episode_id = row["episode"]["episode_id"]
        request_id = episode_id
        before = native_integer_reference(head, row["features_q24"])
        if before["unique_action"] is None:
            raise ValueError("parent policy is not strict unique on all declared inputs")
        parent_success += row["success"][before["unique_action"]]
        observation = {"request_id": request_id, "features_q24": row["features_q24"]}
        observations.append(observation)
        if episode_id == target_id:
            targets.append({**observation, "action_index": 1, "minimum_margin_q24": margin})
        else:
            guards.append({**observation, "maximum_logit_change_q24": tolerance})
        index.append({"request_id": request_id, "episode": row["episode"],
                      "old_success_by_expert": row["success"], "old_calls_by_expert": row["calls"],
                      "feedback_role": "target" if episode_id == target_id else "guard",
                      "parent_action": before["unique_action"], "parent_logits_q24": before["action_logits_q24"]})
    protocol = {
        "schema": "hepta-q24-recorded-feedback-proposal-v1",
        "source_input_sha256": digest(args.input), "source_profile_sha256": digest(args.profile),
        "source_files": {Path(__file__).name: digest(__file__), "q24_policy_lp.py": digest(Path(__file__).with_name("q24_policy_lp.py"))},
        "parent_head_digest": head["expected_head_digest"], "encoder_digest": profile["encoder_digest"],
        "generation": profile["generation"], "mask": mask,
        "mask_selection": "31 largest variances across the 16 previously exposed feature vectors, index tie-break; plus bias",
        "target_feedback_episode": target_id, "guard_count": 15, "target_count": 1,
        "guard_maximum_logit_change_q24": tolerance, "target_minimum_margin_q24": margin,
        "scope": "Retrospective assimilation of one recorded failure; all 16 states previously exposed. No fresh holdout, user cohort, source authentication or reward claim.",
        "candidate_attempts": 1, "solver_seconds_limit": 30,
        "native_materialization_and_cold_replay_required": True,
        "new_teacher_calls": 0, "new_environment_executions": 0,
        "parent_recorded_success": parent_success, "recorded_oracle_success": sum(any(r["success"]) for r in rows),
    }
    write(out / "PROTOCOL.json", protocol)
    write(out / "CASE_INDEX.json", index)
    write(out / "OBSERVATIONS_BODY.json", {"observations": observations})
    report = {"protocol_sha256": digest(out / "PROTOCOL.json"), "python": sys.version,
              "preproposal_reference_head_forwards": 16, "completed": False}
    try:
        plan, numerical = solve_proposal(head, mask, guards, targets)
        report["numerical"] = numerical
        if plan is not None:
            request = {"schema": "hepta.native.masked-cell-head-edit.v1",
                       "encoder_digest": profile["encoder_digest"], "generation": profile["generation"],
                       "parent": head, "plan": plan, "guards": guards, "targets": targets}
            write(out / "REQUEST.json", request)
            report["request_sha256"] = digest(out / "REQUEST.json")
        report["completed"] = True
    except Exception as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    report["total_wall_seconds"] = time.perf_counter() - start
    write(out / "PROPOSAL_RESULT.json", report)
    print(json.dumps({"completed": report["completed"], "outcome": report.get("numerical", {}).get("outcome"),
                      "error": report.get("error"), "request_sha256": report.get("request_sha256"),
                      "total_wall_seconds": report["total_wall_seconds"]}, sort_keys=True))
    return 0 if report["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
