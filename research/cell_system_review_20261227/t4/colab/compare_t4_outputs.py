"""Compare the frozen T4 cloud run to its separate local replay without retraining."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def project_native(receipt):
    receipt = json.loads(json.dumps(receipt))
    for key in ("bytes", "sha256"):
        del receipt["journal"][key]
    return receipt


def project_result(result):
    result = json.loads(json.dumps(result))
    for key in ("total_child_cpu_seconds", "total_child_wall_seconds"):
        del result[key]
    for method in result["methods"].values():
        for key in ("training_cpu_seconds_including_reference", "training_wall_seconds_including_reference"):
            del method[key]
    result["native"] = project_native(result["native"])
    return result


def journal_check(raw, receipt):
    check(digest(raw) == receipt["journal"]["sha256"], "journal digest")
    check(len(raw) == receipt["journal"]["bytes"], "journal byte count")
    rows = [json.loads(line) for line in raw.splitlines()]
    check(len(rows) == 2 * receipt["calls"] == 18432, "journal event count")
    canonical = []
    last_clock = -1
    trace = hashlib.sha256()
    for i in range(0, len(rows), 2):
        intended, returned = rows[i:i + 2]
        check(intended["phase"] == "intent" and returned["phase"] == "returned", "journal phase")
        check(intended["sequence"] == returned["sequence"] == i // 2 + 1, "journal sequence")
        check(intended["expected"] == returned["value"], "journal oracle agreement")
        trace.update((json.dumps([intended["arguments"], returned["value"]], separators=(",", ":")) + "\n").encode())
        for row in (intended, returned):
            clock = row.pop("monotonic_ns")
            check(clock >= last_clock, "journal monotonic order")
            last_clock = clock
            canonical.append(row)
    check(trace.hexdigest() == receipt["trace_sha256"], "independent deterministic native trace")
    return canonical


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--local", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    packed = args.archive.read_bytes()
    check(len(packed) <= 33554432, "artifact cap")
    payload = {}
    with tarfile.open(args.archive, "r:gz") as archive:
        for member in archive.getmembers():
            name = PurePosixPath(member.name)
            check(member.isfile() and not name.is_absolute() and ".." not in name.parts,
                  "regular confined archive member")
            check(member.name not in payload, "duplicate archive member")
            check(member.size <= 33554432, "member cap")
            payload[member.name] = archive.extractfile(member).read()
            check(sum(map(len, payload.values())) <= 33554432, "expanded artifact cap")
    manifest = json.loads(payload.pop("OUTPUT_MANIFEST.json"))
    check(set(manifest) == set(payload), "complete output manifest")
    for name, raw in payload.items():
        check(len(raw) == manifest[name]["bytes"] and digest(raw) == manifest[name]["sha256"],
              "member identity: " + name)
    checks = {"archive_manifest_complete": True}
    for name in ("SOURCE_LOCK.json", "PROTOCOL.json"):
        checks[name] = payload[name] == (args.source / name).read_bytes()
    for name in ("TRAINING_INPUTS.json", "ASSESSMENT_INPUTS.json", "EXACT_CHECKS.json", "TRAINING_CURVES.jsonl"):
        checks[name] = payload["results/" + name] == (args.local / name).read_bytes()
    cloud_native = json.loads(payload["results/NATIVE_RECEIPT.json"])
    local_native = json.loads((args.local / "NATIVE_RECEIPT.json").read_text())
    cloud_events = journal_check(payload["results/NATIVE_CALLS.jsonl"], cloud_native)
    local_events = journal_check((args.local / "NATIVE_CALLS.jsonl").read_bytes(), local_native)
    checks["journal_events_excluding_monotonic_clock"] = cloud_events == local_events
    checks["native_receipt_excluding_verified_journal_bytes_and_digest"] = project_native(cloud_native) == project_native(local_native)
    fits = []
    for raw in (payload["results/FIT_RESULTS.json"], (args.local / "FIT_RESULTS.json").read_bytes()):
        rows = json.loads(raw)
        check(len(rows) == 96, "fit count")
        for row in rows:
            for key in ("training_cpu_seconds_including_reference", "training_wall_seconds_including_reference"):
                del row[key]
        fits.append(rows)
    checks["all_96_fits_excluding_timing"] = fits[0] == fits[1]
    cloud_result = json.loads(payload["results/RESULT.json"])
    local_result = json.loads((args.local / "RESULT.json").read_text())
    checks["all_scientific_results_excluding_declared_timing_and_journal_identity"] = project_result(cloud_result) == project_result(local_result)
    execution = json.loads(payload["CLOUD_EXECUTION.json"])
    checks["successful_cloud_child"] = execution["successful_child"] is True and execution["exit_code"] == 0 and execution["timeout"] is False
    checks["source_lock_bound"] = execution["source_lock_sha256"] == digest((args.source / "SOURCE_LOCK.json").read_bytes())
    output = {"schema": "hepta.cell.T4.local-cloud-comparison.v1", "passed": all(checks.values()),
              "checks": checks, "archive": {"bytes": len(packed), "sha256": digest(packed)},
              "verified_manifest": manifest, "cloud_execution": execution,
              "cloud_result": cloud_result, "native_calls": cloud_native["calls"],
              "comparison_scope": "All scientific values, input worlds, curves, integer native traces, 96 fits and full 18432-event journal. Exclusions only timing and independently verified journal byte identity; no numeric tolerances or omitted negative outcomes.",
              "excluded_fields": ["monotonic_ns in native journal", "journal.bytes and journal.sha256 after independent verification", "training_cpu_seconds_including_reference", "training_wall_seconds_including_reference", "total_child_cpu_seconds", "total_child_wall_seconds"],
              "new_real_world_tasks": 0, "production_adoption": False,
              "verifier_sha256": digest(Path(__file__).read_bytes())}
    with args.out.open("x") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": output["passed"], "checks": checks, "native_calls": cloud_native["calls"]}))
    check(output["passed"], "local/cloud comparison found a difference")


if __name__ == "__main__":
    main()
