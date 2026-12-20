"""Strict source-bound admission of the new original-Rust context ABI report."""

from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

from agent_run_context_cases import (CASE_COUNT, SYMBOL_CALLS, SYMBOL_COUNTS, SYMBOLS,
    cases, original_input, parse_original_output, result_bytes, schedule)
from agent_run_context_original import (ROOT, RAW_REFERENCE_SHA256, QUALIFICATION_PATHS,
    TOOLCHAIN_SCAN_LIMITS, admit_sources, bind, digest, identity, original_source, require,
    stable_read, toolchain_snapshot)


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate report object key")
        result[key] = value
    return result


def load(raw):
    return json.loads(raw, object_pairs_hook=no_duplicate_keys)


def checked_artifact(row, within=None, expected_path=None, *, keep_bytes=False):
    require(type(row) is dict and set(row) == {"path", "bytes", "sha256"},
            "exact artifact record required")
    path = Path(row["path"])
    require(expected_path is None or path == expected_path, "artifact does not name its fixed expected path")
    require(path.is_absolute() and str(path.resolve(strict=True)) == row["path"],
            "artifact path must name its exact resolved file")
    require(within is None or path.is_relative_to(within), "artifact escaped this attempt directory")
    actual, raw = stable_read(path, keep_bytes=keep_bytes)
    require(type(row["bytes"]) is int and actual == row, "artifact bytes differ")
    return path, raw


def checked_file(row, within=None, expected_path=None):
    return checked_artifact(row, within, expected_path)[0]


def checked_bytes(row, within=None, expected_path=None):
    return checked_artifact(row, within, expected_path, keep_bytes=True)[1]


def native_bindings(directory):
    """Reapply the unchanged complete-build input reader, without loading native code."""
    path = ROOT / "hia/tests/test_network_host_abi.py"
    previous = list(sys.path)
    try:
        sys.path[:0] = [str(ROOT / "hia/tests"), str(ROOT / "hia")]
        spec = importlib.util.spec_from_file_location("agent_run_context_existing_native_admission", path)
        require(spec is not None and spec.loader is not None, "existing native admission loader missing")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        for relative in QUALIFICATION_PATHS:
            if not relative.endswith(".py"):
                continue
            cached = sys.modules.get(Path(relative).stem)
            if cached is not None and getattr(cached, "__file__", None) is not None:
                require(Path(cached.__file__).resolve(strict=True) == ROOT / relative,
                        "cached qualification module came from another source")
        result = {}
        guard.native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                            "current-locked", result)
        return result
    finally:
        sys.path[:] = previous


def header(value):
    require(value.get("schema") == "codex.hia.agent-run-context-abi.v1"
            and value.get("passed") is True, "successful original context ABI report required")
    for key in ("skipped", "retries"):
        require(type(value.get(key)) is int and value[key] == 0, "no skipped or repeated gate work allowed")
    require(value.get("original_rust_oracle_executed") is True
            and value.get("python_domain_model_used") is False
            and value.get("historical_result_transferred") is False
            and value.get("product_runtime_qualification") is False,
            "real original-Rust evidence must remain separate from product qualification")
    require(value.get("inputs_unchanged") is True
            and value.get("requested_build_profile") == "current-locked",
            "current unchanged complete-build evidence required")
    require(type(value.get("original_cases")) is int and value["original_cases"] == CASE_COUNT,
            "complete original case count required")
    for key in ("native_dispatch_attempts", "native_calls_completed", "native_calls"):
        require(type(value.get(key)) is int and value[key] == 2 * SYMBOL_CALLS,
                "complete attempted/completed/verified native count required")


