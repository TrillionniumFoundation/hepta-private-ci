"""Offline trace binding audit; never imports or runs the application/controller."""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import traceback


PROTOCOL_SHA256 = "61f1d2d333681b4fba066b09e39dee309f74f7b219cd19988f88e93a969f090b"
TRACE_SHA256 = "474cf49fdd2aa39c095e0434c2ae7693a85e7a932bb57dd7bb2a799a0386e1b3"
SOURCE_LOCK_SHA256 = "7ddfd87f6a99a805853fd8ec4e00056b15a516a4cf61b1419cbdffb759c008bc"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def load_json(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def integer(value, lower=0, upper=2**63-1):
    require(type(value) is int and lower <= value <= upper, "integer domain")
    return value


def image(record):
    require(set(record) == {"width", "height", "encoding", "packed_base64", "sha256"}, "pixel fields")
    width, height = integer(record["width"], 1, 960), integer(record["height"], 1, 760)
    require(record["encoding"] == "row-major bits, least significant bit first", "pixel encoding")
    raw = base64.b64decode(record["packed_base64"], validate=True)
    require(len(raw) == (width*height+7)//8 and sha(raw) == record["sha256"], "pixel byte identity")
    require(not width*height % 8 or raw[-1] >> (width*height % 8) == 0, "pixel padding")
    rows = [[(raw[(y*width+x)//8] >> ((y*width+x) % 8)) & 1 for x in range(width)] for y in range(height)]
    groups = []
    for x in range(width):
        if not any(row[x] for row in rows):
            continue
        if not groups or x != groups[-1][-1] + 1:
            groups.append([])
        groups[-1].append(x)
    glyphs = [tuple(tuple(row[group[0]:group[-1]+1]) for row in rows if any(row[group[0]:group[-1]+1]))
              for group in groups]
    return (width, height, raw), glyphs


def point_inside(point, bounds, frame):
    require(type(point) is list and len(point) == 2 and all(
        type(v) in (int, float) and math.isfinite(v) for v in point), "finite raw proposal point")
    require(type(bounds) is list and len(bounds) == 4, "widget bounds shape")
    x0, y0, x1, y1 = (integer(v, -16384, 16384) for v in bounds)
    require(0 <= x0 < x1 <= frame["width"] and 0 <= y0 < y1 <= frame["height"], "eligible widget bounds")
    require(x0 < point[0] < x1 and y0 < point[1] < y1, "raw point strictly inside widget")
    raster = [math.floor(v) for v in point]
    require(x0 < raster[0] < x1 and y0 < raster[1] < y1, "raster point strictly inside widget")
    return raster


def check_snapshot(snapshot, max_attempts):
    require(set(snapshot) == {"state", "output", "attempts", "pending", "last_revision", "last_time"}, "owner snapshot fields")
    require(type(snapshot["state"]) is list and len(snapshot["state"]) == 4
            and all(type(v) is int and v in (0, 1) for v in snapshot["state"]), "owner state bits")
    require(type(snapshot["output"]) is list and all(v in ("observe", "act", "verify", "complete", "stop", "wait")
            for v in snapshot["output"]), "owner output")
    integer(snapshot["attempts"], 0, max_attempts)
    integer(snapshot["last_revision"], -1)
    integer(snapshot["last_time"], -1)
    require(not (snapshot["state"][2] and snapshot["state"][3]), "two terminal states")


class Audit:
    def __init__(self, protocol):
        self.protocol = protocol
        self.goals = {case["id"]: case["digit"] for case in protocol["cases"]}
        self.expected = {(layout["id"], case, arm) for layout in protocol["layouts"]
                         for case in self.goals for arm in protocol["arms"]}
        self.age, self.budget = protocol["max_age_ns"], protocol["max_attempts"]
        self.code, self.frames, self.layout_frontier, self.trials = {}, {}, {}, {}
        self.current = None
        self.context = None
        self.line = 0
        self.observations = 0
        self.calibration_records = 0
        self.counts = dict(proposals=0, dispatches=0, delivered=0, suppressed=0, feedbacks=0,
                           verified=0, no_effect=0, uncertain=0, stops=0, expiry_rejections=0)
        self.checks = []

    def lcd(self, record):
        require(set(self.code.values()) == set("0123456789-"), "complete calibration before observations")
        packed, shapes = image(record["pixels"])
        decoded = "".join(self.code[shape] for shape in shapes)
        require(decoded == record["decoded"] == record["selection"] and int(decoded) == record["value"], "independent LCD/PRIMARY agreement")
        return dict(packed=packed, selection=record["selection"], value=int(decoded))

    def update_owner(self, after):
        trial = self.current
        check_snapshot(after, self.budget)
        before = trial["owner"]
        if before is not None:
            require(after["last_time"] >= before["last_time"] and after["last_revision"] >= before["last_revision"], "owner clock/revision regression")
            if before["state"][2] or before["state"][3]:
                require(after["state"] == before["state"], "terminal owner changed")
            if after["state"][3] and not before["state"][3]:
                require(after["pending"] is None and after["output"] == ["stop"], "stop transition shape")
                trial["stops"] += 1
                self.counts["stops"] += 1
        trial["owner"] = after

    def consume(self, item):
        op, context = item["operation"], item["context"]
        self.context = dict(operation=op, context=context)
        key = (context.get("layout"), context.get("case"), context.get("arm"))
        if op == "calibration":
            require(self.current is None and not self.trials, "calibration changed after task execution")
            _, shapes = image(item["pixels"])
            label = item["label"]
            if label in "0123456789" and len(label) == 1:
                require(len(shapes) == 1 and item["selection"] == label, "digit calibration")
            else:
                require(label == "-" and len(shapes) == 2 and item["selection"] == "-1"
                        and self.code[shapes[1]] == "1", "minus calibration")
            require(shapes[0] not in self.code and label not in self.code.values(), "calibration collision")
            self.code[shapes[0]] = label
            self.calibration_records += 1
            return
        if op == "trial_start":
            require(self.current is None and key in self.expected and key not in self.trials, "trial matrix/overlap")
            self.current = dict(key=key, owner=None, session=None, observations=[], pending=None,
                                dispatched=None, dispatches=[], feedbacks=0, owner_observes=0,
                                proposals=0, stops=0, expiry=False)
            return
        trial = self.current
        require(trial is not None and key == trial["key"] and context["phase"] == "trial", "event outside current trial")
        if op == "observation":
            frame = item["frame"]
            require(sha(canonical(frame)) == item["frame_sha256"], "raw frame byte identity")
            require(frame["width"] == self.protocol["screen"][0] and frame["height"] == self.protocol["screen"][1], "screen binding")
            revision, began = integer(frame["revision"], 1), integer(frame["observed_ns"])
            completed = integer(item["completed_ns"])
            require(completed >= began, "observation completion clock")
            prior = self.layout_frontier.get(key[0])
            require(prior is None and revision == 1 or prior is not None and revision == prior[0]+1 and began >= prior[1], "raw observation frontier")
            require(len({n["uid"] for n in frame["nodes"]}) == len(frame["nodes"]), "duplicate raw widget id")
            record = dict(raw=item, frame=frame, lcd=self.lcd(item["lcd"]), completed=completed)
            self.frames[key[0], revision] = record
            self.layout_frontier[key[0]] = (revision, completed)
            trial["observations"].append(record)
            self.observations += 1
        elif op == "owner_start":
            require(trial["owner"] is None and trial["observations"], "owner initialization order")
            after = item["after"]
            require(after == dict(state=[1, 0, 0, 0], output=["observe"], attempts=0,
                                 pending=None, last_revision=-1, last_time=-1), "frozen owner initial state")
            trial["session"] = item["session_id"]
            self.update_owner(after)
        elif op == "owner_observe":
            require(trial["owner"] is not None and not trial["expiry"], "observe after expiry or before owner")
            observation = trial["observations"][-1]
            frame, before, after = observation["frame"], trial["owner"], item["after"]
            now = integer(item["now_ns"])
            require(frame["revision"] == item["frame_revision"] == after["last_revision"]
                    and observation["completed"] <= now == after["last_time"], "owner observation binding")
            trial["owner_observes"] += 1
            require(type(item["proposal"]) is bool, "proposal marker")
            if item["proposal"]:
                require(trial["pending"] is None and not before["state"][2] and not before["state"][3], "second proposal while pending/terminal")
                require(0 <= now-frame["observed_ns"] <= self.age and before["attempts"] < self.budget, "proposal age/budget")
                proposal = after["pending"]
                require(set(proposal) == {"session_id", "model_id", "ordinal", "frame_revision", "node", "point"}, "raw proposal fields")
                model_id = "direct-reference" if key[2] == "direct_recovery" else self.protocol[key[2].split("_")[0]+"_model_id"]
                require(proposal["session_id"] == trial["session"] and proposal["model_id"] == model_id
                        and proposal["ordinal"] == before["attempts"]+1 == after["attempts"]
                        and proposal["frame_revision"] == frame["revision"], "proposal owner/model/ordinal/frame binding")
                node = proposal["node"]
                require(sum(n == node for n in frame["nodes"]) == 1, "exact raw proposal Node membership")
                eligible = [n for n in frame["nodes"] if n["role"] == "button" and n["label"] == self.goals[key[1]]
                            and n["enabled"] is True and n["visible"] is True
                            and 0 <= n["bounds"][0] < n["bounds"][2] <= frame["width"]
                            and 0 <= n["bounds"][1] < n["bounds"][3] <= frame["height"]]
                require(eligible == [node], "proposal has no unique eligible recorded target")
                point_inside(proposal["point"], node["bounds"], frame)
                require(after["state"] == [1, 1, 0, 0] and after["output"] == ["act"], "proposal owner state")
                trial["pending"] = dict(proposal=proposal, source=observation)
                trial["proposals"] += 1
                self.counts["proposals"] += 1
            else:
                expected = None if trial["pending"] is None else trial["pending"]["proposal"]
                require(after["pending"] == expected and after["attempts"] == before["attempts"], "nonproposal altered pending/attempt count")
                require(not after["state"][2], "completion without verified feedback")
            self.update_owner(after)
        elif op == "dispatch":
            require(trial["pending"] is not None and trial["dispatched"] is None and not trial["expiry"], "no pending or duplicate dispatch before feedback")
            proposal, source = trial["pending"]["proposal"], trial["pending"]["source"]
            frame = source["frame"]
            require(trial["observations"][-1] is source, "dispatch does not bind latest recorded observation")
            require(item["proposal_ordinal"] == proposal["ordinal"] and item["node_uid"] == proposal["node"]["uid"]
                    and item["source_frame_revision"] == proposal["frame_revision"] and item["point"] == proposal["point"], "dispatch differs from raw Proposal")
            require(item["raster_point"] == point_inside(proposal["point"], proposal["node"]["bounds"], frame), "dispatch raster differs from floor(raw point)")
            checked, began, finished = (integer(item[k]) for k in ("revalidated_ns", "dispatch_started_ns", "dispatch_finished_ns"))
            require(finished >= began >= checked >= trial["owner"]["last_time"] >= source["completed"], "dispatch clock order")
            require(0 <= checked-frame["observed_ns"] <= self.age and 0 <= began-frame["observed_ns"] <= self.age, "dispatch/revalidation age")
            require(type(item["dispatched"]) is bool and type(item["explicit_suppression"]) is bool
                    and item["dispatched"] != item["explicit_suppression"], "dispatch flag contradiction")
            raw_dispatch = {k: v for k, v in item.items() if k not in ("operation", "context")}
            trial["dispatched"] = raw_dispatch
            trial["dispatches"].append(raw_dispatch)
            for field, value in (("dispatches", 1), ("delivered", int(item["dispatched"])), ("suppressed", int(item["explicit_suppression"]))):
                self.counts[field] += value
            self.checks.append(dict(kind="dispatch", line=self.line, trial=list(key), ordinal=proposal["ordinal"],
                                    point=proposal["point"], raster=item["raster_point"], bounds=proposal["node"]["bounds"],
                                    source_revision=frame["revision"], age_ns=began-frame["observed_ns"]))
        elif op == "owner_feedback":
            require(trial["pending"] is not None and trial["dispatched"] is not None and not trial["expiry"], "feedback without one pending actual dispatch")
            source, dispatch = trial["pending"]["source"], trial["dispatched"]
            later, after = trial["observations"][-1], item["after"]
            require(item["dispatch"] == dispatch, "feedback copy differs from standalone dispatch original")
            require(item["observed_revision"] == later["frame"]["revision"] == after["last_revision"]
                    and later["frame"]["revision"] > source["frame"]["revision"]
                    and after["last_time"] >= later["completed"] >= later["frame"]["observed_ns"] >= dispatch["dispatch_finished_ns"], "feedback later-observation/time binding")
            expected = ("verified" if later["lcd"]["value"] == int(self.goals[key[1]]) else
                        "no_effect" if dispatch["explicit_suppression"] and not dispatch["dispatched"]
                        and source["lcd"]["packed"] == later["lcd"]["packed"]
                        and source["lcd"]["selection"] == later["lcd"]["selection"] else "uncertain")
            require(item["outcome"] == expected, "feedback truth not supported by raw observations/dispatch")
            recovering = expected == "no_effect" and key[2] != "parent_native"
            state, output = ([0, 0, 1, 0], ["complete"]) if expected == "verified" else (
                ([1, 0, 0, 0], ["observe"]) if recovering else ([0, 0, 0, 1], ["stop"]))
            require(after["pending"] is None and after["attempts"] == trial["owner"]["attempts"]
                    and after["state"] == state and after["output"] == output, "feedback owner clearing/terminal semantics")
            self.update_owner(after)
            trial["pending"], trial["dispatched"] = None, None
            trial["feedbacks"] += 1
            self.counts["feedbacks"] += 1
            self.counts[expected] += 1
            self.checks.append(dict(kind="feedback", line=self.line, trial=list(key), outcome=expected,
                                    source_revision=source["frame"]["revision"], later_revision=later["frame"]["revision"],
                                    ordinal=dispatch["proposal_ordinal"], dispatched=dispatch["dispatched"],
                                    before_value=source["lcd"]["value"], after_value=later["lcd"]["value"]))
        elif op == "expected_expiry_rejection":
            require(trial["pending"] is not None and trial["dispatched"] is None and not trial["expiry"], "expiry after dispatch or duplicate")
            source = trial["pending"]["source"]
            require(item["after"] == trial["owner"] and item["frame_revision"] == source["frame"]["revision"]
                    and integer(item["now_ns"])-source["frame"]["observed_ns"] > self.age, "expiry time or unchanged owner binding")
            trial["expiry"] = True
            self.counts["expiry_rejections"] += 1
        elif op == "trial_result":
            row = item["result"]
            require(row["case"] == key[1] and row["arm"] == key[2] and row["session_id"] == trial["session"], "trial result identity")
            require(row["goal"] == dict(role="button", label=self.goals[key[1]], relation="any", reference_role=None, reference_label=None), "trial goal differs from frozen protocol")
            require(row["final_owner"] == trial["owner"] and len(trial["observations"]) >= 3, "final owner/observation count")
            initial, final, reset = trial["observations"][0], trial["observations"][-2], trial["observations"][-1]
            require(row["initial_frame_revision"] == initial["frame"]["revision"] and initial["lcd"]["value"] == 0
                    and row["final_frame_revision"] == final["frame"]["revision"]
                    and row["actual_final_lcd"] == final["raw"]["lcd"] and row["reset"] == reset["raw"]["lcd"]
                    and reset["lcd"]["value"] == 0, "actual initial/final/reset observation binding")
            require(row["proposals"] == trial["proposals"] == trial["owner"]["attempts"]
                    and row["dispatch_attempts"] == len(trial["dispatches"]) == trial["feedbacks"], "one acknowledged dispatch per proposal accounting")
            require(row["delivered_task_clicks"] == sum(d["dispatched"] for d in trial["dispatches"])
                    and row["suppressed_dispatches"] == sum(d["explicit_suppression"] for d in trial["dispatches"]), "task dispatch count")
            require(row["completed"] == bool(trial["owner"]["state"][2]) and row["failed"] == bool(trial["owner"]["state"][3])
                    and row["pending"] == (trial["pending"] is not None) == trial["expiry"]
                    and row["expired_revalidation_rejected"] == trial["expiry"], "completion/stop/pending identity")
            require(not row["completed"] or final["lcd"]["value"] == int(self.goals[key[1]]), "completion lacks final goal observation")
            require(trial["stops"] == int(row["failed"]) and trial["proposals"] == len(trial["dispatches"]) + int(trial["expiry"]), "stop or unapplied pending count")
            require(row["selection_clicks"] == len(trial["observations"]) and row["reset_clicks"] == 2
                    and row["total_left_clicks"] == 2+len(trial["observations"])+row["delivered_task_clicks"], "declared click ledger")
            expected_calls = 0 if key[2] == "direct_recovery" else 1+trial["owner_observes"]+2*trial["feedbacks"]
            require(row["native_forward_calls"] == row["expected_native_forward_calls"] == expected_calls, "native call ledger versus logged lifecycle")
            self.trials[key] = dict(completed=row["completed"], failed=row["failed"], pending=row["pending"],
                proposals=trial["proposals"], dispatches=len(trial["dispatches"]), feedbacks=trial["feedbacks"],
                stops=trial["stops"], native_forward_calls=expected_calls)
            self.current = None
        else:
            raise AssertionError("undeclared trace operation: " + op)

    def finish(self):
        require(self.current is None and set(self.trials) == self.expected, "incomplete trial matrix")
        require(self.calibration_records == 11, "frozen calibration count")
        return dict(finite_trial_contracts=len(self.trials), completed_trials=sum(r["completed"] for r in self.trials.values()),
                    stopped_trials=sum(r["failed"] for r in self.trials.values()),
                    pending_expired_trials=sum(r["pending"] for r in self.trials.values()),
                    observations=self.observations, calibration_records=self.calibration_records, counts=self.counts,
                    per_trial=[dict(layout=k[0], case=k[1], arm=k[2], **v) for k, v in sorted(self.trials.items())])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.input.resolve(), args.output.resolve()
    require(source != output and source not in output.parents, "audit output must be outside immutable evidence directory")
    output.mkdir(parents=True, exist_ok=False)
    report = dict(status="started", application_runs=0, controller_imports=0, model_calls=0,
                  reviewer_script_sha256=sha(Path(__file__).read_bytes()), source_lock_sha256=SOURCE_LOCK_SHA256,
                  expected_protocol_sha256=PROTOCOL_SHA256, expected_trace_sha256=TRACE_SHA256,
                  limits=["Trace-level bindings; raw X11 tree text is not retained, only its digest and observed Nodes.",
                          "XTranslate/XTest execution remains attested by frozen implementation and original receipt path.",
                          "Unknown glyph/contradictory sensor failure branches are not added or claimed tested.",
                          "Lifecycle call counts are accounting checks, not a second instrumentation of FFI."])
    audit, before = None, {}
    try:
        raw_protocol = (source/"PROTOCOL.json").read_bytes()
        raw_trace = (source/"TRACE.jsonl").read_bytes()
        before = {"PROTOCOL.json": sha(raw_protocol), "TRACE.jsonl": sha(raw_trace)}
        require(before == {"PROTOCOL.json": PROTOCOL_SHA256, "TRACE.jsonl": TRACE_SHA256}, "frozen input identity")
        audit = Audit(load_json(raw_protocol))
        for line, raw in enumerate(raw_trace.splitlines(), 1):
            audit.line = line
            audit.consume(load_json(raw))
        report.update(status="passed", **audit.finish())
    except BaseException as error:
        report.update(status="failed", error_type=type(error).__name__, error_message=str(error),
                      error_traceback=traceback.format_exc(), at_line=None if audit is None else audit.line,
                      at_context=None if audit is None else audit.context,
                      partial_counts=None if audit is None else audit.counts)
    finally:
        after = {name: sha((source/name).read_bytes()) for name in before}
        report.update(input_before=before, input_after=after, input_unchanged=before == after)
        if before != after:
            report["status"] = "failed"
            report["input_mutation_detected"] = True
        (output/"REPORT.json").write_bytes(canonical(report))
        (output/"CHECKED_BINDINGS.json").write_bytes(canonical([] if audit is None else audit.checks))
        (output/"audit_trace.py").write_bytes(Path(__file__).read_bytes())
    print(json.dumps({k: report.get(k) for k in ("status", "finite_trial_contracts", "completed_trials", "stopped_trials", "pending_expired_trials", "counts", "error_type", "error_message")}, sort_keys=True))
    raise SystemExit(0 if report["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
