"""Ordinary output capture: synthetic arithmetic, never an actual private bank."""
from dataclasses import asdict
import traceback

from h36_weight_terminal_v1.common import canonical


def failure(error):
    if error is None:
        return None
    return dict(type=type(error).__name__, text=str(error),
        traceback="".join(traceback.format_exception(
            type(error), error, error.__traceback__)))


def emit(cls, label, value, cap):
    raw = value if type(value) is bytes else canonical(value)
    cls.output_pending = dict(label=label, raw=raw)
    assert type(raw) is bytes and 0 < len(raw) <= cap
    line = label.encode("ascii")+b" "+raw+b"\n"
    assert cls.output_bytes+len(line) <= 524288
    print(line.decode("ascii"), end="", flush=True)
    cls.output_bytes += len(line)
    cls.output_pending = None


def emit_setup(cls):
    build = cls.shared_trace.get("table_trace", {}).get("grid_build", {})
    calls = build.get("calls_raw")
    if calls is not None:
        emit(cls, "ATTAINED_H1_ORIGINAL", calls, 262144)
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
                    outer_completed=row["outer_completed"], primary=failure(row["primary"]),
                    secondary=[failure(e) for e, tb in row["secondary"]]))
        emit(cls, "ATTAINED_H1_PARTIAL", dict(calls=rows, complete=False), 262144)
    grid = build.get("provisional")
    if grid is not None:
        emit(cls, "ATTAINED_GRID_ORIGINAL", grid.raw, 65536)
    selected = cls.attained_trace.get("completed_selection")
    if selected is not None:
        emit(cls, "ATTAINED_SELECTOR_ORIGINAL", selected.raw, 65536)
    pending = cls.attained_trace.get("attained_path_binding", {})
    if pending.get("raw") is not None:
        emit(cls, "ATTAINED_PATH_ORIGINAL", pending["raw"], 65536)
    out = cls.result
    emit(cls, "ATTAINED_ORDINARY_SETUP", dict(
        evidence_kind="SYNTHETIC_ORDINARY", actual_bank_calls=0, actual_owner_calls=0,
        models=0, renderer_calls=0, h1_attempts=build.get("solve_attempts", 0),
        h1_returns=build.get("solve_returns", 0),
        session=None if cls.session is None else cls.session.digest,
        result=None if out is None else dict(digest=out.digest,
            lower=out.lower_units, upper=out.upper_units, gap=out.gap_units),
        work=cls.work.snapshot(), full_graph_journal_delivered=False,
        full_graph_journal_checked_in_memory_only=True), 16384)


def preserve_setup_output(cls, primary):
    try:
        emit_setup(cls)
    except BaseException as error:
        cls.output_failure = error
        if primary is None:
            raise
        try:
            primary.add_note("ordinary setup output also failed: "+type(error).__name__)
        except BaseException:
            pass
