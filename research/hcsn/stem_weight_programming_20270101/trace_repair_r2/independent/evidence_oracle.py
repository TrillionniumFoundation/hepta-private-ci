"""Read-only failure projection binding against the previously audited raw trace."""
import base64
import math
from finite_oracle import bits, canonical, digest, integer, model, parse, require, step

TRACE = "474cf49fdd2aa39c095e0434c2ae7693a85e7a932bb57dd7bb2a799a0386e1b3"
PRIOR_AUDIT = "c1ebc5042cc44781cc8f2e3fd12887ea400263a009d0eb1163c8813984911348"
LABELS = ("observe", "act", "verify", "complete", "stop", "wait")
KEYS = ("owner_start", "observation_before", "owner_observe", "dispatch", "observation_after", "owner_feedback")


def pixels(observation):
    p = observation["lcd"]["pixels"]
    width, height = integer(p["width"], 1, 960), integer(p["height"], 1, 760)
    require(p["encoding"] == "row-major bits, least significant bit first", "pixel_encoding")
    raw = base64.b64decode(p["packed_base64"], validate=True)
    require(len(raw) == (width * height + 7) // 8 and digest(raw) == p["sha256"], "pixel_identity")
    require(not width * height % 8 or raw[-1] >> (width * height % 8) == 0, "pixel_padding")
    return width, height, raw


def audit_evidence(parent_raw, contract, evidence_raw, trace_raw):
    require(type(trace_raw) is bytes and 0 < len(trace_raw) <= 2_000_000, "trace_bound")
    require(digest(trace_raw) == TRACE == contract["trace_sha256"], "trace_identity")
    require(digest(evidence_raw) == contract["evidence_sha256"], "evidence_identity")
    evidence = parse(evidence_raw)
    require(evidence["schema"] == "hepta.object-task.failure-evidence.v1" and evidence["trace_sha256"] == TRACE, "evidence_schema")
    parent, _ = model(parent_raw)
    require(evidence["parent_model_id"] == parent["identity"] == contract["parent_model_id"], "evidence_parent_model")
    require(evidence["parent_program_id"] == digest(canonical(parent["program"])) == contract["parent_program_id"], "evidence_parent_program")
    indexes, hashes = evidence["source_lines"], evidence["source_line_sha256"]
    require(set(indexes) == set(hashes) == set(KEYS), "source_line_fields")
    lines = trace_raw.splitlines(keepends=True)
    require(len(set(indexes.values())) == len(KEYS), "distinct_source_lines")
    records = {}
    for key in KEYS:
        index = integer(indexes[key], 1, len(lines))
        raw = lines[index - 1]
        require(raw.endswith(b"\n") and digest(raw) == hashes[key], "source_line_identity:" + key)
        row = parse(raw)
        operation = "observation" if key.startswith("observation_") else key
        require(row["operation"] == operation and row["context"] == evidence["context"], "source_line_role:" + key)
        records[key] = row
    require(evidence["context"].get("phase") == "trial" and evidence["context"].get("arm") == "parent_native", "parent_trial_context")
    selector = contract["failure_selector"]
    require(selector["context"] == evidence["context"] and integer(selector["proposal_ordinal"], 1, 2) == evidence["proposal_ordinal"] and integer(selector["max_age_ns"], 1, 10**10) == 250_000_000, "declared_failure_selector")
    require(indexes["owner_start"] < indexes["owner_observe"] and indexes["observation_before"] < indexes["owner_observe"] < indexes["dispatch"] < indexes["observation_after"] < indexes["owner_feedback"], "causal_line_order")
    start, before, observe, dispatch, later, feedback = (records[key] for key in KEYS)
    frame, new_frame = before["frame"], later["frame"]
    require(digest(canonical(frame)) == before["frame_sha256"] and digest(canonical(new_frame)) == later["frame_sha256"], "raw_frame_identity")
    pending = observe["after"]["pending"]
    require(observe["proposal"] is True and type(pending) is dict, "source_pending_proposal")
    require(start["session_id"] == pending["session_id"] == evidence["session_id"] and pending["model_id"] == parent["identity"], "proposal_owner_identity")
    ordinal = integer(pending["ordinal"], 1, 2)
    require(ordinal == evidence["proposal_ordinal"] == observe["after"]["attempts"] == dispatch["proposal_ordinal"], "proposal_ordinal")
    require(pending["frame_revision"] == frame["revision"] == observe["frame_revision"] == dispatch["source_frame_revision"], "proposal_frame")
    node = pending["node"]
    require(sum(n == node for n in frame["nodes"]) == 1 and node["uid"] == dispatch["node_uid"], "proposal_node")
    point = pending["point"]
    require(type(point) is list and len(point) == 2 and all(type(v) in (int, float) and math.isfinite(v) for v in point), "proposal_point")
    bounds = node["bounds"]
    require(type(bounds) is list and len(bounds) == 4, "bounds_shape")
    x0, y0, x1, y1 = (integer(x, -16384, 16384) for x in bounds)
    raster = [math.floor(x) for x in point]
    require(0 <= x0 < point[0] < x1 <= frame["width"] and 0 <= y0 < point[1] < y1 <= frame["height"], "point_bounds")
    require(x0 < raster[0] < x1 and y0 < raster[1] < y1 and dispatch["point"] == point and dispatch["raster_point"] == raster, "dispatch_floor_binding")
    raw_dispatch = {k: v for k, v in dispatch.items() if k not in ("operation", "context")}
    require(feedback["dispatch"] == raw_dispatch and dispatch["explicit_suppression"] is True and dispatch["dispatched"] is False, "confirmed_non_dispatch")
    for value in (frame["observed_ns"], before["completed_ns"], observe["now_ns"], dispatch["revalidated_ns"], dispatch["dispatch_started_ns"], dispatch["dispatch_finished_ns"], new_frame["observed_ns"], later["completed_ns"], feedback["after"]["last_time"]):
        integer(value, 0, 2**63 - 1)
    require(frame["observed_ns"] <= before["completed_ns"] <= observe["now_ns"] == observe["after"]["last_time"] <= dispatch["revalidated_ns"] <= dispatch["dispatch_started_ns"] <= dispatch["dispatch_finished_ns"] <= new_frame["observed_ns"] <= later["completed_ns"] <= feedback["after"]["last_time"], "physical_time_chain")
    require(dispatch["dispatch_started_ns"] - frame["observed_ns"] <= 250_000_000, "frozen_action_age")
    require(new_frame["revision"] > frame["revision"] and new_frame["revision"] == feedback["observed_revision"] == feedback["after"]["last_revision"], "later_revision")
    require(pixels(before) == pixels(later) and before["lcd"]["selection"] == later["lcd"]["selection"], "no_effect_pixels_primary")
    segment = [parse(raw) for raw in lines[indexes["owner_observe"]:indexes["owner_feedback"]-1]]
    require(all(row["context"] == evidence["context"] for row in segment), "pending_context")
    require(sum(row["operation"] == "dispatch" for row in segment) == 1 and not any(row["operation"] == "owner_feedback" or row["operation"] == "owner_observe" and row.get("proposal") is True for row in segment), "single_pending_dispatch")
    require(feedback["outcome"] == "no_effect" and feedback["after"]["pending"] is None and feedback["after"]["attempts"] == ordinal, "feedback_clears_pending")
    input_state = bits(observe["after"]["state"], 4)
    bits(evidence["input"]["state"], 4)
    integer(evidence["input"]["event"], 0, 8)
    bits(evidence["actual"]["next_state"], 4)
    bits(evidence["actual"]["output"], 6)
    require(evidence["input"] == {"state": list(input_state), "event": 5}, "failure_input")
    require(contract["target"]["state"] == list(input_state) and contract["target"]["event"] == 5, "target_evidence_binding")
    require(step(parent["program"], input_state, 7)[0] == input_state, "unlogged_pending_tick_state")
    actual = step(parent["program"], input_state, 5)
    names = feedback["after"]["output"]
    require(type(names) is list and len(set(names)) == len(names) and all(x in LABELS for x in names), "feedback_output_names")
    observed_actual = dict(next_state=list(bits(feedback["after"]["state"], 4)), output=[int(x in names) for x in LABELS])
    require(evidence["actual"] == observed_actual == dict(next_state=list(actual[0]), output=list(actual[1])), "actual_parent_transition")
    require(observed_actual["next_state"][3] == 1 and observed_actual["next_state"][2] == 0 and "stop" in names, "recorded_parent_failure")
    proof = dict(explicit_suppression=True, dispatched=False, source_frame_revision=frame["revision"], feedback_revision=new_frame["revision"], before_pixels_sha256=before["lcd"]["pixels"]["sha256"], after_pixels_sha256=later["lcd"]["pixels"]["sha256"], before_selection=before["lcd"]["selection"], after_selection=later["lcd"]["selection"], point=point, node_uid=node["uid"])
    require(evidence["proof"] == proof, "projection_proof_differs_from_raw")
    return dict(status="verified", trace_sha256=TRACE, evidence_sha256=digest(evidence_raw),
        prior_complete_trace_audit_sha256=PRIOR_AUDIT, source_lines=indexes,
        bound_parent_transition=observed_actual, selected_dispatches=1, selected_feedbacks=1,
        selected_parent_stops=1, applications_run=0, desired_boundary_is_external_contract=True,
        scope="Projection binding for this already-audited fixed trace, not a new general sensor oracle.")
