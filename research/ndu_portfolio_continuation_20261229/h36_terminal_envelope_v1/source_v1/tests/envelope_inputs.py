"""Small ordinary fixtures and bounded original-word output; no model or owner."""
from dataclasses import asdict
import json
import traceback

from h36_weight_terminal_v1 import prepare_recorded_family
from h36_weight_terminal_v1.common import canonical, sha
from synthetic_inputs import quality, binding


def prepare_distinct_masks(work, trace):
    first = quality(0)
    second = json.loads(quality(1))
    speech = second["records"]["speech"]
    speech["output_f32_le"] = "0000003f"*4096
    speech["loss"] = dict(numerator=1, denominator=16)
    members = (first, canonical(second))
    raw = binding(members)
    trace["ordinary_binding_raw"], trace["ordinary_members_raw"] = raw, members
    local = {}
    trace["family_trace"] = local
    return prepare_recorded_family(raw, members, expected_binding_sha256=sha(raw),
                                   work=work, trace=local)


def emit(cls, label, value, cap):
    raw = value if type(value) is bytes else canonical(value)
    cls.output_pending = dict(label=label, raw=raw)
    assert type(raw) is bytes and 0 < len(raw) <= cap
    line = label.encode("ascii")+b" "+raw+b"\n"
    assert cls.output_bytes+len(line) <= 524288
    print(line.decode("ascii"), end="", flush=True)
    cls.output_bytes += len(line)
    cls.output_pending = None


def _failure(error):
    if error is None:
        return None
    return dict(type=type(error).__name__, text=str(error),
                traceback="".join(traceback.format_exception(
                    type(error), error, error.__traceback__)))


def emit_setup(cls):
    build = cls.shared_trace.get("table_trace", {}).get("grid_build", {})
    calls = build.get("calls_raw")
    if calls is not None:
        emit(cls, "ENVELOPE_H1_ORIGINAL", calls, 262144)
    elif build.get("calls"):
        rows = []
        for row in build["calls"]:
            if row["raw"] is not None:
                rows.append(dict(complete_original=row["raw"].decode("ascii")))
            else:
                rows.append(dict(grid_index=row["grid_index"], rhs_raw=row["rhs_raw"],
                    input=None if row["input"] is None else asdict(row["input"]),
                    solution=None if row["solution"] is None else asdict(row["solution"]),
                    before=row["before"], after=row["after"], delta=row["delta"],
                    reservation=row["reservation"], local_returned=row["local_returned"],
                    outer_completed=row["outer_completed"], primary=_failure(row["primary"]),
                    secondary=[_failure(e) for e, tb in row["secondary"]]))
        emit(cls, "ENVELOPE_H1_PARTIAL", dict(calls=rows, complete=False), 262144)
    grid = build.get("provisional")
    if grid is not None:
        emit(cls, "ENVELOPE_GRID_ORIGINAL", grid.raw, 65536)
    selection = cls.joint_trace.get("completed_selection")
    if selection is not None:
        emit(cls, "ENVELOPE_SELECTOR_ORIGINAL", selection.raw, 65536)
    out = cls.result
    emit(cls, "ENVELOPE_ORDINARY_SETUP", dict(
        schema="hepta.h36-terminal-envelope-ordinary-setup.v1",
        h1_attempts=build.get("solve_attempts", 0), h1_returns=build.get("solve_returns", 0),
        session=None if cls.session is None else cls.session.digest,
        result=None if out is None else dict(digest=out.digest,
            weights=[[w.numerator, w.denominator] for w in out.weights],
            lower=out.lower_units, upper=out.upper_units, gap=out.gap_units),
        work=cls.work.snapshot(), complete_h1_aggregate=calls is not None,
        full_graph_journal_checked_in_memory_only=True,
        full_graph_journal_delivered=False, evidence_kind="SYNTHETIC_ORDINARY",
        models=0, owners=0), 32768)
