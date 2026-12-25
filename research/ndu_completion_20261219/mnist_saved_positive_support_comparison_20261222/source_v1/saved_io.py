"""Verified saved-input IO and a measured ledger; no scientific calls at import."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import time

COMPONENT_SHA = "5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8"
QUAL_PUBLICATION = "bbdfc9f7ef086c02c5c8c3ac2a090397e0539082"


def need(condition, name):
    if not condition:
        raise ValueError(name)


class Ledger:
    def __init__(self, started, bootstrap):
        self.started = started
        self.phases = {"source_bootstrap": {"calls": 1, "wall_ns": bootstrap[0], "cpu_ns": bootstrap[1]}}
        self.counts = {}
        self.io_failures = []

    def count(self, name, amount=1):
        self.counts[name] = self.counts.get(name, 0) + amount

    @contextmanager
    def phase(self, name):
        start = time.perf_counter_ns(), time.process_time_ns()
        try:
            yield
        finally:
            row = self.phases.setdefault(name, {"calls": 0, "wall_ns": 0, "cpu_ns": 0})
            row["calls"] += 1
            row["wall_ns"] += time.perf_counter_ns() - start[0]
            row["cpu_ns"] += time.process_time_ns() - start[1]

    def snapshot(self):
        wall, cpu = time.perf_counter_ns()-self.started[0], time.process_time_ns()-self.started[1]
        summed_wall = sum(x["wall_ns"] for x in self.phases.values())
        summed_cpu = sum(x["cpu_ns"] for x in self.phases.values())
        return {"phases": {k: dict(v) for k, v in self.phases.items()}, "counts": dict(self.counts),
                "elapsed_wall_ns": wall, "elapsed_cpu_ns": cpu,
                "outside_closed_phase_windows_ns": {"wall": wall-summed_wall, "cpu": cpu-summed_cpu},
                "io_failures": list(self.io_failures),
                "scope": "Compile-only is a disjoint call window; overall elapsed overlaps all phase totals."}


def identity(path, allow_hardlinks=False):
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and (allow_hardlinks or s.st_nlink == 1), "ordinary_file:" + str(path))
    data = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(s, k) == getattr(after, k) for k in fields), "changed_while_read:" + str(path))
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}, data


def load_pins(bindings, ledger, phase):
    observed, raw = {}, {}
    with ledger.phase(phase):
        for role, pin in bindings["inputs"].items():
            got, data = identity(Path(pin["path"]))
            need(got == {k: pin[k] for k in ("bytes", "sha256")}, "fixed_input:" + role)
            observed[role], raw[role] = got, data
            ledger.count(phase+"_bytes", len(data))
    return observed, raw


def publication_gate(request, freeze, freeze_identity, ledger):
    with ledger.phase("publication_read"):
        pin = request["publication_receipt"]
        got, raw = identity(Path(pin["path"]))
        need(got == {k: pin[k] for k in ("bytes", "sha256")}, "publication_receipt_identity")
        obj = json.loads(raw)
        need(obj["schema"] == "hepta.mnist.positive-saved-comparison.publication.v1"
             and obj["commit"] == request["publication"]
             and obj["source_freeze_sha256"] == freeze_identity["sha256"]
             and obj["files"] == freeze["files"] | {"SOURCE_FREEZE.json": freeze_identity}
             and obj["all_content_and_blob_equal"] is True
             and obj["actual_ref"]["exit_code"] == 0
             and obj["actual_ref"]["observed_commit"] == request["publication"], "publication_readback_receipt")
    return got


def upstream_gate(raw, pins, component_identity):
    dm = json.loads(raw["diagnostic/MANIFEST.json"])
    need(dm["complete"] is True, "original_diagnostic_complete")
    for role, pin in pins.items():
        if role.startswith("diagnostic/") and role != "diagnostic/MANIFEST.json":
            need({k: pin[k] for k in ("bytes", "sha256")} == dm["members"][role[11:]],
                 "original_diagnostic_member:" + role)
    ds = json.loads(raw["diagnostic/SUMMARY.json"])
    need(ds["complete"] is True and ds["bad_nodes"] == 20 and ds["npz_decode_calls"] == 3
         and ds["bad_input_ids"] == [2004327, 2007695, 2009294], "fixed_original_diagnostic_summary")
    qf = json.loads(raw["qualification/SOURCE_FREEZE.json"])
    qr = json.loads(raw["qualification/RESULT.json"])
    qm = json.loads(raw["qualification/MANIFEST.json"])
    qs = json.loads(raw["qualification/START.json"])
    receipt = json.loads(raw["qualification/ACTUAL_EXIT_RECEIPT.json"])
    need(component_identity["sha256"] == COMPONENT_SHA
         and component_identity == qf["files"]["references/positive_midpoint.py"], "qualified_component_bytes")
    for name, pin in qm["files"].items():
        bound = pins["qualification/"+name]
        need(pin == {k: bound[k] for k in ("bytes", "sha256")}, "qualification_member:" + name)
    need(qr["passed"] is True and qr["failures"] == [] and qr["cases"] == 315
         and qr["checks"] == 4548 and qr["records"] == 4863
         and qr["actual_work"] == qr["plan"]["work"]
         and qr["plan"] == qf["plan"] == qs["plan"]
         and qr["identity_before"] == qr["identity_after"]
         and qr["identity_before"]["files"]["references/positive_midpoint.py"] == component_identity,
         "qualification_saved_pass")
    need(qs["publication"] == QUAL_PUBLICATION == receipt["source_publication"]
         and qs["requested_freeze"] == pins["qualification/SOURCE_FREEZE.json"]["sha256"]
         and receipt["schema"] == "hepta.positive-support-midpoint.actual-exit.v1"
         and receipt["kind"] == "derived projection of complete original H observations"
         and receipt["job_id"] == "1a2a2b3d9ae-d253-12aca"
         and receipt["state"] == "succeeded" and receipt["exit_code"] == 0 and receipt["timed_out"] is False
         and all(receipt[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed"))
         and receipt["stdout"]["eof"] is True and receipt["stdout"]["bytes"] == 64
         and len(receipt["stdout"]["text"].encode()) == 64
         and receipt["stderr"] == {"bytes": 0, "eof": True}, "qualification_actual_exit")
    need(json.loads(receipt["stdout"]["text"]) == {"passed": True, "cases": 315, "checks": 4548, "records": 4863},
         "qualification_complete_stdout")
    rows = [json.loads(line) for line in raw["diagnostic/BAD_NODES.jsonl"].decode().splitlines()]
    bad = {(r["batch_start"], r["flat_row"]): r for r in rows}
    need(len(rows) == len(bad) == 20, "all_original_bad_nodes")
    return bad, ds


def write_json(path, value, pack, ledger):
    try:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(pack(value), stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
    except BaseException as error:
        ledger.io_failures.append({"path": path.name, "type": type(error).__name__, "message": str(error)})
        raise
