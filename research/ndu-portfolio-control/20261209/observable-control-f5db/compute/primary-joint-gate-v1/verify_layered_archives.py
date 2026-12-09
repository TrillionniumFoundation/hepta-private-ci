"""Verify complete local layered evidence; full media stay on the named runtime."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import sys
import tarfile

PINS = {
    "OBSERVATIONS_AND_TERMINAL.tar.xz": "9c1630ab4f5c74cfe62e577b5f50df89e02de607fbf76524340fd9c6fc2ca0e9",
    "ORIGINAL_INVENTORY.tar.xz": "883995876aa80075e80855aaf6e421348d076dfce4f77f7633d7e8f2593f979e",
    "FROZEN_SOURCE.tar.xz": "1b7517b35c4642d03c42c712c5362e25d390ffac2c90d288f6cbb358a09616d6",
    "ARCHIVE_MANIFEST.json": "7258921c8af9da465e4b10c813a770efc5eeb84792097d56bc926b6192b9eeee",
}
SOURCE = "c8824ff7e835d29f862ab7f482ce562467866b98081dcae7182cb7029d06bbbe"
RESULT = "1a4a055d3f80d60f656aeabe1aa5f8a6f59720a408f7aab700329d7a6e63ea74"
MARKER = "82f30e636b2fe9d2bc95b6c1f745ce8e1e1f175240fa0f69324d89d1b7772298"
INVENTORY = "1185f007aefc7c0b17cbcbca1ecddb0317b41739dcae28323a3761930db8bbb7"

def need(value, message):
    if not value:
        raise ValueError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def members(path):
    with tarfile.open(path) as archive:
        names = archive.getnames()
        need(len(names) == len(set(names)), "Repeated tar member")
        result = {}
        for member in archive.getmembers():
            name = PurePosixPath(member.name)
            need(member.isfile() and not name.is_absolute() and ".." not in name.parts,
                 "Unsafe archive member")
            result[member.name] = archive.extractfile(member).read()
        return result

def main():
    need(not sys.flags.optimize, "Optimized execution is not an admitted verification")
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root
    for name, expected in PINS.items():
        need(digest((root / name).read_bytes()) == expected, "Pinned archive changed: " + name)
    source = members(root / "FROZEN_SOURCE.tar.xz")
    need(digest(source["SOURCE_MANIFEST.json"]) == SOURCE, "Wrong primary source")
    manifest = json.loads(source["SOURCE_MANIFEST.json"])
    need(set(source) == set(manifest["files"]) | {"SOURCE_MANIFEST.json"}, "Source members differ")
    for name, expected in manifest["files"].items():
        need(digest(source[name]) == expected, "Source hash changed: " + name)
    descriptions = json.loads((root / "ARCHIVE_MANIFEST.json").read_bytes())
    bundles = {}
    for archive in descriptions["archives"]:
        contained = members(root / archive["archive"])
        declared = {r["path"]: r for r in archive["members"]}
        need(set(contained) == set(declared), "Layered archive population differs")
        for name, data in contained.items():
            need(digest(data) == declared[name]["sha256"] and len(data) == declared[name]["bytes"],
                 "Archive member changed: " + name)
        bundles[archive["archive"]] = contained
    evidence = bundles["OBSERVATIONS_AND_TERMINAL.tar.xz"]
    inventory_data = bundles["ORIGINAL_INVENTORY.tar.xz"]["output/ALL_FILES.json"]
    need(digest(inventory_data) == INVENTORY, "Original raw inventory differs")
    inventory = json.loads(inventory_data)
    need(inventory["file_count"] == len(inventory["files"]) == 205451, "Original raw file count")
    need(inventory["bytes"] == sum(r["bytes"] for r in inventory["files"].values()) == 5796470872,
         "Original raw byte count")
    verified_original_members = 0
    for name, data in evidence.items():
        if name.startswith("output/") and name != "output/PUBLISHABLE_RESULT.json":
            entry = inventory["files"][name.removeprefix("output/")]
            need(digest(data) == entry["sha256"] and len(data) == entry["bytes"],
                 "Exported original differs from complete inventory: " + name)
            verified_original_members += 1
    need(digest(evidence["output/RESULTS.json"]) == RESULT, "Original result differs")
    need(digest(evidence["output/PUBLISHABLE_RESULT.json"]) == MARKER, "Last marker differs")
    result = json.loads(evidence["output/RESULTS.json"])
    marker = json.loads(evidence["output/PUBLISHABLE_RESULT.json"])
    native = json.loads(evidence["platform/NATIVE_TERMINAL.json"])
    readback = json.loads(evidence["readback/INDEPENDENT_READBACK.json"])
    need(native["job_id"] == "1a25bc863d9-e37d-23e8c" and native["state"] == "succeeded"
         and native["exit_code"] == 0 and native["output_complete"] and native["output_durable"]
         and not native["timed_out"] and not native["cancelled"], "No original successful native completion")
    need(marker["result_sha256"] == RESULT and marker["inventory_sha256"] == INVENTORY
         and marker["source_manifest_sha256"] == SOURCE
         and marker["outer_native_readback_and_final_checks_completed"], "Incomplete final publication")
    need(result["status"] == "complete_outer_verified_primary_gate"
         and result["decision"]["accepted"] is marker["accepted"] is True
         and result["decision"]["status"] == "admitted_both_conditions", "Scientific terminal status differs")
    observations = sorted(name for name in evidence if name.endswith("/OBSERVATION.json"))
    need(observations == [f"output/gate/block-{i:07d}/OBSERVATION.json" for i in range(1, 542)],
         "Incomplete observation prefix")
    for name, expected in result["alpha_ledger_sha256"].items():
        need(digest(evidence["alpha-ledger/" + name]) == expected, "Canonical alpha ledger changed")
    need(readback["status"] == "passed" and readback["complete_raw_files_independently_rehashed"] == 205451
         and readback["original_inventory_sha256"] == INVENTORY, "No complete original runtime readback")
    report = {
        "schema": "hepta.primary-gate.portable-layered-archive-readback.v1",
        "status": "passed", "source_files": len(source), "terminal_bundle_members": len(evidence),
        "original_inventory_files": 205451, "original_output_files_including_inventory_and_marker": 205453,
        "original_output_bytes_including_inventory_and_marker": 5835923851,
        "complete_original_observations": len(observations),
        "exported_original_files_matched_to_full_inventory": verified_original_members,
        "source_manifest_sha256": SOURCE, "result_sha256": RESULT, "marker_sha256": MARKER,
        "inventory_sha256": INVENTORY, "accepted_conditional_on_registered_law": True,
        "new_neural_calls": 0, "new_alpha_claims": 0, "new_random_draws": 0,
        "full_media_and_numeric_packets_available_locally": False,
        "full_original_runtime_hash_readback_receipt_sha256":
            digest(evidence["readback/INDEPENDENT_READBACK.json"]),
        "raw_runtime_path": "/home/qq/HeptaRuntimeTasks/ndu-joint-gate-main-f5db-ai395-v1/output",
        "numerical_totality_OS_independence_natural_generalization_or_global_optimality_proved": False,
        "original_archives_and_scientific_files_modified": False,
    }
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, sort_keys=True, indent=2)
            output.write("\n")
    print(json.dumps(report, sort_keys=True))

if __name__ == "__main__":
    main()
