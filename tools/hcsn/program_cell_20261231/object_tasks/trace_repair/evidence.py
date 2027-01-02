"""Project one acknowledged, explicitly suppressed action from a frozen trace.

This checks recorded consistency. Hash binding does not authenticate an owner,
and unchanged pixels alone never identify an unobserved action as ineffective.
"""
import base64
import hashlib
import json
import math
import re

from ...numeric import _integer, _unique_object, forward
from ..policy import EVENTS, OUTPUTS, Model
from .boundary import bits


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _one(rows, predicate, label):
    found = [(number, row) for number, row in rows if predicate(number, row)]
    if len(found) != 1:
        raise ValueError(label + ": exactly one matching source record required")
    return found[0]


def _observation(row):
    frame, lcd = row["frame"], row["lcd"]
    if digest(canonical(frame)) != row["frame_sha256"] or row["sensor_fault"] is not None:
        raise ValueError("altered or intentionally ambiguous observation")
    for key in ("revision", "observed_ns"):
        _integer(frame[key], 0, 2**63 - 1, key)
    _integer(row["completed_ns"], frame["observed_ns"], 2**63 - 1, "observation completion")
    p = lcd["pixels"]
    width = _integer(p["width"], 1, 16384, "pixel width")
    height = _integer(p["height"], 1, 16384, "pixel height")
    if p["encoding"] != "row-major bits, least significant bit first":
        raise ValueError("pixel encoding")
    raw = base64.b64decode(p["packed_base64"], validate=True)
    if len(raw) != (width * height + 7) // 8 or digest(raw) != p["sha256"]:
        raise ValueError("pixel payload identity")
    if type(lcd["value"]) is not int or lcd["decoded"] != lcd["selection"] or str(lcd["value"]) != lcd["decoded"]:
        raise ValueError("LCD pixel/selection readouts disagree")
    return frame, lcd


