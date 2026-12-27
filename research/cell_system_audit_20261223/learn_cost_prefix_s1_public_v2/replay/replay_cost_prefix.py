"""One whole-aggregate differential replay; no per-phase custody or science dispatch."""
import argparse
import hashlib
import json
import os
import pathlib
import stat
import sys
import time
import traceback

START_NS = time.monotonic_ns()
INNER_NS = 540 * 10**9
MAX_OUTPUT = 64 * 1048576
ROOT = pathlib.Path(__file__).absolute().parent.parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate metadata JSON key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path):
    path = pathlib.Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute metadata path")
    for part in (path, *path.parents):
        require(not part.is_symlink(), "metadata path has no symlink")
    return path


def read_pin(selected, cap):
    require(type(selected) is dict and set(selected) == {"path", "bytes", "sha256"},
            "exact original FilePin")
    require(type(selected["bytes"]) is int and 0 <= selected["bytes"] <= cap, "original byte limit")
    path = checked(selected["path"])
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == selected["bytes"], "original regular independent file")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_size,
                           value.st_mtime_ns, value.st_ctime_ns)
    require(stamp(before) == stamp(after) and len(raw) == selected["bytes"]
            and digest(raw) == selected["sha256"], "exact unchanged original bytes")
    return raw


def read_argument(path, expected, cap):
    path = checked(path)
    selected = {"path": str(path), "bytes": path.stat().st_size, "sha256": expected}
    return decode(read_pin(selected, cap)), selected


