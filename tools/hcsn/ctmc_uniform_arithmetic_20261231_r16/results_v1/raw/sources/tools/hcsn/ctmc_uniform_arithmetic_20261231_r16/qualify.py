"""Bounded exact R16 qualification; imports no scientific module at entry."""
import time
ENTRY_STARTED = time.monotonic()
import argparse
from contextlib import contextmanager
import ctypes
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
from types import ModuleType
import signal
import struct
import sys
import uuid

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
REQUEST = "hcsn-ctmc-uniform-arithmetic-r16-20261231-v1"
INPUT_BYTES = 3738658
INPUT_SHA = "961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221"
INPUT_EXECUTION = "40b82263-4eaa-448c-95f6-bc57149694c1"
R5_ARITHMETIC = "tools/hcsn/state_generator_20261230_r5/arithmetic.py"
R5_MODEL = "tools/hcsn/state_generator_20261230_r5/model.py"
SCIENCE_SECONDS = 30
FILE_CAP = 8 << 20
ARTIFACT_CAP = 3 * (1 << 20) - 8192
TOTAL_CAP = 30 << 20
LIMITS = {
    "uniform_bound": 2, "remainder_term": 98, "rounding_envelope": 8,
    "power_of_two": 4, "weight_table": 12, "exp_series_term": 490,
    "exp_square": 90, "poisson_update": 3530,
    "r10_row": 3, "r10_channel": 6, "r10_cell": 768,
    "time_negative_control": 8, "active_time_set_check": 6,
    "coefficient_checks": 4236,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=strict_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError("Nonfinite JSON constant")))