def extract_failure(raw, parent, *, expected_trace_sha256, context, proposal_ordinal,
                    max_age_ns):
    """Return failure data only; the desired correction is a separate contract."""
    if type(raw) is not bytes or not 0 < len(raw) <= 2_097_152 or type(parent) is not Model:
        raise ValueError("bounded trace bytes and immutable parent required")
    if (type(expected_trace_sha256) is not str
            or re.fullmatch("[0-9a-f]{64}", expected_trace_sha256) is None
            or digest(raw) != expected_trace_sha256):
        raise ValueError("trace does not match the predeclared source identity")
    if (type(context) is not dict or set(context) != {"phase", "layout", "case", "arm"}
            or context["phase"] != "trial" or context["arm"] != "parent_native"
            or any(type(v) is not str or not 1 <= len(v) <= 64 for v in context.values())):
        raise ValueError("an explicit parent trial context is required")
    _integer(proposal_ordinal, 1, 1024, "proposal ordinal")
    _integer(max_age_ns, 1, 2**63 - 1, "maximum age")
    lines = raw.splitlines(keepends=True)
    decoded = [(i + 1, json.loads(line, object_pairs_hook=_unique_object))
               for i, line in enumerate(lines)]
    rows = [(i, r) for i, r in decoded if r.get("context") == context]
    nf, feedback = _one(rows, lambda i, r: r["operation"] == "owner_feedback"
        and r["dispatch"]["proposal_ordinal"] == proposal_ordinal, "feedback")
    if feedback["outcome"] != "no_effect":
        raise ValueError("only acknowledged explicit no-effect records enter this repair")
    no, observed = _one(rows, lambda i, r: i < nf and r["operation"] == "owner_observe"
        and r["after"]["pending"] is not None
        and r["after"]["pending"]["ordinal"] == proposal_ordinal, "proposal")
    pending = observed["after"]["pending"]
    _integer(pending["ordinal"], 1, 1024, "recorded proposal ordinal")
    ns, start = _one(rows, lambda i, r: i < no and r["operation"] == "owner_start", "owner start")
    nd, dispatched = _one(rows, lambda i, r: no < i < nf and r["operation"] == "dispatch"
        and r["proposal_ordinal"] == proposal_ordinal, "dispatch")
    nb, before = _one(rows, lambda i, r: ns < i < no and r["operation"] == "observation"
        and r["frame"]["revision"] == pending["frame_revision"], "before observation")
    na, after = _one(rows, lambda i, r: nd < i < nf and r["operation"] == "observation"
        and r["frame"]["revision"] == feedback["observed_revision"], "after observation")
    bf, bl = _observation(before)
    af, al = _observation(after)
    if (type(pending["session_id"]) is not str or re.fullmatch("[0-9a-f]{32}", pending["session_id"]) is None
            or pending["session_id"] != start["session_id"] or pending["model_id"] != parent.identity):
        raise ValueError("proposal owner/model identity mismatch")
    dispatch = {k: v for k, v in dispatched.items() if k not in ("context", "operation")}
    _integer(dispatch["proposal_ordinal"], 1, 1024, "dispatch ordinal")
    if (canonical(dispatch) != canonical(feedback["dispatch"])
            or dispatch["explicit_suppression"] is not True or dispatch["dispatched"] is not False):
        raise ValueError("feedback is not bound to an explicit non-dispatch")
    revision = _integer(pending["frame_revision"], 0, 2**63 - 1, "proposal revision")
    _integer(observed["frame_revision"], 0, 2**63 - 1, "observed revision")
    _integer(dispatch["source_frame_revision"], 0, 2**63 - 1, "dispatch revision")
    _integer(feedback["observed_revision"], 0, 2**63 - 1, "feedback revision")
    if (revision != observed["frame_revision"] or revision != dispatch["source_frame_revision"]
            or af["revision"] <= revision or bl["pixels"] != al["pixels"]
            or bl["selection"] != al["selection"]):
        raise ValueError("no-effect requires a later unchanged observation")
    point = pending["point"]
    if (type(point) is not list or len(point) != 2
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in point)
            or point != dispatch["point"] or [math.floor(v) for v in point] != dispatch["raster_point"]
            or pending["node"]["uid"] != dispatch["node_uid"]
            or list(parent.point(tuple(pending["node"]["bounds"]))) != point
            or pending["node"] not in bf["nodes"]):
        raise ValueError("proposal point/node/dispatch binding mismatch")
    times = [bf["observed_ns"], before["completed_ns"], observed["now_ns"],
             dispatch["revalidated_ns"], dispatch["dispatch_started_ns"], dispatch["dispatch_finished_ns"],
             af["observed_ns"], after["completed_ns"], feedback["after"]["last_time"]]
    for value in times:
        _integer(value, 0, 2**63 - 1, "recorded clock")
    if times != sorted(times) or dispatch["dispatch_started_ns"] - bf["observed_ns"] > max_age_ns:
        raise ValueError("out-of-order or stale dispatch clock")
    state = bits(observed["after"]["state"], 4, "observed state")
    actual_state = bits(feedback["after"]["state"], 4, "actual next state")
    labels = feedback["after"]["output"]
    if type(labels) is not list or len(set(labels)) != len(labels) or any(v not in OUTPUTS for v in labels):
        raise ValueError("actual output labels")
    actual_output = tuple(int(name in labels) for name in OUTPUTS)
    event = EVENTS.index(feedback["outcome"])
    actual = forward(parent.program, state, event)
    if (actual.state, actual.output) != (actual_state, actual_output) or feedback["after"]["pending"] is not None:
        raise ValueError("recorded feedback transition does not match frozen parent")
    for snapshot in (observed["after"], feedback["after"]):
        if _integer(snapshot["attempts"], 1, 1024, "attempts") != proposal_ordinal:
            raise ValueError("attempt/proposal ordinal mismatch")
    line_numbers = dict(owner_start=ns, observation_before=nb, owner_observe=no,
                        dispatch=nd, observation_after=na, owner_feedback=nf)
    return dict(schema="hepta.object-task.failure-evidence.v1", trace_sha256=expected_trace_sha256,
        context=context.copy(), source_lines=line_numbers,
        source_line_sha256={k: digest(lines[i - 1]) for k, i in line_numbers.items()},
        parent_model_id=parent.identity, parent_program_id=parent.program.identity,
        session_id=pending["session_id"], proposal_ordinal=proposal_ordinal,
        input=dict(state=list(state), event=event),
        actual=dict(next_state=list(actual_state), output=list(actual_output)),
        proof=dict(explicit_suppression=True, dispatched=False, source_frame_revision=revision,
            feedback_revision=af["revision"], before_pixels_sha256=bl["pixels"]["sha256"],
            after_pixels_sha256=al["pixels"]["sha256"], before_selection=bl["selection"],
            after_selection=al["selection"], point=point.copy(), node_uid=pending["node"]["uid"]))
