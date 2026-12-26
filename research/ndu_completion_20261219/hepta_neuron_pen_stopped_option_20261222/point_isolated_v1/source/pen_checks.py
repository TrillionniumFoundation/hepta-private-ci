"""Original Owner: one independent point-state integration build and three exact tests."""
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
    "point_full_eight_rows_preserve_words",
    "point_early_emit_retains_prefix_and_stops_work",
    "point_budget_rejections_and_failed_head_preserve_account",
)
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "point_counter_assertions_complete": False, "actual_primitive_counter_dump": None,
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
        return {"scope": "new independent PEN point-state output, workspace, local vendor and target only",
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
        if item["name"] != "hcsn_pen_point" or entry["profile"]["test"] is not True:
            continue
        bio.require(entry["manifest_path"] == str(crate / "Cargo.toml") and
            item["kind"] == ["test"] and item["crate_types"] == ["bin"] and
            item["src_path"] == str(crate / "tests/hcsn_pen_point.rs") and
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


def run(plan, workspace, output, env, compiler, deadline, meter):
    target = output / "target"
    argv = [str(Path(compiler["toolchain"]) / "bin/cargo"), "test", "--offline", "--locked",
        "--manifest-path", str(workspace / "codex-rs/Cargo.toml"), "-p",
        "codex-hepta-neuron", "--test", "hcsn_pen_point", "--no-run",
        "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu", "-j", "1", "--message-format=json"]
    bio.require(plan["names"] == list(NAMES) and argv[1:] == plan["compile_argv"][1:],
                "same_fixed_PEN_names_and_compile_profile")
    OBSERVED["compile"] = "started"
    streams, _ = checks.command(argv, workspace / "codex-rs", env, output,
        "compile_real_pen_point", deadline, 420, 16 * 1024 ** 2, meter)
    artifact = select(streams["stdout"], workspace, target, deadline)
    OBSERVED.update(compile="completed", artifact=artifact)
    OBSERVED["listing"] = "started"
    streams, _ = checks.command([artifact["path"], "--list"], workspace / "codex-rs", env,
        output, "pen_point_list", deadline, 10, 1024 ** 2, meter)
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
                "pen_point_case" + str(index + 1), deadline, 30, 1024 ** 2, meter)
            text = streams["stdout"].decode("utf-8")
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
    OBSERVED["point_counter_assertions_complete"] = True
    return artifact