def read_fixed(path, expected_bytes=None, expected_sha=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Regular pinned input")
    size = path.stat().st_size
    require(0 <= size <= FILE_CAP, "Bounded source or input file")
    raw = path.read_bytes()
    require(len(raw) == size, "Stable file length")
    sha = hashlib.sha256(raw).hexdigest()
    require(expected_bytes is None or len(raw) == expected_bytes,
            "Pinned file size")
    require(expected_sha is None or sha == expected_sha, "Pinned file SHA256")
    return raw, {"bytes": len(raw), "sha256": sha}


class Writer:
    def __init__(self, root):
        self.root = root
        self.attempts = 0
        self.completed = 0
        self.records = []

    def save(self, name, value):
        require(type(name) is str and "/" not in name and name not in ("", ".", ".."),
                "Flat owned artifact name")
        self.attempts += 1
        raw = (json.dumps(wire(value), sort_keys=True, indent=2,
                          allow_nan=False) + "\n").encode()
        require(len(raw) <= ARTIFACT_CAP, "Individual artifact bound")
        current = sum(p.stat().st_size for p in self.root.iterdir() if p.is_file())
        require(current + len(raw) <= TOTAL_CAP, "Total scientific artifact bound")
        target = self.root / name
        temporary = self.root / (name + ".pending")
        require(not temporary.exists(), "No stale pending artifact")
        with temporary.open("xb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        saved = target.read_bytes()
        require(saved == raw, "Exact artifact readback")
        self.completed += 1
        identity = {"name": name, "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()}
        self.records.append(identity)
        return identity


class Budget:
    def __init__(self, started):
        self.started = started
        self.counts = {key: 0 for key in LIMITS}
        self.events = []
        self.blocked = []
        self.current = None

    def tick(self, kind, amount=1):
        require(kind in LIMITS and type(amount) is int and amount >= 0,
                "Declared bounded operation")
        elapsed = time.monotonic() - self.started
        if elapsed > SCIENCE_SECONDS or self.counts[kind] + amount > LIMITS[kind]:
            self.blocked.append({"kind": kind, "amount": amount, "seconds": elapsed})
            raise TimeoutError("Frozen scientific time or operation budget")
        self.counts[kind] += amount

    @contextmanager
    def scope(self, kind, **metadata):
        event = {"kind": kind, "status": "started", **metadata}
        self.events.append(event)
        self.current = event
        try:
            self.tick(kind)
            yield event
            event["status"] = "completed"
        except BaseException as error:
            event.update(status="failed", error=repr(error))
            raise
        finally:
            self.current = None

    def receipt(self):
        return {"counts": dict(self.counts), "limits": LIMITS,
                "blocked": self.blocked, "events": self.events,
                "seconds": time.monotonic() - self.started,
                "seconds_limit": SCIENCE_SECONDS}


def snapshot():
    manifest_path = HERE / "SOURCE_MANIFEST.json"
    raw, manifest_identity = read_fixed(manifest_path)
    manifest = parse(raw)
    require(manifest["schema"] == "hepta.hcsn.r16.source-manifest.v1"
            and manifest["request_id"] == REQUEST, "Fixed R16 source manifest")
    expected = {
        R5_ARITHMETIC, R5_MODEL,
        str((HERE / "uniform_bounds.py").relative_to(REPO)),
        str((HERE / "poisson_any.py").relative_to(REPO)),
        str((HERE / "qualify.py").relative_to(REPO)),
        str((HERE / "UNIFORM_NUMERICS_ZH.md").relative_to(REPO)),
        str((HERE / "PROTOCOL_ZH.md").relative_to(REPO)),
    }
    require(len(manifest["files"]) == 7, "Exact source and proof set")
    result = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        require(row["path"] in expected and row["path"] not in result
                and not relative.is_absolute() and ".." not in relative.parts,
                "Unique confined source")
        path = REPO / relative
        require(path.resolve().is_relative_to(REPO), "Source in owned root")
        _, identity = read_fixed(path, row["bytes"], row["sha256"])
        result[row["path"]] = identity
    require(set(result) == expected, "Complete closed source set")
    require(result[R5_ARITHMETIC] == {
        "bytes": 9344,
        "sha256": "18856699c5f4fc15ca1cc1c423a22f8fdc3b0fd276e4cddb467e025c36622d2f"},
        "Unchanged original R5 arithmetic")
    require(result[R5_MODEL] == {
        "bytes": 12830,
        "sha256": "8d4ad36875b1af0d83e6b732e1704c2347cb47ef4d19aa1fe3416fe1dff573b7"},
        "Unchanged original R5 model proof binding")
    return {"manifest": manifest_identity, "files": result}


def compose_r10(obj, bounds, budget, result, writer):
    require(obj["schema"] == "hepta.hcsn.ctmc-local-time-bound.v1"
            and obj["execution_id"] == INPUT_EXECUTION
            and obj["status"] == "completed" and obj["acceptance"] is True,
            "Successful fixed R10 source identity")
    require(obj["completed_channel_count"] == 6 and obj["completed_cell_count"] == 768
            and not obj["postflight_failures"]
            and obj["source_postflight"]["status"] == "completed"
            and obj["input_postflight"]["status"] == "completed",
            "Complete R10 panel and original postflight")
    require(obj["frozen_parameters"] == {
        "q": "1/2", "T": "6/5", "omega": "4096",
        "internal_lambda": "256", "time_cells": 128, "time_step": "3/320",
        "time_radius": "3/640", "gate": "1/50", "rounding_bits": 192},
        "Unchanged R10 physical and inversion panel")
    require(len(obj["rows"]) == 3, "Three original drift rows")
    result["r10_composition"] = []
    for index, row in enumerate(obj["rows"]):
        budget.tick("r10_row")
        require(row["name"] == "mu%d_coarse" % index
                and F(row["mu"]) == (F(-1, 5), F(0), F(1, 5))[index]
                and F(row["delta"]) == F(1, 8) and row["accepted"] is True
                and len(row["channels"]) == 2, "Original accepted coarse row")
        for channel_index, source in enumerate(row["channels"]):
            budget.tick("r10_channel")
            channel = ("fresh", "mixed")[channel_index]
            require(source["channel"] == channel and source["accepted"] is True
                    and source["status"] == "completed" and len(source["cells"]) == 128,
                    "Complete original channel")
            extra = bounds["coarse"]["count_error" if channel == "fresh" else "mixed_error"]
            record = {"mu": row["mu"], "channel": channel, "delta": "1/8",
                      "arithmetic_upper": extra, "status": "started", "cells": []}
            result["current_r10_channel"] = record
            writer.save("RESULTS.json", result)
            maximum = F(0)
            original_maximum = F(0)
            for j, cell in enumerate(source["cells"]):
                budget.tick("r10_cell")
                require(cell["index"] == j and cell["status"] == "completed"
                        and F(cell["left"]) == j * F(3, 320)
                        and F(cell["right"]) == (j + 1) * F(3, 320)
                        and cell["gate"] is True, "Closed original time cell")
                old = F(cell["local_total_upper"])
                require(0 <= old <= F(1, 50), "Original ideal-space error")
                combined = old + extra
                record["cells"].append({
                    "index": j, "left": cell["left"], "right": cell["right"],
                    "original_upper": old, "combined_upper": combined,
                    "gate": combined <= F(1, 50)})
                maximum = max(maximum, combined)
                original_maximum = max(original_maximum, old)
            require(original_maximum == F(source["maximum_local_total_upper"]),
                    "Recomputed exact saved maximum")
            record.update(status="completed", original_maximum=original_maximum,
                          maximum_combined_upper=maximum,
                          passing_cells=sum(x["gate"] for x in record["cells"]),
                          accepted=all(x["gate"] for x in record["cells"]))
            artifact = writer.save("R10_COMPOSITION_%d_%s.json" % (index, channel), record)
            summary = {key: value for key, value in record.items() if key != "cells"}
            summary["artifact"] = artifact
            result["r10_composition"].append(summary)
            result["current_r10_channel"] = None
            writer.save("RESULTS.json", result)
    require(all(r["accepted"] for r in result["r10_composition"]),
            "Original 0.02 gate after uniform floating arithmetic")


def load_scientific_sources():
    for name in ("tools", "tools.hcsn", "tools.hcsn.state_generator_20261230_r5",
                 "tools.hcsn.ctmc_uniform_arithmetic_20261231_r16"):
        require(name not in sys.modules, "No preimported scientific namespace")
        package = ModuleType(name)
        package.__path__ = [str(REPO / Path(*name.split(".")))]
        package.__package__ = name
        sys.modules[name] = package
        if "." in name:
            parent, child = name.rsplit(".", 1)
            setattr(sys.modules[parent], child, package)
    paths = (R5_ARITHMETIC, str((HERE / "uniform_bounds.py").relative_to(REPO)),
             str((HERE / "poisson_any.py").relative_to(REPO)))
    loaded = []
    for relative in paths:
        name = relative[:-3].replace("/", ".")
        require(name not in sys.modules, "No preimported scientific module")
        spec = importlib.util.spec_from_file_location(name, REPO / relative)
        require(spec is not None and spec.loader is not None, "Fixed source loader")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        parent, child = name.rsplit(".", 1)
        setattr(sys.modules[parent], child, module)
        require(Path(module.__file__).resolve() == (REPO / relative).resolve(),
                "Actual imported path")
        loaded.append(module)
    return loaded


def environment():
    require(sys.platform == "linux" and sys.implementation.name == "cpython"
            and sys.version_info[:2] in ((3, 12), (3, 13), (3, 14)),
            "Frozen standard-library Linux CPython")
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode
            and not sys.flags.optimize, "Isolated original source execution")
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.max_exp == 1024, "IEEE binary64")
    require(len(os.sched_getaffinity(0)) == 1, "One actual CPU")
    require(resource.getrlimit(resource.RLIMIT_AS) == (192 << 20, 192 << 20),
            "Actual 192-MiB address-space limit")
    require(resource.getrlimit(resource.RLIMIT_CPU) == (45, 50),
            "Actual CPU limits")
    require(resource.getrlimit(resource.RLIMIT_FSIZE) == (4 << 20, 4 << 20),
            "Actual formal-profile 4-MiB file limit")
    libc = ctypes.CDLL(None)
    libc.fegetround.restype = ctypes.c_int
    require(libc.fegetround() == 0, "FE_TONEAREST")
    normal = float.fromhex("0x1p-1022")
    least = struct.unpack("<d", bytes.fromhex("0100000000000000"))[0]
    abi = {
        "python_gradual": struct.pack("<d", normal * 0.5).hex() == "0000000000000800",
        "python_subnormal_input": struct.pack("<d", least * 1.0).hex() == "0100000000000000",
        "tie_to_even_at_one": F.from_float(float(F(1) + F(1, 1 << 53))) == 1,
        "least_subnormal_fraction": F.from_float(least) == F(1, 1 << 1074),
    }
    require(all(abi.values()), "Actual arithmetic ABI")
    return {"python": sys.version, "affinity": sorted(os.sched_getaffinity(0)),
            "AS": resource.getrlimit(resource.RLIMIT_AS),
            "CPU": resource.getrlimit(resource.RLIMIT_CPU),
            "FSIZE": resource.getrlimit(resource.RLIMIT_FSIZE),
            "FE_TONEAREST": True, "abi": abi,
            "numpy_imported": "numpy" in sys.modules,
            "scope": "Python coefficient conversion ABI; no new NumPy matrix execution"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--provider", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    require(not output.exists() and output.parent.is_dir(), "Exclusive owned scientific output")
    output.mkdir()
    writer = Writer(output)
    budget = Budget(ENTRY_STARTED)
    result = {
        "schema": "hepta.hcsn.ctmc-uniform-arithmetic-qualification.v1",
        "request_id": REQUEST, "execution_id": str(uuid.uuid4()),
        "provider": args.provider, "status": "started", "acceptance": False,
        "checks": {}, "failures": [], "tables": [], "negative_controls": [],
        "active_time_sets": [], "current_table": None, "poisson_call_attempts": 0,
        "source_snapshot_attempts": 0, "source_snapshots_completed": 0,
        "input_read_attempts": 0, "input_reads_completed": 0,
        "new_ctmc_generators": 0, "new_ctmc_powers": 0,
        "new_ODE_solves": 0, "new_financial_evaluations": 0,
        "new_transcendental_library_calls": 0, "new_stochastic_paths": 0,
        "BP_calls": 0, "gradient_descent_steps": 0, "runtime_adopted": False,
        "scope": "Uniform arithmetic constants, rational-time Poisson interface, and "
                 "composition with saved ideal R10 bounds; no new matrix/power execution",
        "persistence_scope": "Completed table/channel files and stage snapshots; "
                             "ordinary exceptions retain current prefixes; OS kill may lose RAM suffix.",
    }
    before = None
    input_identity = None
    writer.save("RESULTS.json", result)
    try:
        result["environment"] = environment()
        result["checks"]["python_arithmetic_environment"] = True
        result["source_snapshot_attempts"] += 1
        before = snapshot()
        result["source_snapshots_completed"] += 1
        result["source_before"] = before
        result["input_read_attempts"] += 1
        raw, input_identity = read_fixed(args.input, INPUT_BYTES, INPUT_SHA)
        result["input_reads_completed"] += 1
        result["input_before"] = input_identity
        obj = parse(raw)
        result["checks"]["fixed_sources_and_input"] = True
        arithmetic, bounds_module, poisson = load_scientific_sources()
        result["source_imports"] = {m.__name__: str(m.__file__) for m in
                                    (arithmetic, bounds_module, poisson)}
        bounds = {}
        result["uniform_bounds"] = bounds
        result["bound_attempts"] = []
        for grid in ("coarse", "fine"):
            attempt = {"grid": grid, "status": "started"}
            result["bound_attempts"].append(attempt)
            writer.save("RESULTS.json", result)
            bounds[grid] = bounds_module.derive(grid, budget.tick)
            attempt["status"] = "completed"
            writer.save("RESULTS.json", result)
        result["checks"]["both_uniform_numeric_and_tail_bounds"] = all(
            row["tail_gate"] and row["numeric_gate"] for row in bounds.values())
        require(result["checks"]["both_uniform_numeric_and_tail_bounds"],
                "Both unchanged uniform numeric and tail gates")
        writer.save("RESULTS.json", result)
        times = (F(0), F(1, 1 << 1074), F(1, 7), F(1, 5), F(13, 20), F(6, 5))
        result["fixed_times"] = times
        for duration, expected in zip(times, (0, 1, 2, 2, 7, 12)):
            budget.tick("active_time_set_check")
            active = poisson.active_times(duration)
            require(len(active) == expected and len(set(active)) == len(active)
                    and all(0 < v <= duration for v in active),
                    "Fixed-delay exact active-time set")
            result["active_time_sets"].append({"time": duration, "times": active,
                                               "expected_count": expected, "accepted": True})
        invalid = (
            ("float_time", "coarse", 0.1),
            ("integer_time", "coarse", 0),
            ("boolean_time", "coarse", True),
            ("negative_time", "coarse", F(-1, 10)),
            ("time_above_window", "coarse", F(7, 5)),
            ("direct_time_bit_cap", "coarse", F(1, 1 << 1085)),
            ("unknown_grid", "other", F(1, 10)),
        )
        for name, grid, duration in invalid:
            budget.tick("time_negative_control")
            rejected = False
            try:
                poisson.admit_time(grid, duration)
            except ValueError as error:
                rejected = True
                detail = str(error)
            result["negative_controls"].append({
                "name": name, "rejected": rejected,
                "message": detail if rejected else "Unexpected acceptance"})
            require(rejected, "Frozen invalid direct-time input rejected")
        budget.tick("time_negative_control")
        rejected = False
        try:
            poisson.active_times(F(1, 1 << 1080))
        except ValueError as error:
            rejected = True
            detail = str(error)
        result["negative_controls"].append({
            "name": "high_level_delay_headroom", "rejected": rejected,
            "message": detail if rejected else "Unexpected acceptance"})
        require(rejected, "High-level query reserves exact-subtraction headroom")
        result["checks"]["eight_domain_controls"] = all(
            row["rejected"] for row in result["negative_controls"])
        result["checks"]["six_active_time_sets"] = len(result["active_time_sets"]) == 6
        writer.save("RESULTS.json", result)
        for grid in ("coarse", "fine"):
            for index, duration in enumerate(times):
                record = {}
                result["current_table"] = record
                writer.save("RESULTS.json", result)
                result["poisson_call_attempts"] += 1
                table = poisson.poisson_table(grid, duration, budget, record)
                require(record["status"] == "completed"
                        and len(record["weights"]) == table["K"] + 1,
                        "Complete bounded coefficient table")
                observed = F(0)
                for j, (row, value) in enumerate(zip(record["weights"], table["weights"])):
                    budget.tick("coefficient_checks")
                    exact = F.from_float(float.fromhex(row["float_hex"]))
                    require(exact == F.from_float(value) == F(row["stored_exact"]),
                            "Actual table and hexadecimal float identity")
                    low = F(int(row["low_count"]), 1 << 512)
                    high = F(int(row["high_count"]), 1 << 512)
                    error = max(abs(exact - low), abs(exact - high))
                    require(row["j"] == j and 0 <= low <= high <= 1
                            and error == row["coefficient_error"],
                            "Stored outward coefficient ledger")
                    observed += error
                proof = bounds[grid]
                accepted = (observed == table["epsilon"] == record["coefficient_l1_error"]
                            and observed <= proof["weight_l1_error"]
                            and table["tail"] <= proof["recorded_geometric_tail"]
                            and table["mass"] <= 1 + proof["weight_l1_error"])
                record["uniform_bound_checks_accepted"] = accepted
                artifact = writer.save("POISSON_%s_%02d.json" % (grid, index), record)
                result["tables"].append({
                    "grid": grid, "time": duration, "K": table["K"],
                    "weights": len(table["weights"]), "actual_l1_error": observed,
                    "actual_tail_ledger": table["tail"], "actual_mass": table["mass"],
                    "accepted": accepted, "artifact": artifact,
                    "exp_seed_attempted": record["exp_seed_attempted"],
                    "exp_seed_completed": record["exp_seed_completed"]})
                result["current_table"] = None
                writer.save("RESULTS.json", result)
                require(accepted, "Actual coefficient ledger below all-time bounds")
        result["checks"]["twelve_coefficient_tables"] = (
            len(result["tables"]) == 12 and all(row["accepted"] for row in result["tables"]))
        compose_r10(obj, bounds, budget, result, writer)
        result["checks"]["six_channels_768_original_cells_composed"] = (
            len(result["r10_composition"]) == 6
            and sum(row["passing_cells"] for row in result["r10_composition"]) == 768)
        result["checks"]["exact_completed_counts"] = (
            budget.counts == LIMITS and not budget.blocked
            and len(budget.events) == 12
            and all(row["status"] == "completed" for row in budget.events))
        require(result["checks"]["exact_completed_counts"], "All fixed R16 operation counts")
        result["status"] = "computed"
    except BaseException as error:
        result["status"] = "failed"
        result["failures"].append({"type":type(error).__name__, "message":str(error)})
    finally:
        try:
            result["source_snapshot_attempts"] += 1
            after = snapshot()
            result["source_snapshots_completed"] += 1
            result["source_after"] = after
            result["checks"]["source_postflight"] = before is not None and after == before
        except BaseException as error:
            result["checks"]["source_postflight"] = False
            result["failures"].append({"phase": "source_postflight", "error": repr(error)})
        try:
            result["input_read_attempts"] += 1
            _, after_input = read_fixed(args.input, INPUT_BYTES, INPUT_SHA)
            result["input_reads_completed"] += 1
            result["input_after"] = after_input
            result["checks"]["input_postflight"] = (
                input_identity is not None and after_input == input_identity)
        except BaseException as error:
            result["checks"]["input_postflight"] = False
            result["failures"].append({"phase": "input_postflight", "error": repr(error)})
        try:
            files = sorted(output.iterdir())
            result["checks"]["bounded_output_prefix"] = (
                all(path.is_file() and not path.is_symlink()
                    and path.stat().st_size <= ARTIFACT_CAP
                    and not path.name.endswith(".pending") for path in files)
                and sum(path.stat().st_size for path in files) <= TOTAL_CAP)
            result["stable_artifacts"] = []
            for path in files:
                if path.name == "RESULTS.json":
                    continue
                _, item = read_fixed(path)
                result["stable_artifacts"].append({"name": path.name, **item})
        except BaseException as error:
            result["checks"]["bounded_output_prefix"] = False
            result["failures"].append({"phase": "artifact_postflight", "error": repr(error)})
        result["scientific_seconds_before_final_result"] = time.monotonic() - ENTRY_STARTED
        result["checks"]["scientific_thirty_seconds"] = (
            result["scientific_seconds_before_final_result"] <= SCIENCE_SECONDS)
        result["budget"] = budget.receipt()
        result["new_poisson_table_attempts"] = result["poisson_call_attempts"]
        result["admitted_poisson_tables"] = budget.counts["weight_table"]
        result["completed_poisson_tables"] = sum(e["status"] == "completed" for e in budget.events)
        seed_records = result["tables"] + ([result["current_table"]] if result["current_table"] else [])
        result["new_positive_time_exp_seed_attempts"] = sum(r.get("exp_seed_attempted", False) for r in seed_records)
        result["completed_positive_time_exp_seeds"] = sum(r.get("exp_seed_completed", False) for r in seed_records)
        result["completed_49_term_series_blocks"] = budget.counts["exp_series_term"] // 49
        expected_checks = {
            "python_arithmetic_environment", "fixed_sources_and_input",
            "both_uniform_numeric_and_tail_bounds", "eight_domain_controls",
            "six_active_time_sets", "twelve_coefficient_tables",
            "six_channels_768_original_cells_composed", "exact_completed_counts",
            "source_postflight", "input_postflight", "bounded_output_prefix",
            "scientific_thirty_seconds",
        }
        accepted = (result["status"] == "computed" and not result["failures"]
                    and set(result["checks"]) == expected_checks
                    and all(value is True for value in result["checks"].values()))
        result["acceptance"] = accepted
        result["status"] = "completed" if accepted else "failed"
        result["artifact_writes_before_final_result"] = {
            "attempts": writer.attempts, "completed": writer.completed,
            "records": writer.records}
        result["source_snapshot_calls_expected_on_success"] = 2
        result["full_input_reads_expected_on_success"] = 2
        result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        result["process_pid"] = os.getpid()
        result["child_processes_started"] = 0
        result["acceptance_requires_outer_terminal_and_archive"] = True
        try:
            final = writer.save("RESULTS.json", result)
            receipt = {
                "schema": "hepta.hcsn.r16.execution-receipt.v1",
                "request_id": REQUEST, "execution_id": result["execution_id"],
                "acceptance": accepted, "status": result["status"], "result": final,
                "elapsed_through_result_write_seconds": time.monotonic() - ENTRY_STARTED,
                "new_poisson_table_attempts": result["new_poisson_table_attempts"],
                "new_ctmc_powers": 0, "new_ODE_solves": 0}
            writer.save("EXECUTION_RECEIPT.json", receipt)
            print(json.dumps(receipt, sort_keys=True), flush=True)
        except BaseException as error:
            print(json.dumps({"acceptance": False, "phase": "terminal_write",
                              "error": repr(error), "execution_id": result["execution_id"],
                              "prior_prefixes_require_outer_collection": True}), flush=True)
            return 3
    return 0 if result["acceptance"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
