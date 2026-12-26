"""Original Owner: one real PEN integration build, exact inventory and three isolated test runs."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import stat
import time
import byte_inputs as bio
import worker_checks as checks

NAMES = (
    "real_eight_rows_preserve_native_words_and_complete_state",
    "invalid_input_preserves_original_error_and_zero_model_work",
    "failed_decoder_keeps_completed_cells_and_attempted_logits",
)
TRACE_RECORDS = []
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "actual_list_names": [], "cases": [{"name": n, "status": "not_run",
    "passed": False, "first_error": None} for n in NAMES]}


class Meter:
    aggregate_limit = 2 * 1024 ** 3
    last_completed_ns = None
    last_completed_source = None

    def __init__(self, output):
        self.assets = Path(output)
        self.samples = []

    def sample(self, root, deadline, strict=False):
        bio.require(Path(root) == self.assets and self.assets.resolve(strict=True) ==
                    self.assets, "single_new_golden_disk_root")
        bio.require(len(self.samples) < 96, "finite_complete_disk_samples")
        row = {"root": str(self.assets), "started_ns": time.monotonic_ns(),
            "completed_ns": None, "complete": False, "bytes": 0, "files": 0,
            "directories": 0, "transient_absent": 0, "first_error": None}
        self.samples.append(row)
        def onerror(exc):
            if isinstance(exc, FileNotFoundError) and not strict and exc.filename and \
                    Path(exc.filename).is_relative_to(self.assets / "target"):
                row["transient_absent"] += 1
                return
            raise exc
        try:
            for directory, dirs, files in os.walk(self.assets, followlinks=False, onerror=onerror):
                bio.check_time(deadline)
                row["directories"] += 1
                bio.require(row["directories"] <= 20000, "owned_directory_sample_bound")
                for name in dirs:
                    p = Path(directory) / name
                    try:
                        st = p.lstat()
                    except FileNotFoundError:
                        bio.require(not strict and p.is_relative_to(self.assets / "target"),
                                    "only_active_target_transient_directory")
                        row["transient_absent"] += 1
                        continue
                    bio.require(stat.S_ISDIR(st.st_mode), "no_owned_directory_symlink")
                for name in files:
                    bio.check_time(deadline)
                    p = Path(directory) / name
                    try:
                        st = p.lstat()
                    except FileNotFoundError:
                        bio.require(not strict and p.is_relative_to(self.assets / "target"),
                                    "only_active_target_transient_file")
                        row["transient_absent"] += 1
                        continue
                    bio.require(stat.S_ISREG(st.st_mode) and st.st_nlink >= 1,
                                "owned_regular_file")
                    row["bytes"] += st.st_size
                    row["files"] += 1
                    bio.require(row["files"] <= 60000 and
                        row["bytes"] <= self.aggregate_limit, "golden_owned_disk_cap")
            row["complete"] = True
            row["completed_ns"] = time.monotonic_ns()
            self.last_completed_ns = row["completed_ns"]
            self.last_completed_source = dict(row)
            return row["bytes"]
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def report(self):
        return {"scope": "new independent PEN trace output, workspace, local vendor and target only",
            "old_workspace_target_cache_writes_requested": False,
            "logical_path_bytes_count_hardlinks_each_time": True,
            "aggregate_limit": self.aggregate_limit, "samples": self.samples}


def select(stdout, workspace, target, deadline):
    rows, finished = [], []
    lines = stdout.splitlines()
    bio.require(len(lines) <= 20000, "bounded_cargo_json_lines")
    crate = workspace / "codex-rs/hepta-neuron"
    for line in lines:
        bio.check_time(deadline)
        entry = json.loads(line)
        if entry.get("reason") == "build-finished":
            finished.append(entry)
        if entry.get("reason") != "compiler-artifact":
            continue
        item = entry["target"]
        if item["name"] != "hcsn_pen_trace" or entry["profile"]["test"] is not True:
            continue
        bio.require(entry["manifest_path"] == str(crate / "Cargo.toml") and
            item["kind"] == ["test"] and item["crate_types"] == ["bin"] and
            item["src_path"] == str(crate / "tests/hcsn_pen_trace.rs") and
            type(entry.get("executable")) is str and entry["executable"],
            "actual_fixed_PEN_integration_test_target")
        rows.append(entry)
    bio.require(len(finished) == len(rows) == 1 and finished[0]["success"] is True,
                "one_successful_real_PEN_integration_build")
    path = Path(rows[0]["executable"])
    bio.require(str(path) in rows[0]["filenames"] and path.resolve(strict=True) == path and
        path.is_relative_to(target) and os.access(path, os.X_OK), "new_target_executable")
    pin, _, metadata = bio.read_file(path, deadline, 512 * 1024 ** 2)
    return {"path": str(path), "pin": pin, "metadata": metadata,
            "compiler_artifact": rows[0], "build_finished": finished[0]}


def trace_output(raw, row, index, plan, deadline):
    """Retain full JSON traces; remove only their bytes from the Rust harness text."""
    expected_ids = (plan["row_ids"], [], [65535])[index]
    expected_model = plan["model"]["sha256"] if index == 0 else plan["negative_model"]["sha256"]
    found, clean, summaries = [], [], []
    for line in raw.decode("utf-8").splitlines(keepends=True):
        bio.check_time(deadline)
        at = line.find("{")
        if at < 0:
            clean.append(line)
            continue
        prefix, encoded = line[:at], line[at:].rstrip("\r\n")
        bio.require(prefix in ("", "test " + row["name"] + " ... ") and
                    len(encoded.encode()) <= 65536, "bounded_trace_line_and_exact_harness_prefix")
        trace = json.loads(encoded)
        bio.require(type(trace) is dict and trace.get("schema") == "hepta.pen-native-trace.v1" and
                    len(found) < len(expected_ids) and trace["row_id"] == expected_ids[len(found)] and
                    trace["model_sha256"] == expected_model and
                    trace["rows_sha256"] == plan["rows"]["sha256"] and
                    trace["model_duration_word"] == 1045220557 and
                    trace["physical_price"] is trace["physical_wall_duration"] is None,
                    "actual_trace_identity_and_scope")
        count = 0
        def word(value):
            nonlocal count
            bio.require(type(value) is int and 0 <= value <= 0xffffffff, "native_F32_word")
            count += 1
        def vector(values, size):
            bio.require(type(values) is list and len(values) == size, "fixed_trace_vector")
            for value in values:
                word(value)
        word(trace["model_duration_word"])
        bio.require(type(trace["raw_points"]) is list and len(trace["raw_points"]) == 16 and
                    all(type(v) is int and 0 <= v <= 100 for v in trace["raw_points"]) and
                    type(trace["normalized"]) is list and len(trace["normalized"]) == 8,
                    "complete_original_eight_input_points")
        for values in trace["normalized"]:
            vector(values, 2)
        word(trace["decay"])
        bio.require(type(trace["cells"]) is list and len(trace["cells"]) == 192,
                    "complete_192_observed_cells")
        for i, cell in enumerate(trace["cells"]):
            bio.check_time(deadline)
            bio.require(cell["point"] == i // 24 and cell["cell"] == i % 24, "exact_trace_cell_order")
            vector(cell["before"], 4)
            vector(cell["after"], 4)
            for name in ("drive", "free", "phase", "shape"):
                word(cell[name])
            if cell["remainder"] is not None:
                word(cell["remainder"])
        vector(trace["features"], 48)
        vector(trace["attempted_logits"], 10)
        bio.require(trace["active_cell"] is None and
                    trace["stage"] == ("Complete" if index == 0 else "Readout"),
                    "actual_completed_or_negative_decoder_boundary")
        if index == 0:
            bio.require(trace["result"]["ok"] is True, "successful_original_row")
            vector(trace["result"]["logits"], 10)
        else:
            bio.require(trace["result"] == {"ok": False, "error": "Arithmetic"},
                        "original_expected_decoder_rejection")
        work = trace["work"]
        fixed = {"normalized_coordinates": 16, "cells_started": 192, "cells_completed": 192,
                 "decay_f64_exp": 1, "projection_fma": 192, "table_fma": 384,
                 "readout_fma": 480, "sigmoid_exp": 384, "shape_exp": 192}
        bio.require(all(type(work[k]) is int and work[k] == v for k, v in fixed.items()) and
                    type(work["hit_ln"]) is int and 0 <= work["hit_ln"] <= 192 and
                    work["hit_ln"] == work["hit_exp"] == work["hit_expm1"],
                    "actual_trace_model_work_accounting")
        bio.require(len(TRACE_RECORDS) < 9 and
                    count + sum(r["f32_words"] for r in OBSERVED.get("trace_records", [])) <= 23228,
                    "finite_total_trace_export_words")
        TRACE_RECORDS.append(trace)
        summary = {"row_id": trace["row_id"], "model_sha256": trace["model_sha256"],
                   "raw_JSON_pin": {"bytes": len(encoded.encode()), "sha256": sha256(encoded.encode()).hexdigest()},
                   "f32_words": count, "work": work, "case": row["name"]}
        OBSERVED.setdefault("trace_records", []).append(summary)
        summaries.append(summary)
        found.append(trace["row_id"])
        clean.append(prefix)
    row["trace_records"] = summaries
    bio.require(found == expected_ids, "exact_case_trace_inventory")
    return "".join(clean)


def run(plan, workspace, output, env, compiler, deadline, meter):
    target = output / "target"
    argv = [str(Path(compiler["toolchain"]) / "bin/cargo"), "test", "--offline", "--locked",
        "--manifest-path", str(workspace / "codex-rs/Cargo.toml"), "-p",
        "codex-hepta-neuron", "--test", "hcsn_pen_trace", "--no-run",
        "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu", "-j", "1", "--message-format=json"]
    bio.require(plan["names"] == list(NAMES) and argv[1:] == plan["compile_argv"][1:],
                "same_fixed_PEN_names_and_compile_profile")
    OBSERVED["compile"] = "started"
    streams, _ = checks.command(argv, workspace / "codex-rs", env, output,
        "compile_real_pen_trace", deadline, 420, 16 * 1024 ** 2, meter)
    artifact = select(streams["stdout"], workspace, target, deadline)
    OBSERVED.update(compile="completed", artifact=artifact)
    OBSERVED["listing"] = "started"
    streams, _ = checks.command([artifact["path"], "--list"], workspace / "codex-rs", env,
        output, "pen_trace_list", deadline, 10, 1024 ** 2, meter)
    text = streams["stdout"].decode("utf-8")
    names = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
    OBSERVED["actual_list_names"] = names
    bio.require(len(names) == 3 and set(names) == set(NAMES) and
        re.search(r"(?m)^3 tests, 0 benchmarks$", text) is not None,
        "exact_three_PEN_names_no_empty_filter")
    OBSERVED["listing"] = "completed"
    for index, row in enumerate(OBSERVED["cases"]):
        row["status"] = "started"
        try:
            streams, item = checks.command([artifact["path"], row["name"], "--exact",
                "--nocapture", "--test-threads=1"], workspace / "codex-rs", env, output,
                "pen_trace_case" + str(index + 1), deadline, 30, 1024 ** 2, meter)
            text = trace_output(streams["stdout"], row, index, plan, deadline)
            actual = re.findall(r"(?m)^test ([^\r\n]+) \.\.\.\s*ok$", text)
            row["actual_names"] = actual
            row["summary_present"] = re.search(
                r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out;", text) is not None
            bio.require(actual == [row["name"]] and row["summary_present"] and
                "running 1 test" in text, "exact_nonempty_test_count_no_skips")
            row.update(status="completed", passed=True,
                       command=item["name"], stdout_pin=item["stdout_pin"])
        except BaseException as exc:
            row["status"] = "incomplete"
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
    bio.require(len(checks.OBSERVED) == 5 and all(c["complete"] is True for c in checks.OBSERVED),
                "exact_five_original_owner_commands")
    bio.require(len(TRACE_RECORDS) == 9 and
                [r["row_id"] for r in TRACE_RECORDS] == plan["row_ids"] + [65535],
                "all_nine_complete_native_trace_records")
    return artifact
