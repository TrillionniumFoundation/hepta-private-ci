"""Six original Owner commands; exact new HIA80 records and four Rust tests."""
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
    "hia_scalar_domain_masks_and_ties",
    "hia_fifteen_coordinate_budget_boundaries",
    "hia_real_two_output_owner_matches_original",
    "hia_rejection_unknown_prefix_and_child_failure",
)
FFI_COUNTS = (70, 0, 9, 1)
MAX_SCORE = 2674012278751232
BIAS = 1337006139375616
RECORDS = []
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "hia_assertions_complete": False, "actual_primitive_counter_dump": None,
    "records": [], "native_read_reservations": [], "parsed_only_FFI_intents": 0, "parsed_only_FFI_returns": 0,
    "failed_case_work_may_be_unparsed": True,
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
        return {"scope": "new independent HIA portfolio output, workspace, local vendor and target only",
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
        if item["name"] != "hcsn_pen_portfolio_hia" or entry["profile"]["test"] is not True:
            continue
        bio.require(entry["manifest_path"] == str(crate / "Cargo.toml") and
            item["kind"] == ["test"] and item["crate_types"] == ["bin"] and
            item["src_path"] == str(crate / "tests/hcsn_pen_portfolio_hia.rs") and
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


def scalar(args):
    bio.require(vector(args, 5), "five_unsigned_ABI_words")
    scores, mask = args[:4], args[4]
    if mask > 15 or any(q > MAX_SCORE for q in scores):
        return 0
    legal = [i for i in range(4) if mask & (1 << i)]
    return 0 if not legal else max(legal, key=lambda i: (scores[i], -i)) + 1


def budget(value):
    bio.require(type(value) is dict and set(value) ==
        {"points", "paid", "mode", "used", "remaining", "held"} and vector(value["points"], 2, 1) and
        unsigned(value["paid"], 3) and value["mode"] in ("Ready", "Complete", "Failed") and
        all(vector(value[k], 15) for k in ("used", "remaining", "held")), "complete_fifteen_coordinate_snapshot")
    total = [sum(value[k][i] for k in ("used", "remaining", "held")) for i in range(15)]
    bio.require(vector(total, 15), "no_budget_coordinate_overflow")
    return total


def log_shape(log):
    work_names = {"attempts", "position_reads", "row_reads", "candidate_slots", "successor_reads",
        "fee_products", "halvings", "subtractions", "bias_additions", "factor_shifts", "range_checks",
        "unsigned_conversions", "budget_coordinates", "budget_snapshots", "budget_words_copied",
        "abi_words", "callback_started", "callback_returned", "callback_errors", "return_checks",
        "owner_started", "owner_returned"}
    bio.require(type(log) is dict and set(log) == {"work", "records", "first_error"} and
        type(log["work"]) is dict and set(log["work"]) == work_names and
        all(unsigned(v, 65535) for v in log["work"].values()) and
        type(log["records"]) is list and 1 <= len(log["records"]) <= 40 and
        log["work"]["attempts"] == len(log["records"]), "bounded_complete_adapter_log")
    for i, r in enumerate(log["records"], 1):
        bio.require(type(r) is dict and set(r) == {"attempt", "before", "backups", "denominator",
            "profile_mask", "resource_mask", "arguments", "expected", "returned", "after",
            "completed", "callback_error", "error"} and r["attempt"] == i and
            type(r["completed"]) is bool and unsigned(r["profile_mask"], 15) and
            unsigned(r["resource_mask"], 15) and
            r["resource_mask"] & ~r["profile_mask"] == 0 and
            type(r["backups"]) is list and len(r["backups"]) == 4 and
            type(r["denominator"]) is str and re.fullmatch(r"[1-9][0-9]{0,15}", r["denominator"]),
            "full_fixed_adapter_record")
        total = budget(r["before"])
        if r["after"] is not None:
            bio.require(budget(r["after"]) == total and r["after"]["held"] == [0] * 15,
                        "original_fifteen_coordinate_sum_and_released_hold")
        bio.require(vector(r["arguments"], 5) and r["arguments"][4] == r["resource_mask"] and
            unsigned(r["expected"], 4) and r["expected"] > 0 and
            scalar(r["arguments"]) == r["expected"], "exact_bias_mask_tie_and_expected")
        for j, value in enumerate(r["backups"]):
            if r["profile_mask"] & (1 << j):
                bio.require(type(value) is str and re.fullmatch(r"0|-?[1-9][0-9]{0,15}", value) and
                    -BIAS <= int(value) <= BIAS and r["arguments"][j] == int(value) + BIAS,
                    "one_common_bias_only_on_legal_scores")
            else:
                bio.require(value is None and r["arguments"][j] == 0, "absent_backup_has_no_score")
        bio.require(r["returned"] is None or unsigned(r["returned"]), "bounded_returned_code")


def ledger_shape(value, intents, count, elf):
    fields = {"schema", "elf_path", "elf_bytes", "elf_sha256", "abi", "original_stamp",
        "work", "calls", "first_error", "no_dlclose", "physical_price", "compiler_or_machine_proof", "success"}
    bio.require(type(value) is dict and set(value) == fields and value["success"] is True and
        value["first_error"] is None and value["no_dlclose"] is True and
        value["physical_price"] is value["compiler_or_machine_proof"] is None and
        value["elf_path"] == elf["path"] and
        {"bytes": value["elf_bytes"], "sha256": value["elf_sha256"]} == elf["pin"] and
        value["abi"] == "SysV AMD64 (u64,u64,u64,u64,u64)->u64", "accepted_ELF_ledger")
    m = elf["metadata"]
    stamp = dict(zip(("dev", "ino", "mode", "uid", "gid", "nlink", "size"), m[:7]))
    stamp.update(mtime=m[7] // 1000000000, mtime_nsec=m[7] % 1000000000,
                 ctime=m[8] // 1000000000, ctime_nsec=m[8] % 1000000000)
    bio.require(value["original_stamp"] == stamp, "same_outer_and_held_FD_full_identity")
    w = value["work"]
    exact = {"open_attempts": 1, "open_returned": 1, "checkpoints": 3,
        "loads_started": 1, "loads_returned": 1, "symbol_lookups": 1,
        "intents": count, "ffi_started": count, "ffi_returned": count, "close_return": 0,
        "returned_bytes": 3 * elf["pin"]["bytes"], "hash_bytes": 3 * elf["pin"]["bytes"],
        "requested_bytes": 3 * (elf["pin"]["bytes"] + 1)}
    bio.require(type(w) is dict and set(w) == set(exact) | {"read_calls", "ffi_ns", "load_ns"} and
        all(type(w[k]) is int and w[k] == v for k, v in exact.items()) and
        unsigned(w["read_calls"], 32) and w["read_calls"] >= 6 and
        unsigned(w["ffi_ns"]) and unsigned(w["load_ns"]), "complete_FFI_load_read_close_work")
    bio.require(type(value["calls"]) is list and len(value["calls"]) == len(intents) == count,
                "exact_intent_and_return_counts")
    for i, (intent, pair) in enumerate(zip(intents, value["calls"]), 1):
        bio.require(set(intent) == {"schema", "call", "arguments"} and intent["call"] == i and
            type(pair) is list and len(pair) == 2 and pair[0] == intent["arguments"] and
            pair[1] == scalar(pair[0]) and type(pair[1]) is int,
            "ordered_actual_unsigned_FFI_intent_return_pairs")


def case_shape(index, value, intents, ledger):
    schemas = ("hepta.pen-hia.scalar-cases.v1", "hepta.pen-hia.budget-cases.v1",
               "hepta.pen-hia.real-owner-cases.v1", "hepta.pen-hia.failure-cases.v1")
    bio.require(type(value) is dict and value.get("schema") == schemas[index], "one_fixed_case_schema")
    if index == 0:
        bio.require(value == {"schema": schemas[0], "native_calls": 70, "valid_cases": 64,
            "invalid_cases": 6, "model_calls": 0}, "seventy_fixed_unsigned_cases")
        expected = [[*q, mask] for q in ([0, 0, 0, 0], [1, 2, 3, 4], [4, 3, 2, 1],
                    [0, MAX_SCORE, MAX_SCORE, 1]) for mask in range(16)]
        expected += [[0, 0, 0, 0, 16], [0, 0, 0, 0, 2 ** 64 - 1]]
        expected += [[MAX_SCORE + 1 if j == i else 0 for j in range(4)] + [15] for i in range(4)]
        bio.require([x["arguments"] for x in intents] == expected, "full_seventy_ordered_ABI_inputs")
    elif index == 1:
        bio.require(value == {"schema": schemas[1], "predicate_calls": 130,
            "coordinate_comparisons": 1920, "native_calls": 0, "model_calls": 0},
            "fifteen_coordinate_only_qualification")
    elif index == 2:
        counts = {"model_loads": 1, "real_portfolios": 6, "real_child_begins": 12,
                  "real_points": 6, "paid_heads": 12, "native_calls": 9}
        bio.require(set(value) == set(counts) | {"schema", "records", "physical_price", "task_utility"} and
            all(type(value[k]) is int and value[k] == n for k, n in counts.items()) and
            value["physical_price"] is value["task_utility"] is None and
            type(value["records"]) is list and len(value["records"]) == 3,
            "real_and_reference_work_kept_separate")
        actual_calls = []
        for case, r in enumerate(value["records"], 1):
            bio.require(set(r) == {"case", "log", "output_words", "used", "remaining",
                "original_reference_used"} and r["case"] == case and
                type(r["output_words"]) is list and len(r["output_words"]) == 2 and
                all(vector(x, 10, 2 ** 32 - 1) for x in r["output_words"]) and
                vector(r["used"], 15) and vector(r["remaining"], 15) and
                r["used"] == r["original_reference_used"] and r["used"][9:11] == [960, 48],
                "two_actual_paid_outputs_and_original_reference")
            log_shape(r["log"])
            w, rows = r["log"]["work"], r["log"]["records"]
            bio.require(len(rows) == 3 and r["log"]["first_error"] is None and
                all(w[k] == 3 for k in ("owner_started", "owner_returned", "callback_started",
                                       "callback_returned")) and
                all(x["completed"] is True and x["error"] is x["callback_error"] is None and
                    x["returned"] == x["expected"] and x["after"] is not None for x in rows) and
                rows[-1]["after"]["mode"] == "Complete" and rows[-1]["after"]["paid"] == 3 and
                rows[-1]["after"]["used"] == r["used"] and rows[-1]["after"]["remaining"] == r["remaining"],
                "three_original_owner_steps_to_complete")
            bio.require(all(rows[i]["after"] == rows[i + 1]["before"] for i in range(2)),
                        "same_continuation_state_across_steps")
            actual_calls.extend([[x["arguments"], x["returned"]] for x in rows])
        bio.require(actual_calls == ledger["calls"], "actual_state_bound_nine_native_calls")
    else:
        counts = {"callback_fault_injections": 6, "real_child_failure": 1, "native_calls": 1,
            "model_loads": 2, "real_child_begins": 14, "completed_points": 0,
            "partial_points": 1, "paid_heads": 0}
        bio.require(set(value) == set(counts) | {"schema", "records", "physical_price", "task_utility"} and
            all(type(value[k]) is int and value[k] == n for k, n in counts.items()) and
            value["physical_price"] is value["task_utility"] is None and
            type(value["records"]) is list and len(value["records"]) == 7,
            "six_callback_faults_and_one_real_partial_child")
        errors = ["NativeMismatch"] * 4 + ["NativeCall", "UnresolvedCall", "Owner(Child(Native(Arithmetic)))"]
        for i, log in enumerate(value["records"]):
            log_shape(log)
            bio.require(len(log["records"]) == 1 and log["first_error"] == errors[i],
                        "first_fatal_error_retained")
            r, w = log["records"][0], log["work"]
            bio.require(w["callback_started"] == 1 and w["callback_returned"] == (0 if i == 5 else 1) and
                w["owner_started"] == w["owner_returned"] == (1 if i == 6 else 0) and
                r["completed"] is (i != 5) and r["error"] == (None if i == 5 else errors[i]),
                "panic_unknown_prefix_and_no_unpaid_owner_call")
            if i < 4:
                bio.require(r["returned"] == (0, 5, 2 ** 64 - 1, 2)[i] and r["after"] is None,
                            "rejected_native_return_not_completion")
            elif i == 4:
                bio.require(r["callback_error"] == "Arithmetic" and w["callback_errors"] == 1 and
                    r["returned"] is r["after"] is None, "explicit_callback_error_prefix")
            elif i == 5:
                bio.require(r["returned"] is r["after"] is None, "unresolved_callback_has_no_return")
            else:
                bio.require(r["after"] is not None and r["after"]["mode"] == "Failed" and
                    r["after"]["used"] == [2, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0] and
                    r["after"]["held"] == [0] * 15 and
                    [[r["arguments"], r["returned"]]] == ledger["calls"],
                    "real_child_failure_fee_and_native_return")


RECORD_BYTES = 0


def capture_records(stdout, index, name, row, elf, deadline):
    global RECORD_BYTES
    bio.require(len(stdout) <= 1024 ** 2, "original_test_stdout_cap")
    clean, values, saved_rows = [], [], []
    lines = stdout.decode("utf-8").splitlines(keepends=True)
    bio.require(len(lines) <= 256, "fixed_test_line_bound")
    for line in lines:
        bio.check_time(deadline)
        at = line.find("{")
        if at < 0:
            clean.append(line)
            continue
        prefix, raw = line[:at], line[at:].rstrip("\r\n")
        bio.require(prefix in ("", "test " + name + " ... ") and len(raw.encode("utf-8")) <= 65536,
                    "bounded_JSON_and_exact_harness_prefix")
        value = json.loads(raw)
        saved = {"case": name, "record_pin": {"bytes": len(raw.encode("utf-8")),
            "sha256": sha256(raw.encode("utf-8")).hexdigest()}, "record": value}
        size = len(json.dumps(saved, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()) + 1
        bio.require(len(RECORDS) < 87 and size <= 262144 - 512 - RECORD_BYTES, "all_record_bytes_reserved")
        RECORD_BYTES += size
        RECORDS.append(saved)
        if type(value) is dict and value.get("schema") == "hepta.pen-hia.ffi-intent.v1":
            OBSERVED["parsed_only_FFI_intents"] += 1
        values.append(value)
        saved_rows.append(len(RECORDS) - 1)
        row["record_indices"] = saved_rows[:]
        clean.append(prefix)
    count = FFI_COUNTS[index]
    bio.require(len(values) == (count + 2 if count else 1), "fixed_per_case_JSON_inventory")
    intents = values[:count]
    case = values[count]
    ledger = values[-1] if count else None
    bio.require(all(type(v) is dict and v.get("schema") == "hepta.pen-hia.ffi-intent.v1"
                    for v in intents), "all_native_intents_precede_case")
    if count:
        bio.require(ledger.get("schema") == "hepta.pen-hia.native-ledger.v1", "one_last_native_ledger")
        ledger_shape(ledger, intents, count, elf)
        OBSERVED["parsed_only_FFI_returns"] += ledger["work"]["ffi_returned"]
        OBSERVED["native_read_reservations"][-1].update(
            actual_returned_bytes=ledger["work"]["returned_bytes"],
            actual_requested_bytes=ledger["work"]["requested_bytes"], actual_read_calls=ledger["work"]["read_calls"])
    case_shape(index, case, intents, ledger)
    OBSERVED["records"].append({"case": name, "indices": saved_rows, "accepted": True,
        "FFI_intents": count, "FFI_returns": count, "native_ledgers": int(bool(count)),
        "case_schema": case["schema"], "full_records_stored_in": "HIA_RECORDS.json"})
    return "".join(clean)


def run(plan, workspace, output, env, compiler, deadline, meter, elf):
    target = output / "target"
    argv = [str(Path(compiler["toolchain"]) / "bin/cargo"), "test", "--offline", "--locked",
        "--manifest-path", str(workspace / "codex-rs/Cargo.toml"), "-p",
        "codex-hepta-neuron", "--test", "hcsn_pen_portfolio_hia", "--no-run",
        "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu", "-j", "1", "--message-format=json"]
    bio.require(plan["names"] == list(NAMES) and argv[1:] == plan["compile_argv"][1:] and
        env["PEN_HIA_ELF_BYTES"] == str(elf["pin"]["bytes"]) and
        env["PEN_HIA_ELF_SHA256"] == elf["pin"]["sha256"],
        "exact_four_names_profile_and_accepted_ELF_environment")
    OBSERVED["compile"] = "started"
    streams, _ = checks.command(argv, workspace / "codex-rs", env, output,
        "compile_real_pen_hia", deadline, 420, 16 * 1024 ** 2, meter)
    artifact = select(streams["stdout"], workspace, target, deadline)
    OBSERVED.update(compile="completed", artifact=artifact)
    OBSERVED["listing"] = "started"
    streams, _ = checks.command([artifact["path"], "--list"], workspace / "codex-rs", env,
        output, "pen_hia_list", deadline, 10, 1024 ** 2, meter)
    text = streams["stdout"].decode("utf-8")
    names = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
    OBSERVED["actual_list_names"] = names
    bio.require(len(names) == 4 and set(names) == set(NAMES) and
        re.search(r"(?m)^4 tests, 0 benchmarks$", text) is not None,
        "exact_four_names_no_empty_or_extra_tests")
    OBSERVED["listing"] = "completed"
    for index, row in enumerate(OBSERVED["cases"]):
        row["status"] = "started"
        try:
            if FFI_COUNTS[index]:
                reservation = 3 * (elf["pin"]["bytes"] + 1)
                bio.require(bio.IO["read_bytes"] + reservation <= bio.READ_CAP and
                    bio.IO["read_calls"] + 32 <= bio.READ_CALL_CAP, "reserve_native_fd_reads")
                bio.READ_CAP -= reservation
                bio.READ_CALL_CAP -= 32
                OBSERVED["native_read_reservations"].append({"case": row["name"],
                    "request_bytes_reserved": reservation, "read_calls_reserved": 32,
                    "actual_returned_bytes": None, "actual_requested_bytes": None, "actual_read_calls": None})
            streams, item = checks.command([artifact["path"], row["name"], "--exact",
                "--nocapture", "--test-threads=1"], workspace / "codex-rs", env, output,
                "pen_hia_case" + str(index + 1), deadline, 30, 1024 ** 2, meter)
            text = capture_records(streams["stdout"], index, row["name"], row, elf, deadline)
            actual = re.findall(r"(?m)^test ([^\r\n]+) \.\.\.\s*ok$", text)
            row["actual_names"] = actual
            row["summary_present"] = re.search(
                r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out;", text) is not None
            bio.require(actual == [row["name"]] and row["summary_present"] and
                "running 1 test" in text, "exact_nonempty_test_count_no_skips")
            row.update(status="completed", passed=True,
                       command=item["name"], stdout_pin=item["stdout_pin"])
        except BaseException as exc:
            row["status"] = "incomplete"
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
    bio.require(len(checks.OBSERVED) == 6 and all(c["complete"] is True for c in checks.OBSERVED),
                "exact_six_original_owner_commands")
    bio.require(len(OBSERVED["records"]) == 4 and len(RECORDS) == 87 and
        OBSERVED["parsed_only_FFI_intents"] == OBSERVED["parsed_only_FFI_returns"] == 80,
        "complete_new_eighty_FFI_qualification")
    OBSERVED["hia_assertions_complete"] = True
    OBSERVED["failed_case_work_may_be_unparsed"] = False
    return artifact
