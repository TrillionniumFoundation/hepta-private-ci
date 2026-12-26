"""Original Owner: one independent joint portfolio integration build and three exact tests."""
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
    "joint_integer_dp_matches_all_action_orders",
    "joint_policy_runs_real_points_and_pays_both_heads",
    "joint_global_budget_closed_output_and_partial_failure",
)
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "portfolio_assertions_complete": False, "actual_primitive_counter_dump": None,
    "records": [], "Root_JS_oracle_comparison": None,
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
        # Owner receipts must keep the value observed before any later sample.
        samples = json.loads(json.dumps(self.samples, allow_nan=False))
        return {"scope": "new independent PEN joint portfolio output, workspace, local vendor and target only",
            "old_workspace_target_cache_writes_requested": False,
            "logical_path_bytes_count_hardlinks_each_time": True,
            "aggregate_limit": self.aggregate_limit, "samples": samples}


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
        if item["name"] != "hcsn_pen_portfolio" or entry["profile"]["test"] is not True:
            continue
        bio.require(entry["manifest_path"] == str(crate / "Cargo.toml") and
            item["kind"] == ["test"] and item["crate_types"] == ["bin"] and
            item["src_path"] == str(crate / "tests/hcsn_pen_portfolio.rs") and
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


def unsigned(value, maximum=2 ** 64 - 1):
    return type(value) is int and 0 <= value <= maximum


def vector(value, size, maximum=2 ** 64 - 1):
    return type(value) is list and len(value) == size and all(unsigned(x, maximum) for x in value)


def record_shape(index, value):
    bio.require(type(value) is dict, "portfolio_record_object")
    schemas = ("hepta.pen-portfolio.dp-rows.v1", "hepta.pen-portfolio.real-prefix.v1",
               "hepta.pen-portfolio.failure-prefix.v1")
    bio.require(value.get("schema") == schemas[index], "one_fixed_portfolio_record_schema")
    if index == 0:
        bio.require(set(value) == {"schema", "rows", "states", "complete_action_words",
                    "real_task_utility"} and value["real_task_utility"] is None and
                    value["states"] == 40 and value["complete_action_words"] == 88 and
                    type(value["rows"]) is list and len(value["rows"]) == 40,
                    "complete_forty_rows_and_no_invented_task_utility")
        wanted = {(case, a, b, paid) for case in (1, 2, 3) for a in (0, 1)
                  for b in (0, 1) for paid in range(4) if a + b <= (2 if case == 1 else 1)}
        observed = set()
        for row in value["rows"]:
            bio.require(type(row) is dict and set(row) == {"case", "points", "paid",
                "numerator", "denominator", "action", "complete_action_words"} and
                unsigned(row["case"], 3) and vector(row["points"], 2, 1) and
                unsigned(row["paid"], 3) and type(row["numerator"]) is str and
                re.fullmatch(r"0|-?[1-9][0-9]{0,15}", row["numerator"]) is not None and
                row["denominator"] == ("256" if row["case"] == 1 else "128") and
                (row["action"] is None or unsigned(row["action"], 3)) and
                unsigned(row["complete_action_words"], 14) and row["complete_action_words"] > 0,
                "bounded_exact_integer_row_fields")
            key = (row["case"], *row["points"], row["paid"])
            bio.require(key in wanted and key not in observed and
                        (row["action"] is None) == (row["paid"] == 3), "unique_full_state_row")
            observed.add(key)
        bio.require(observed == wanted and sum(r["complete_action_words"] for r in value["rows"]) == 88,
                    "entire_fixed_state_inventory_and_words")
    elif index == 1:
        bio.require(set(value) == {"schema", "ids", "stops", "logit_words", "spikes", "used",
            "remaining", "reference_words", "reference_spikes", "reference_begins", "reference_points",
            "reference_heads", "portfolio_admitted", "portfolio_settled", "physical_price", "task_utility"} and
            value["ids"] == [0, 1] and value["stops"] == [1, 0] and
            value["reference_begins"] == 4 and value["reference_points"] == 2 and
            value["reference_heads"] == 4 and value["portfolio_admitted"] == value["portfolio_settled"] == 3,
            "fixed_real_prefix_and_paid_reference_counts")
        bio.require(type(value["logit_words"]) is list and len(value["logit_words"]) == 2 and
            all(vector(words, 10, 2 ** 32 - 1) for words in value["logit_words"]) and
            vector(value["spikes"], 2, 65535) and vector(value["used"], 15) and vector(value["remaining"], 15) and
            type(value["reference_words"]) is list and len(value["reference_words"]) == 2 and
            all(type(pair) is list and len(pair) == 2 and
                all(vector(words, 10, 2 ** 32 - 1) for words in pair) for pair in value["reference_words"]) and
            type(value["reference_spikes"]) is list and len(value["reference_spikes"]) == 2 and
            all(vector(pair, 2, 65535) for pair in value["reference_spikes"]), "complete_real_words_and_work")
        bio.require(all(value["logit_words"][i] == value["reference_words"][i][stop] and
                        value["spikes"][i] == value["reference_spikes"][i][stop]
                        for i, stop in enumerate(value["stops"])), "selected_paid_reference_word_parity")
    else:
        bio.require(set(value) == {"schema", "budget_used", "budget_output_spikes",
            "budget_attempts_recorded", "budget_step_invocations", "partial_used", "partial_held",
            "partial_error", "physical_price", "task_utility"} and vector(value["budget_used"], 15) and
            vector(value["budget_output_spikes"], 2, 65535) and value["budget_attempts_recorded"] == 40 and
            value["budget_step_invocations"] == 41 and
            value["partial_used"] == [2, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0] and
            value["partial_held"] == [0] * 15 and value["partial_error"] == "Some(Child(Native(Arithmetic)))",
            "retained_failed_projection_prefix_and_first_error")
    if index:
        bio.require(value["physical_price"] is None and value["task_utility"] is None,
                    "physical_price_and_real_task_utility_unknown")


def capture_record(stdout, index, name, row, deadline):
    bio.require(len(stdout) <= 1024 ** 2, "original_test_stdout_cap")
    clean, count = [], 0
    lines = stdout.decode("utf-8").splitlines(keepends=True)
    bio.require(len(lines) <= 256, "fixed_test_line_bound")
    for line in lines:
        bio.check_time(deadline)
        at = line.find("{")
        if at < 0:
            clean.append(line)
            continue
        prefix, raw = line[:at], line[at:].rstrip("\r\n")
        bio.require(prefix in ("", "test " + name + " ... ") and count == 0 and
                    len(raw.encode("utf-8")) <= 65536, "one_bounded_record_and_original_harness_prefix")
        value = json.loads(raw)
        saved = {"case": name, "record_pin": {"bytes": len(raw.encode("utf-8")),
                 "sha256": sha256(raw.encode("utf-8")).hexdigest()}, "record": value, "accepted": False}
        OBSERVED["records"].append(saved)
        row["record_index"] = len(OBSERVED["records"]) - 1
        record_shape(index, value)
        saved["accepted"] = True
        count += 1
        clean.append(prefix)
    bio.require(count == 1, "exactly_one_complete_portfolio_record")
    return "".join(clean)


def run(plan, workspace, output, env, compiler, deadline, meter):
    target = output / "target"
    argv = [str(Path(compiler["toolchain"]) / "bin/cargo"), "test", "--offline", "--locked",
        "--manifest-path", str(workspace / "codex-rs/Cargo.toml"), "-p",
        "codex-hepta-neuron", "--test", "hcsn_pen_portfolio", "--no-run",
        "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu", "-j", "1", "--message-format=json"]
    bio.require(plan["names"] == list(NAMES) and argv[1:] == plan["compile_argv"][1:],
                "same_fixed_PEN_names_and_compile_profile")
    OBSERVED["compile"] = "started"
    streams, _ = checks.command(argv, workspace / "codex-rs", env, output,
        "compile_real_pen_portfolio", deadline, 420, 16 * 1024 ** 2, meter)
    artifact = select(streams["stdout"], workspace, target, deadline)
    OBSERVED.update(compile="completed", artifact=artifact)
    OBSERVED["listing"] = "started"
    streams, _ = checks.command([artifact["path"], "--list"], workspace / "codex-rs", env,
        output, "pen_portfolio_list", deadline, 10, 1024 ** 2, meter)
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
                "pen_portfolio_case" + str(index + 1), deadline, 30, 1024 ** 2, meter)
            text = capture_record(streams["stdout"], index, row["name"], row, deadline)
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
    bio.require(len(OBSERVED["records"]) == 3 and all(r["accepted"] for r in OBSERVED["records"]),
                "three_original_full_records_retained")
    OBSERVED["portfolio_assertions_complete"] = True
    return artifact
