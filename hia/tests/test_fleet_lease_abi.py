#!/usr/bin/env python3
"""Compare complete frozen/current Fleet owners and both actual native symbols."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from fleet_lease_cases import cases
from fleet_lease_codec import results, scenario, state
from fleet_lease_oracle import MANIFEST, ROOT, compile_versions, equal_files, track
from fleet_lease_raw import ERROR_CODES, expected_reply, frame, malformed
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2
CURRENT_PATHS = (
    "codex-rs/hepta-fleet/Cargo.toml", "codex-rs/hepta-fleet/BUILD.bazel",
    "codex-rs/hepta-fleet/src/lib.rs", "codex-rs/hepta-fleet/src/lease_ledger.rs",
    "codex-rs/hepta-fleet/src/lease_ledger_tests.rs", "codex-rs/hepta-fleet/src/authority_port.rs",
    "codex-rs/hepta-fleet/src/lease_native.rs", "codex-rs/hepta-fleet/src/lease_native_wire.rs",
    "codex-rs/hepta-fleet/src/lease_native_tests.rs",
    "codex-rs/hepta-fleet/src/lease_native_wire_tests.rs",
    "codex-rs/utils/hia-native/Cargo.toml", "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/src/borrowed.rs",
    "codex-rs/utils/hia-native/src/fleet_lease.rs", "hia/toolchain.json",
    "hia/joint_module_roles.json", "hia/validate.py", "hia/BUILD.bazel",
    "hia/tests/test_fleet_lease_abi.py", "hia/tests/fleet_lease_oracle.py",
    "hia/tests/fleet_lease_driver.rs.txt", "hia/tests/fleet_lease_cases.py",
    "hia/tests/fleet_lease_codec.py", "hia/tests/fleet_lease_raw.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_cases.py", "hia/tests/test_network_host_abi.py",
)


def admit_sources(directory, build_profile, report):
    hia = HERE.parent
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", build_profile, report)
    assert "fleet_lease" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "fleet_lease.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.fleet-lease-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert contract["workspace_bytes"] == 0 and contract["reply_header_bytes"] == 64
    assert contract["fold_transport_rows"] == 256 and contract["owner_grant_limit"] == 16_384
    kernel = track(report, hia / "fleet_lease.hepta")
    assert all(kernel[k] == contract["source_" + k] for k in ("bytes", "sha256", "git_blob"))
    rows = contract["qualification_sources"]
    assert isinstance(rows, list) and len(rows) == len(CURRENT_PATHS)
    assert len({row["path"] for row in rows}) == len(rows)
    assert {row["path"] for row in rows} == set(CURRENT_PATHS)
    for row in rows:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        assert type(row["bytes"]) is int and row["bytes"] >= 0
        assert isinstance(row["sha256"], str) and len(row["sha256"]) == 64
        assert isinstance(row["git_blob"], str) and len(row["git_blob"]) == 40
        actual = track(report, ROOT / row["path"])
        assert all(actual[k] == row[k] for k in ("bytes", "sha256", "git_blob")), row["path"]
    for path in (contract_path, MANIFEST):
        track(report, path)
    report["source_contract"] = identity(contract_path)


def original_results(rows, output_path, report):
    """Check every sequential object transition and derive direct ABI witnesses."""
    records = iter(results(output_path))
    raw_cases, successful = [], {}
    counts, errors, outcomes = Counter(), Counter(), Counter()
    category_counts, direct_counts = Counter(), Counter()
    ledger_boundaries = set()
    total = 0
    for case_id, case in enumerate(rows):
        previous = state(case)
        for step, operation in enumerate(case["commands"]):
            record = next(records)
            assert (record["case"], record["step"], record["operation"]) == (case_id, step, operation[0])
            assert record["before_raw"] == previous, "original whole-state continuity failed"
            previous = record["after_raw"]
            result = record["result"]
            if result["kind"] == "error":
                errors[result["error"].split("(", 1)[0]] += 1
                assert record["before_raw"] == record["after_raw"], "failure mutated original ledger"
            elif result["kind"] == "receipt":
                outcomes[result["outcome"]] += 1
                if result["outcome"] == 3:
                    assert record["before_raw"] == record["after_raw"], "replay mutated original ledger"
            if operation[0] in (1, 2, 6):
                assert record["before_raw"] == record["after_raw"]
            counts[operation[0]] += 1
            category_counts[case["category"]] += 1
            ledger_boundaries.add(len(record["before"]["grants"]))
            total += 1
            if case["raw_eligible"]:
                raw = frame(operation, record["before"], case)
                body = expected_reply(raw, operation, record)
                label = f"original/{case_id}/{step}/{case['label']}"
                raw_cases.append((label, raw, body))
                direct_counts[operation[0]] += 1
                if result["kind"] != "error":
                    successful.setdefault(operation[0], (raw, body))
    assert next(records, None) is None, "extra original records"
    assert total == sum(len(row["commands"]) for row in rows)
    assert set(counts) == set(range(1, 7)) and set(direct_counts) == set(range(1, 7))
    assert set(errors) == set(ERROR_CODES) | {"InvalidIdentity"}, errors
    assert set(outcomes) == set(range(4)) and set(successful) == set(range(1, 7))
    assert {0, 1, 255, 256, 257, 511, 512, 513, 16_384} <= ledger_boundaries
    report.update(original_cases=len(rows), original_commands_compared=total,
                  original_operation_counts=dict(counts), original_error_counts=dict(errors),
                  original_outcome_counts=dict(outcomes), original_category_counts=dict(category_counts),
                  direct_raw_original_commands=len(raw_cases), direct_raw_operation_counts=dict(direct_counts),
                  whole_object_transition_records=total, failures_preserve_complete_state=True,
                  direct_raw_scope="Canonical one-frame decisions and folds of up to 256 rows; all other scenarios, including every long multi-chunk ledger and capacity/readmission failure, remain mandatory in the complete original/default/native owner byte comparison.")
    return raw_cases, successful


def execute_symbols(directory, work, raw_cases, successful, report):
    report["native_symbols"] = []
    for filename, symbol in (("fleet_lease.so", "f0"),
                             ("libcodex_hia_fleet_lease.so", "codex_hia_fleet_lease")):
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for label, raw, body in raw_cases:
                    probe.call(raw, len(body), body, label, capacity=len(body))
                for operation, (raw, body) in sorted(successful.items()):
                    needed = len(body)
                    for capacity in range(needed):
                        probe.call(raw, SHORT, None, f"capacity/{operation}/{capacity}", capacity=capacity)
                    for capacity in (needed + 1, needed + 17, needed + 129):
                        probe.call(raw, needed, body, f"tail/{operation}/{capacity}", capacity=capacity)
                    for label, broken in malformed(raw, operation):
                        for capacity in (0, needed - 1, needed, needed + 17):
                            probe.call(broken, INVALID, None, f"malformed/{operation}/{label}/{capacity}",
                                       capacity=capacity)
                    for size in (1, 8, 33):
                        for capacity in (0, needed - 1, needed, needed + 17):
                            probe.call(raw, INVALID, None, f"workspace/{operation}/{size}/{capacity}",
                                       capacity=capacity, workspace=b"W" * size)
                # Independently mutate the final row of the largest original raw
                # fold; an empty successful fold must not hide row-shape coverage.
                folds = [(raw, body) for _, raw, body in raw_cases
                         if struct.unpack_from("<Q", raw, 8)[0] == 6]
                raw, body = max(folds, key=lambda pair: len(pair[0]))
                assert struct.unpack_from("<Q", raw, 16)[0] == 256
                for offset in (192 + 168, len(raw) - 8):
                    broken = raw[:offset] + struct.pack("<Q", 2) + raw[offset + 8:]
                    for capacity in (0, len(body) - 1, len(body), len(body) + 17):
                        probe.call(broken, INVALID, None, f"last-row/{offset}/{capacity}", capacity=capacity)

                def concurrent(index):
                    label, raw, body = raw_cases[index * 71 % len(raw_cases)]
                    probe.call(raw, len(body), body, f"concurrent/{index}/{label}", capacity=len(body))

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"]


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    admit_sources(directory, args.build_profile, report)
    rows = cases()
    report["case_inventory"] = [{"id": index, "label": row["label"],
                                  "commands": len(row["commands"]),
                                  "direct_raw_eligible": row["raw_eligible"]}
                                 for index, row in enumerate(rows)]
    input_path = work / "complete-ledger-input.bin"
    with input_path.open("xb") as output:
        for case_id, case in enumerate(rows):
            output.write(scenario(case_id, case))
    report["original_input"] = track(report, input_path)
    binaries = compile_versions(work, args.rustc, directory, report)
    answers = {}
    for name, binary in binaries.items():
        path = command([binary], work, "execute-" + name, report, stdin_path=input_path)
        answers[name] = path
        report.setdefault("complete_owner_outputs", {})[name] = track(report, path)
    original = answers["original-checked"]
    assert len(answers) == 6
    report["complete_byte_comparisons"] = {
        name: {"equal_bytes": equal_files(original, path), "passed": True}
        for name, path in answers.items() if name != "original-checked"
    }
    raw_cases, successful = original_results(rows, original, report)
    report["original_rust_oracle_executed"] = True
    report["actual_current_default_and_native_owner_executed"] = True
    execute_symbols(directory, work, raw_cases, successful, report)
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = dict(schema="codex.hia.fleet-lease-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False,
                  actual_current_default_and_native_owner_executed=False,
                  whole_fleet_owner_qualified=False, default_binary_composition_proved=False,
                  semantic_reference="Complete byte-exact af251 Fleet LeaseLedger; every return field and complete before/after BTreeMap state under checked and optimized Rust, against current default and actual native owners. No Python decision oracle.")
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values())
                                                for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "qualification input changed"
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in (
        "passed", "original_cases", "original_commands_compared", "native_calls")}))


if __name__ == "__main__":
    main()
