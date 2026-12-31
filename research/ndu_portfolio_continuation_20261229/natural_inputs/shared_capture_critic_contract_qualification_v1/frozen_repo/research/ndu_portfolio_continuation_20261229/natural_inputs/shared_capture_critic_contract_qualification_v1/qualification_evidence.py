"""Persist fixed expectations before calls and exact observed rejection paths."""
from pathlib import Path
import sys
import traceback

from .qualification_io import append_case, canonical, digest, save_json


def failure(error):
    frames = traceback.extract_tb(error.__traceback__)
    last = frames[-1] if frames else None
    return dict(type=type(error).__name__, module=type(error).__module__,
        message=str(error), file=None if last is None else Path(last.filename).name,
        function=None if last is None else last.name,
        traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)))


class Journal:
    def __init__(self, output, report, observe):
        self.output, self.report, self.observe = output, report, observe
        self.rows = []

    def run(self, case_id, kind, specification, invoke, expected=None, check=None):
        if any(r["id"] == case_id for r in self.rows):
            raise ValueError("unique case id")
        before = self.observe()
        record = dict(id=case_id, kind=kind, specification=specification,
            expected=expected, state="prepared", before=before, passed=False,
            evidence_scope="metadata only; no actual owner ticket or critic fit")
        self.report["active_case"] = record
        save_json(self.output, "QUALIFICATION.json", self.report)
        primary = None
        try:
            value = invoke(record)
            record["returned"] = value if expected is None else dict(
                unexpected_type=type(value).__qualname__, representation=repr(value)[:16384])
            if expected is not None:
                record["error"] = "expected rejection did not occur"
            else:
                record["checks"] = {} if check is None else check(value, record)
                record["passed"] = True
        except BaseException as error:
            primary = error
            observed = failure(error)
            record["exception"] = observed
            record["passed"] = bool(expected is not None and type(error) is ValueError
                and observed["message"] == expected["message"]
                and observed["file"] == expected["file"]
                and observed["function"] == expected["function"])
        try:
            record["after"] = self.observe()
            record["fixture_unchanged"] = canonical(before) == canonical(record["after"])
            record["passed"] = record["passed"] and record["fixture_unchanged"]
            record["state"] = "finished"
            append_case(self.output, record)
            self.rows.append(record)
            self.report["active_case"] = None
            self.report["case_results"] = [
                dict(id=r["id"], kind=r["kind"], passed=r["passed"],
                     record_sha256=digest(canonical(r))) for r in self.rows]
            save_json(self.output, "QUALIFICATION.json", self.report)
        except BaseException as retention:
            record["passed"] = False
            record["retention_error"] = failure(retention)
            print(canonical(record).decode("ascii"), file=sys.stderr)
            if primary is not None:
                raise primary from retention
            raise
        if isinstance(primary, TimeoutError) or (primary is not None and not isinstance(primary, Exception)):
            raise primary
        return record


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def reject_at(file, function, message):
    return dict(type="ValueError", file=file, function=function, message=message)