def admit_report(path, *, rustc, library_dir):
    path = Path(path).resolve(strict=True)
    work = path.with_suffix(".originals")
    report_record, report_raw = stable_read(path, keep_bytes=True)
    value = load(report_raw)
    header(value)
    require(value.get("source_root") == str(ROOT), "report source root differs")
    require(rustc is not None, "selected original compiler must be supplied independently")
    selected_compiler = Path(rustc).resolve(strict=True)
    library = Path(library_dir).resolve(strict=True)
    require(value.get("library_directory") == str(library), "report selected a different native artifact root")
    bound = {"inputs": {}}
    admit_sources(bound)
    source, _ = original_source(bound)
    require(value["original_reference_sha256"] == RAW_REFERENCE_SHA256,
            "raw original reference identity differs")
    require(type(value["inputs"]) is dict and value["inputs"], "actual input inventory missing")
    current_native = native_bindings(library)
    expected_inputs = dict(current_native["inputs"])
    for name, expected in bound["inputs"].items():
        require(name not in expected_inputs or expected_inputs[name] == expected,
                "current source/native admissions disagree")
        expected_inputs[name] = expected
    for name in ("original-input.txt", "agent_run_context_original.rs", "agent_run_context_original"):
        record = identity(work / name)
        expected_inputs[record["path"]] = record["sha256"]
    require(value["inputs"] == expected_inputs,
            "report input inventory must equal complete native admission plus current source and three fixed outputs")
    checked_file(value["source_contract"], expected_path=ROOT / "hia/agent_run_context.buffer_contract.json")
    lock = load(bind(bound, ROOT / "hia/toolchain.json"))
    native = value["native_build"]
    require(native == current_native["native_build"], "current native admission result differs")
    require(native["profile"] == "current-locked" and native["current_manifest_verified"] is True
            and native["module_count"] == len(lock["modules"])
            and "agent_run_context" in lock["modules"]
            and native["compiler_generations_verified"] == ["B1", "B2", "B3"],
            "complete current build admission differs")
    for required in (ROOT / "hia/toolchain.json", ROOT / "hia/joint_module_roles.json",
                     library / "build.json", *(library / name for name, _ in SYMBOLS)):
        require(value["inputs"].get(str(required)) == identity(required)["sha256"],
                "complete-build input absent from report")
    rows = cases()
    require(checked_bytes(value["original_input"], work, work / "original-input.txt") == original_input(rows),
            "fixed original input vector differs")
    original_path = work / "agent_run_context_original.rs"
    require(checked_bytes(value["original_source"], work, original_path) == source,
            "compiled source differs from exact original extraction")
    binary = checked_file(value["original_binary"], work, work / "agent_run_context_original")
    require(binary == work / "agent_run_context_original"
            and value["inputs"].get(str(binary)) == value["original_binary"]["sha256"]
            and value["inputs"].get(str(original_path)) == value["original_source"]["sha256"],
            "original generated compilation inputs were not preserved")
    answers = parse_original_output(
        checked_bytes(value["original_output"], work, work / "rust-execute.stdout"), CASE_COUNT)
    statuses = Counter(answer[0] for answer in answers)
    require(set(statuses) == set(range(7))
            and value["original_status_counts"] == {str(k): v for k, v in statuses.items()},
            "original status coverage differs")
    toolchain = value["original_toolchain"]
    require(toolchain["unchanged"] is True
            and toolchain["system_sdk_and_linker_closure_fully_bound"] is False
            and toolchain["system_loader_closure_fully_bound"] is False,
            "original toolchain scope or unchanged proof differs")
    before = load(checked_bytes(toolchain["before_manifest"], work, work / "toolchain-before.json"))
    after = load(checked_bytes(toolchain["after_manifest"], work, work / "toolchain-after.json"))
    compiler = checked_file(toolchain["compiler"], expected_path=selected_compiler)
    require(compiler.name == "rustc" and compiler.parent.name == "bin",
            "actual selected toolchain compiler path required")
    sysroot = compiler.parent.parent
    require(toolchain["sysroot"] == str(sysroot), "report selected a different Rust sysroot")
    require((sysroot / "bin/rustc").resolve(strict=True) == compiler,
            "queried sysroot and actual compiler are not the same tool")
    reader_scan = {}
    require(before == after == toolchain_snapshot(compiler, sysroot, reader_scan)
            and type(toolchain["standard_library_entry_count"]) is int
            and toolchain["standard_library_entry_count"] == len(before["standard_library_entries"])
            and toolchain["standard_library_entry_count"] > 0,
            "full Rust toolchain before/after/current identities differ")
    for key in ("original_toolchain_before_scan", "original_toolchain_after_scan"):
        scan = value[key]
        require(scan["status"] == "passed" and scan["limits"] == TOOLCHAIN_SCAN_LIMITS
                and scan["timer_and_handler_restored"] is True
                and type(scan["observed_entries"]) is int
                and 0 < scan["observed_entries"] <= TOOLCHAIN_SCAN_LIMITS["entries"]
                and type(scan["observed_file_bytes"]) is int
                and 0 < scan["observed_file_bytes"] <= TOOLCHAIN_SCAN_LIMITS["total_file_bytes"]
                and type(scan["observed_file_reads"]) is int
                and 0 < scan["observed_file_reads"] <= scan["observed_entries"]
                and type(scan["seconds"]) in (float, int)
                and 0 <= scan["seconds"] <= TOOLCHAIN_SCAN_LIMITS["wall_seconds"],
                "bounded original toolchain observation missing or exceeded")
    expected_commands = [
        ("rust-sysroot", [str(compiler), "--print", "sysroot"]),
        ("rust-compile", [str(compiler), "--edition=2024", "--crate-name", "agent_run_context_original",
                          "-C", "opt-level=2", "-C", "overflow-checks=yes", str(original_path), "-o", str(binary)]),
        ("rust-execute", [str(binary)]),
    ]
    commands = value["original_commands"]
    require(type(commands) is list and len(commands) == 3, "exact original command set required")
    for command, (name, argv) in zip(commands, expected_commands):
        require(command["name"] == name and command["argv"] == argv and command["cwd"] == str(work),
                "original command identity differs")
        require(type(command["attempts"]) is int and command["attempts"] == 1
                and type(command["exit_code"]) is int and command["exit_code"] == 0
                and type(command["timeout_seconds"]) is int and command["timeout_seconds"] == 60
                and command["timed_out"] is False
                and command["terminal"] is True and command["new_process_group"] is True
                and command["group_cleanup_performed"] is False
                and type(command["reap_timeout_seconds"]) is int and command["reap_timeout_seconds"] == 5
                and command["reap_timed_out"] is False
                and command["log_identity_errors"] == {}
                and command["environment_inherited"] is True and command["environment_overrides"] == {}
                and command["limits_before"] == command["limits_after"],
                "original command did not preserve execution contract")
        limits = command["limits_before"]
        require(type(limits) is dict and set(limits) == {
                "RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_STACK"}
                and all(type(pair) is list and len(pair) == 2
                        and all(type(number) is int and number >= -1 for number in pair)
                        for pair in limits.values()), "complete inherited resource limits required")
        require(checked_file(command["stdout"], work, work / (name + ".stdout")) == work / (name + ".stdout")
                and checked_file(command["stderr"], work, work / (name + ".stderr")) == work / (name + ".stderr"),
                "original command log paths differ")
    require(checked_bytes(commands[0]["stdout"], work, work / "rust-sysroot.stdout").decode().strip() == str(sysroot)
            and commands[2]["stdout"] == value["original_output"],
            "actual original query/result stream differs")
    calls = {row[0]: row for row in schedule(rows)}
    symbols = value["native_symbols"]
    require(type(symbols) is list and len(symbols) == 2, "both native ABI symbols required")
    for symbol, (filename, entry) in zip(symbols, SYMBOLS):
        require(symbol["filename"] == filename and symbol["symbol"] == entry,
                "native ABI symbol identity/order differs")
        require(all(type(symbol[k]) is int and symbol[k] == SYMBOL_CALLS
                    for k in ("attempted", "completed", "verified"))
                and symbol["counts"] == SYMBOL_COUNTS
                and all(type(v) is int for v in symbol["counts"].values()),
                "native ABI exact coverage differs")
        transcript = checked_bytes(symbol["transcript"], work, work / (entry + ".jsonl"))
        seen, counts = set(), Counter()
        for line in transcript.splitlines():
            actual = load(line)
            label = actual["label"]
            require(label in calls and label not in seen, "unknown or duplicate native call")
            seen.add(label)
            _, raw, capacity, workspace, code, answer_index = calls[label]
            body = bytes([0x6D]) * capacity
            if answer_index is not None:
                payload = result_bytes(raw, answers[answer_index])
                body = payload + body[len(payload):]
            expected = {
                "label": label, "request_hex": raw.hex(), "capacity": capacity,
                "workspace_hex": workspace.hex(), "actual_code": code, "verified": True,
                "source_guard_sha256": digest(bytes([0xA5]) * 33 + raw + bytes([0xA5]) * 49),
                "workspace_guard_sha256": digest(bytes([0xA5]) * 33 + workspace + bytes([0xA5]) * 49),
                "output_guard_sha256": digest(bytes([0xA5]) * 33 + body + bytes([0xA5]) * 49),
                "output_hex": body.hex(),
            }
            require(actual == expected and actual["verified"] is True
                    and type(actual["capacity"]) is int and type(actual["actual_code"]) is int,
                    "actual native call differs from original result or exact protocol guard")
            counts[label.split("/", 1)[0]] += 1
        require(seen == set(calls) and dict(counts) == SYMBOL_COUNTS,
                "native transcript omits required calls")
    require(all(identity(Path(name))["sha256"] == expected for name, expected in expected_inputs.items()),
            "admitted input changed during strict report reading")
    require(identity(path) == report_record, "report changed during strict reading")
    return {"report": str(path), "sha256": report_record["sha256"],
            "original_cases": CASE_COUNT, "native_calls": 2 * SYMBOL_CALLS,
            "original_rust_oracle_executed": True, "both_symbols_verified": True,
            "product_runtime_qualification": False, "current_toolchain_observation": reader_scan,
            "system_sdk_loader_and_linker_admitted": False}