def write(path, value, cap):
    raw = encoded(value)
    require(len(raw) <= cap, "bounded replay result")
    path = checked(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def time_gate():
    require(time.monotonic_ns() - START_NS < INNER_NS, "original metadata replay deadline")


def source_guard(manifest):
    require(manifest["schema"] == "hepta.cost-prefix.s1-source.v2", "frozen source manifest")
    seen, checked_pins = set(), []
    for item in manifest["files"]:
        relative = pathlib.PurePosixPath(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and str(relative) not in seen, "unique source-relative member")
        seen.add(str(relative))
        selected = {"path": str(ROOT / relative), "bytes": item["bytes"], "sha256": item["sha256"]}
        read_pin(selected, 65536)
        checked_pins.append(selected)
    require(len(seen) == manifest["source_file_count"], "entire frozen source closure")
    return checked_pins


def module_identity(module, relative, pins):
    selected = next(p for p in pins if p["path"] == str(ROOT / relative))
    require(pathlib.Path(module.__file__).absolute() == ROOT / relative, "actual imported source path")
    read_pin(selected, 65536)
    return selected


def checkpoints(records):
    points = {0, 1, 2, len(records)}
    n = 1
    while n <= len(records):
        points.add(n)
        n *= 2
    last = {}
    for index, row in enumerate(records, 1):
        key = (row["category"], row["unit"], row["learning_generation"])
        last[key] = index
    points.update(last.values())
    points = sorted(n for n in points if 0 <= n <= len(records))
    require(len(points) <= 192, "fixed at-most-192 differential boundaries")
    return points


def output_inventory(output):
    total, result = 0, []
    for directory, subdirs, files in os.walk(output, followlinks=False):
        for name in subdirs:
            require(not (pathlib.Path(directory) / name).is_symlink(), "output directory has no link")
        for name in files:
            path = pathlib.Path(directory) / name
            info = path.stat(follow_symlinks=False)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "regular retained metadata")
            total += info.st_size
            require(total <= MAX_OUTPUT - 65536, "reserve final metadata output allowance")
            with path.open("rb") as stream:
                before = os.fstat(stream.fileno())
                checksum = hashlib.sha256()
                while chunk := stream.read(65536):
                    checksum.update(chunk)
                after = os.fstat(stream.fileno())
            identity = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
            require(identity(info) == identity(before) == identity(after), "output stable while hashing")
            result.append({"path": str(path.relative_to(output)), "bytes": info.st_size,
                           "sha256": checksum.hexdigest()})
    require(len(result) <= 512, "bounded number of replay artifacts")
    return {"bytes_before_final_receipt": total, "files": sorted(result, key=lambda p: p["path"])}


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "manifest", "manifest-sha256", "go", "go-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.ignore_environment == 1
            and sys.flags.no_user_site == 1 and sys.flags.no_site == 1
            and sys.dont_write_bytecode and sys.pycache_prefix == "/dev/null",
            "actual -I -S -B with non-directory pycache prefix")
    inputs, input_pin = read_argument(args.inputs, args.inputs_sha256, 65536)
    manifest, manifest_pin = read_argument(args.manifest, args.manifest_sha256, 65536)
    go, go_pin = read_argument(args.go, args.go_sha256, 65536)
    require(inputs["schema"] == "hepta.cost-prefix.s1-replay-inputs.v2"
            and inputs["expected_records"] == 8052 and inputs["native_reader_model_calls"] == 0
            and inputs["automatic_retries"] == 0
            and inputs["qualification_scope"] == "ORIGINAL_AGGREGATE_ONLY"
            and inputs["aggregate_reads_expected"] == 2
            and inputs["per_phase_original_availability_verified"] is False,
            "fixed whole-aggregate metadata scope, not per-phase custody")
    require(go["schema"] == "hepta.cost-prefix.s1-root-go.v2" and go["decision"] == "GO_ONCE"
            and go["inputs"] == input_pin and go["source_manifest"] == manifest_pin
            and go["output_directory"] == args.output and go["operation"] == "COST_METADATA_ONLY"
            and go["native_reader_model_calls"] == 0 and go["automatic_retries"] == 0
            and go["internal_limit_ns"] == INNER_NS
            and go["qualification_scope"] == "ORIGINAL_AGGREGATE_ONLY",
            "exact independent root execution GO")
    read_pin(inputs["interpreter"], 32 * 1048576)
    require(os.path.samefile(sys.executable, inputs["interpreter"]["path"]), "actual bound interpreter")
    source_before = source_guard(manifest)
    for selected in inputs["reference_originals"]:
        read_pin(selected, 65536)
    output = checked(args.output)
    require(not output.exists() and output.parent.is_dir(), "create-only metadata output")
    output.mkdir()
    write(output / "BEGIN.json", {"schema": "hepta.cost-prefix.s1-begin.v2",
          "inputs": input_pin, "source_manifest": manifest_pin, "root_go": go_pin,
          "started_ns_after_stdlib_imports": START_NS, "internal_limit_ns": INNER_NS,
          "scientific_authority": False, "originals_will_not_be_written": True,
          "qualification_scope": "ORIGINAL_AGGREGATE_ONLY",
          "per_phase_original_availability_verified": False}, 65536)
    comparisons = []
    aggregate_reads = {"attempted": 0, "completed": 0}
    aggregate_original, prefix, committed_rows = None, None, 0
    try:
        sys.path[:0] = [str(ROOT / "source"), str(ROOT / "references"), str(ROOT / "replay")]
        import ledger_schema
        import cost_ledger
        import bindings
        import incremental_cost
        import incremental_summary
        import incremental_cost_store
        import negative_cases
        actual_modules = []
        for module, relative in (
            (ledger_schema, "references/ledger_schema.py"), (cost_ledger, "references/cost_ledger.py"),
            (bindings, "references/bindings.py"), (incremental_cost, "source/incremental_cost.py"),
            (incremental_summary, "source/incremental_summary.py"),
            (incremental_cost_store, "source/incremental_cost_store.py"),
            (negative_cases, "replay/negative_cases.py"),
        ):
            actual_modules.append(module_identity(module, relative, source_before))
        write(output / "ACTUAL_IMPORTS.json", actual_modules, 65536)
        aggregate_reads["attempted"] += 1
        aggregate_original = incremental_cost_store.observe_aggregate_original(
            bindings, inputs["cost_records"], inputs["expected_records"])
        aggregate_reads["completed"] += 1
        raw_records = aggregate_original.raw()
        rows = aggregate_original.snapshot()
        require(type(rows) is list and len(rows) == inputs["expected_records"], "original 8052 rows")
        require(all(r["category"] == "unit_science" and not r["stage"].startswith("E_") for r in rows),
                "only original pre-E unit COST metadata")
        science = decode(read_pin(inputs["scientific_result"], 128 * 1024))
        require(science["cost_records"] == inputs["cost_records"]
                and science["source_manifest"] == inputs["original_source_manifest"],
                "original scientific result binds original cost document/source")
        failed = [r["phase_id"] for r in rows if r["status"] != "COMPLETE"]
        require(failed == inputs["noncomplete_phase_ids"], "preserve all nine original noncomplete rows")
        binding = {"schema": "hepta.cost-prefix.artifact-replay-owner.v2",
                   "original_cost_records": inputs["cost_records"],
                   "original_source_manifest": inputs["original_source_manifest"],
                   "original_study": inputs["original_study_root"],
                   "scientific_authority": False}
        prefix = incremental_cost.VerifiedCostPrefix.from_originals(
            [], ledger_schema, cost_ledger, binding, replay_only=True)
        points = checkpoints(rows)
        write(output / "EXACT_REPLAY_BOUNDARIES.json",
              {"counts": points, "rule": "zero/first2/powers2/last-of-category-unit-generation/final",
               "original_order_preserved": True}, 65536)
        def compare(index):
            time_gate()
            expected = cost_ledger.audit(rows[:index])
            actual = prefix.report()
            require(actual == expected, "every-field full-reference differential equality")
            comparisons.append({"prefix_records": index, "report_sha256": digest(encoded(expected)),
                                "prefix_identity": prefix.diagnostic_state()["prefix_identity"],
                                "all_fields_equal": True})
        compare(0)
        journal_path = output / "ACTUAL_APPEND_TRACE.jsonl"
        with journal_path.open("xb") as journal:
            for index, row in enumerate(rows, 1):
                time_gate()
                phase_id = row["phase_id"]
                require(phase_id and all(c.isascii() and (c.isalnum() or c in "._-") for c in phase_id),
                        "literal original phase identity")
                cost_path = inputs["cost_records"]["path"]
                ticket = prefix.prepare_append(row, cost_path=cost_path)
                retained = aggregate_original.witness(index - 1)
                prefix.commit_after_cost_retained(ticket, retained)
                committed_rows += 1
                journal.write(encoded({"index": index, "original_aggregate": retained.pin(),
                                       "aggregate_row_index": retained.row_index,
                                       "witness_kind": retained.kind,
                                       "canonical_row_sha256": digest(retained.record_bytes),
                                       "prefix_identity": prefix.diagnostic_state()["prefix_identity"],
                                       "status": "ROW_COMMITTED_ARTIFACT_REPLAY_ONLY"}))
                if index in points:
                    compare(index)
                    journal.flush()
                    os.fsync(journal.fileno())
            journal.flush()
            os.fsync(journal.fileno())
        actual = prefix.final_compare_with_reference()
        require(actual == science["cost_report"] and science["status"] == "INCOMPLETE",
                "original failed scientific report preserved field-for-field")
        write(output / "FINAL_REFERENCE_REPORT.json", actual, 256 * 1024)
        write(output / "DIFFERENTIAL_COMPARISONS.json", comparisons, 256 * 1024)
        write(output / "ORIGINAL_AGGREGATE_PIN.json", aggregate_original.pin(), 65536)
        time_gate()
        synthetic = negative_cases.run_negative_cases(output / "invariants", io=bindings,
            schema=ledger_schema, reference=cost_ledger, original_seed=rows[0], owner_binding=binding)
        require(prefix.final_compare_with_reference() == actual, "synthetic groups did not mutate replay owner")
        aggregate_reads["attempted"] += 1
        require(read_pin(inputs["cost_records"], 8 * 1048576) == raw_records,
                "whole original aggregate bytes unchanged at the second read")
        aggregate_reads["completed"] += 1
        require(aggregate_reads == {"attempted": 2, "completed": 2}, "exactly two aggregate reads")
        read_pin(inputs["scientific_result"], 128 * 1024)
        for selected in inputs["reference_originals"]:
            read_pin(selected, 65536)
        read_pin(inputs["interpreter"], 32 * 1048576)
        source_after = source_guard(manifest)
        require(source_after == source_before, "all frozen replay/wiring/reference sources unchanged")
        time_gate()
        inventory = output_inventory(output)
        elapsed = time.monotonic_ns() - START_NS
        require(elapsed < INNER_NS, "original replay deadline before final receipt")
        result = {"schema": "hepta.cost-prefix.s1-replay-result.v2",
                  "status": "AGGREGATE_METADATA_EQUIVALENT_ONLY",
                  "root_go": go_pin, "inputs": input_pin, "source_manifest": manifest_pin,
                  "actual_original_rows": len(rows), "original_projection_files": 0,
                  "original_aggregate": aggregate_original.pin(),
                  "aggregate_file_reads": aggregate_reads,
                  "aggregate_rows_committed": committed_rows,
                  "qualification_scope": "ORIGINAL_AGGREGATE_ONLY",
                  "per_phase_original_availability_verified": False,
                  "cold_owner_recovery_established": False,
                  "original_v1_failure": inputs["v1_failure"],
                  "original_noncomplete_phase_ids": failed,
                  "differential_boundaries": len(comparisons), "all_report_fields_equal": True,
                  "fixed_invariant_groups": synthetic,
                  "original_scientific_status": science["status"],
                  "scientific_completion_established": False,
                  "pinned_aggregate_and_metadata_unchanged": True, "reference_schema_and_full_auditor_unchanged": True,
                  "native_calls": 0, "reader_calls": 0, "model_calls": 0,
                  "formal_payload_reads": 0, "automatic_retries": 0,
                  "observed_elapsed_ns_after_stdlib_imports": elapsed,
                  "final_receipt_write_and_exit_not_in_sample": True,
                  "external_authoritative_exit_zero_required": True,
                  "output_inventory_before_final_receipt": inventory}
        selected = write(output / "RESULT.json", result, 60 * 1024)
        time_gate()
        print(json.dumps({"status": result["status"], "result": selected}, sort_keys=True))
        return 0
    except BaseException:
        detail = {"schema": "hepta.cost-prefix.s1-replay-failure.v2", "error": traceback.format_exc(),
                  "original_cost_files_read": 0,
                  "aggregate_file_reads": aggregate_reads,
                  "aggregate_rows_committed": committed_rows,
                  "cost_prefix_state": None if prefix is None else prefix.diagnostic_state(),
                  "qualification_scope": "ORIGINAL_AGGREGATE_ONLY",
                  "per_phase_original_availability_verified": False,
                  "cold_owner_recovery_established": False,
                  "original_v1_failure": inputs["v1_failure"],
                  "last_complete_comparison": comparisons[-1] if comparisons else None,
                  "original_input_files_not_modified": True, "automatic_retries": 0,
                  "qualification_not_established": True,
                  "native_reader_model_calls": 0, "formal_payload_reads": 0}
        write(output / "FAILURE.json", detail, 65536)
        write(output / "PARTIAL_AGGREGATE_OBSERVATION.json", {
            "original_pin": inputs["cost_records"], "file_reads": aggregate_reads,
            "rows_committed": committed_rows, "per_phase_originals_opened": 0,
            "original_v1_failure": inputs["v1_failure"]}, 65536)
        print(json.dumps({"status": "FAIL", "output_directory": str(output)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
