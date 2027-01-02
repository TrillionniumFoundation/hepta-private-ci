"""Single-output-directory trainer with real write/readback and bounded updates.

Known input/numeric/budget refusals retain the last accepted field. Unexpected
exceptions propagate; the once supervisor must preserve their original evidence.
"""
import hashlib
import json
import os
from pathlib import Path

import finite_plan as planning
import finite_producer as producer
import finite_reader as reader
import finite_storage as storage
from finite_common import PROFILE, FiniteRefusal, MAX_UPDATES, MAX_BYTES, budget_only


def _write_new(path, data, b, log):
    b.reserve_bytes(len(data))
    entry = {"operation": "write", "path": str(path), "requested_bytes": len(data),
             "status": "started", "bytes_written": None, "data": data}
    log.append(entry)
    with path.open("xb") as stream:
        entry["bytes_written"] = stream.write(data)
        if entry["bytes_written"] != len(data):
            raise OSError("short field write")
        stream.flush()
        os.fsync(stream.fileno())
    b.complete_bytes(len(data))
    entry.update(status="completed", sha256=hashlib.sha256(data).hexdigest())


def _read_actual(path, expected, b, log):
    size = path.stat().st_size
    b.check(size <= MAX_BYTES, "disk_field_size", "budget")
    b.reserve_bytes(size + 1)
    entry = {"operation": "read", "path": str(path), "requested_bytes": size + 1,
             "observed_stat_size": size,
             "status": "started", "bytes_read": None}
    log.append(entry)
    with path.open("rb") as stream:
        data = stream.read(size + 1)
    entry["bytes_read"] = len(data)
    entry["data"] = data
    b.complete_bytes(len(data))
    entry.update(status="completed", sha256=hashlib.sha256(data).hexdigest())
    b.check(data == expected, "disk_readback_changed")
    return data


def train_once(initial, task, output_directory, update_cap, budget):
    b = budget_only(budget)
    selected = initial
    selected_validated = False
    selected_bytes = None
    selected_path = None
    initial_bytes = None
    output_created = False
    plan = None
    history, io_log = [], []
    status, reason, last = "unstarted", None, None
    accepted = checks = 0
    try:
        b.check(type(update_cap) is int and 0 <= update_cap <= MAX_UPDATES,
                "practical_update_cap")
        b.check(type(output_directory) is str and Path(output_directory).is_absolute(),
                "absolute_new_output_directory")
        path = Path(output_directory)
        path.mkdir(mode=0o700, parents=False, exist_ok=False)
        output_created = True
        start = json.dumps({"profile": PROFILE, "update_cap": update_cap,
                            "once_per_output_directory": True},
                           sort_keys=True, separators=(",", ":")).encode("ascii")
        _write_new(path / "TRAINING_STARTED.json", start, b, io_log)
        plan = planning.build_plan(initial, task, b)
        selected_validated = True
        initial_bytes = storage.write_field_bytes(initial, b)["data"]
        selected_path = path / "initial_field.json"
        _write_new(selected_path, initial_bytes, b, io_log)
        selected_bytes = _read_actual(selected_path, initial_bytes, b, io_log)
        selected = storage.read_field_bytes(selected_bytes, b)["field"]
        b.check(selected == initial, "initial_readback_value")
        effective_cap = min(update_cap, plan["Nmax"]) if plan["status"] == "planned" else 0
        for step in range(effective_cap + 1):
            parent_bytes = _read_actual(selected_path, selected_bytes, b, io_log)
            proposal = producer.propose_candidate(
                initial, selected, task, b, generate=(step < effective_cap))
            checks += 1
            if proposal["status"] in ("stop_claim", "single_class_stop", "zero_weight_noop"):
                last = reader.verify_stop(initial_bytes, parent_bytes, task, b)
                if last["status"] == "zero_weight_noop":
                    status, reason = "zero_weight_noop", "mean_objective_undefined"
                elif last["stopped"]:
                    status, reason = "stopped", "fresh_reader_merit_upper"
                else:
                    status, reason = "inconclusive", "independent_stop_not_proven"
                break
            if proposal["status"] == "update_required":
                status = "inconclusive"
                reason = ("practical_update_cap" if effective_cap < plan["Nmax"]
                          else "theoretical_bound_not_resolved")
                break
            b.check(proposal["status"] == "proposal", "unexpected_producer_status")
            candidate_bytes = storage.write_field_bytes(proposal["candidate"], b)["data"]
            candidate_path = path / ("candidate_%04d.json" % step)
            _write_new(candidate_path, candidate_bytes, b, io_log)
            disk_bytes = _read_actual(candidate_path, candidate_bytes, b, io_log)
            read_field = storage.read_field_bytes(disk_bytes, b)["field"]
            b.check(read_field == proposal["candidate"], "candidate_readback_value")
            last = reader.verify_candidate(initial_bytes, parent_bytes, disk_bytes, task, b)
            entry = {
                "step": step, "candidate_path": str(candidate_path),
                "candidate_sha256": hashlib.sha256(disk_bytes).hexdigest(),
                "candidate_bytes": len(disk_bytes), "reader_status": last["status"],
                "accepted": last["accepted"], "gain_lower": last.get("gain_lower"),
                "required_gain": last.get("required_gain"), "Omega": last.get("Omega"),
                "retention_lower": last.get("retention_lower"), "budget_after": b.record(),
                "outer_disk_write_and_readback": True,
            }
            history.append(entry)
            if not last["accepted"]:
                status, reason = "inconclusive", last["status"]
                break
            selected, selected_bytes, selected_path = last["selected"], disk_bytes, candidate_path
            accepted += 1
        else:
            status, reason = "inconclusive", "loop_exhausted_without_terminal_receipt"
    except FiniteRefusal as exc:
        status = "refused" if exc.category == "input" else "inconclusive"
        reason = exc.code
        last = {"exception_type": type(exc).__name__, "exception_module": type(exc).__module__,
                "exception_args": exc.args, "code": exc.code,
                "category": exc.category, "details": exc.details, "original_receipt": exc.receipt}
    return {
        "status": status, "reason": reason,
        "selected": selected if selected_validated else None,
        "selected_validated": selected_validated,
        "selected_bytes": selected_bytes,
        "selected_path": str(selected_path) if selected_path is not None else None,
        "initial_bytes": initial_bytes, "output_directory": output_directory,
        "output_created": output_created, "accepted_updates": accepted, "parent_checks": checks,
        "requested_update_cap": update_cap,
        "theoretical_Nmax": plan.get("Nmax") if plan is not None else None,
        "plan": plan, "history": tuple(history), "io_log": tuple(io_log),
        "last_reader_or_refusal": last, "budget": b.record(),
        "external_origin_authenticated": False, "global_optimality_claimed": False,
        "automatic_retry": False,
    }
