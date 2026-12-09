"""Read-only full primary-gate admission and layered evidence collection."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import tarfile
import time

SOURCE_PIN = "c8824ff7e835d29f862ab7f482ce562467866b98081dcae7182cb7029d06bbbe"
RESULT_PIN = "1a4a055d3f80d60f656aeabe1aa5f8a6f59720a408f7aab700329d7a6e63ea74"
INVENTORY_PIN = "1185f007aefc7c0b17cbcbca1ecddb0317b41739dcae28323a3761930db8bbb7"
MARKER_PIN = "82f30e636b2fe9d2bc95b6c1f745ce8e1e1f175240fa0f69324d89d1b7772298"
JOB = "1a25bc863d9-e37d-23e8c"
ROOT = Path("/home/qq/HeptaRuntimeTasks/ndu-joint-gate-main-f5db-ai395-v1")
FAMILY = Path("/home/qq/HeptaRuntimeTasks/ndu-joint-ndu-risk-alpha-family-b388-v1")
LEDGER = {
    "FAMILY.json": "717936223d08af0a7393d1637bb44dee7d81041565cb77b32e4572c7b1597b9b",
    "candidate-000000001.json": "b1568f468c8bf7cc3768c78b18ce3bca4282bf4ad8b3156f547275d8aaa1f3d9",
}

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def need(value, message):
    if not value:
        raise ValueError(message)

def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

def main():
    if sys.flags.optimize:
        raise ValueError("Optimized execution is not an admitted readback")
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    destination = args.destination
    need(not destination.exists(), "Readback output already exists; retain original")
    destination.mkdir()
    wall, cpu = time.perf_counter(), time.process_time()
    platform = read(args.platform)
    need(platform["job_id"] == JOB and platform["state"] == "succeeded"
         and platform["exit_code"] == 0 and platform["output_complete"] is True
         and platform["output_durable"] is True and platform["terminal_publication_confirmed"] is True
         and not platform["timed_out"] and not platform["cancelled"], "No authoritative successful original exit")
    source, output = ROOT / "candidate", ROOT / "output"
    sys.path[:0] = [str(source), str(source / "qualified_source"),
                    str(source / "qualified_source/frozen_math"),
                    str(source / "qualified_source/frozen_gate")]
    from manifest_validation import verify_manifest
    from main_lifecycle import admit_published
    from joint_gate import Bindings

    own = verify_manifest(source, "SOURCE_MANIFEST.json", SOURCE_PIN, schema="hash_map")
    result = read(output / "RESULTS.json")
    admitted = admit_published(output, expected_marker_sha256=MARKER_PIN,
        expected_result_sha256=RESULT_PIN, expected_inventory_sha256=INVENTORY_PIN,
        expected_source_manifest_sha256=SOURCE_PIN, successful_platform_exit=True,
        current_bindings=Bindings(**result["qualification_admission"]["bindings"]))
    need({p.name for p in FAMILY.iterdir()} == set(LEDGER), "Unexpected alpha ledger member")
    for name, digest in LEDGER.items():
        need(not (FAMILY / name).is_symlink() and sha(FAMILY / name) == digest, "Persistent alpha changed")
    records, marker = read(output / "ALL_FILES.json"), read(output / "PUBLISHABLE_RESULT.json")
    observed_blocks = sorted((output / "gate").glob("block-*/OBSERVATION.json"))
    n = result["decision"]["completed_input_blocks"]
    need(n == 541 and len(observed_blocks) == n, "Complete original observation population changed")
    need([p.parent.name for p in observed_blocks] == [f"block-{i:07d}" for i in range(1, n + 1)],
         "Observation order or prefix changed")
    need(result["new_autograd_calls"] == result["optimizer_updates"] == 0
         and result["parameters_mutated_or_deployed"] is False, "Unexpected primary mutation")
    observation_records = []
    for p in observed_blocks:
        name = p.relative_to(output).as_posix()
        need(records["files"][name]["sha256"] == sha(p), "Observation digest changed")
        observation_records.append({"path": name, **records["files"][name]})
    proof = {
        "schema": "hepta.primary-gate.independent-complete-artifact-readback.v1",
        "status": "passed", "job_id": JOB, "platform_terminal_sha256": sha(args.platform),
        "original_source_manifest_sha256": SOURCE_PIN, "source_verification": own,
        "original_result_sha256": RESULT_PIN, "original_marker_sha256": MARKER_PIN,
        "original_inventory_sha256": INVENTORY_PIN, "original_output": str(output),
        "complete_raw_files_independently_rehashed": records["file_count"],
        "raw_bytes_excluding_inventory_and_marker": records["bytes"],
        "raw_bytes_including_inventory_and_marker": records["bytes"]
            + (output / "ALL_FILES.json").stat().st_size + (output / "PUBLISHABLE_RESULT.json").stat().st_size,
        "original_scientific_readback_sha256": result["readback_sha256"],
        "final_marker_checked": marker, "published_admission": admitted,
        "alpha_ledger_sha256": LEDGER, "complete_observation_files": n,
        "actual_counts": result["actual_counts"], "new_neural_forwards": 0,
        "new_random_draws": 0, "new_alpha_claims": 0, "new_optimizer_updates": 0,
        "original_science_and_ledger_modified": False,
        "no_failed_prefix_present": True,
        "hash_identity_does_not_prove_numerical_totality_or_OS_independence": True,
        "private_weights_or_Adam_exported": False,
        "full_native_media_and_numeric_packets_remain_at_original_path": True,
        "elapsed": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu},
    }
    write(destination / "INDEPENDENT_READBACK.json", proof)
    write(destination / "OBSERVATION_FILES.json", {"files": observation_records, "count": n})
    paths = {f"output/{p.relative_to(output).as_posix()}": p for p in observed_blocks}
    for name in ("ADMISSION.json", "ACTUAL_RESTORE.json", "PROPOSAL.json", "RESULTS.json",
                 "READBACK.json", "RESOURCES.json", "PUBLISHABLE_RESULT.json",
                 "gate/FREEZE.json", "gate/DECISION.json"):
        paths["output/" + name] = output / name
    for name in LEDGER:
        paths["alpha-ledger/" + name] = FAMILY / name
    paths["platform/NATIVE_TERMINAL.json"] = args.platform
    native = Path("/home/qq/.local/state/hepta-runtime-mac-worker/jobs") / JOB
    for name in ("request.json", "exit.json", "stdout.log", "stderr.log"):
        paths["platform/original/" + name] = native / name
    paths["review/ROOT_START_REVIEW.json"] = ROOT / "ROOT_START_REVIEW.json"
    paths["readback/INDEPENDENT_READBACK.json"] = destination / "INDEPENDENT_READBACK.json"
    paths["readback/OBSERVATION_FILES.json"] = destination / "OBSERVATION_FILES.json"
    paths["readback/readback_primary.py"] = Path(__file__)
    archives = []
    for archive_name, members in (
        ("OBSERVATIONS_AND_TERMINAL.tar.xz", paths),
        ("ORIGINAL_INVENTORY.tar.xz", {"output/ALL_FILES.json": output / "ALL_FILES.json"}),
    ):
        archive_path = destination / archive_name
        manifest = []
        with archive_path.open("xb") as raw, tarfile.open(fileobj=raw, mode="w:xz", preset=6) as archive:
            for name, path in sorted(members.items()):
                need(path.is_file() and not path.is_symlink(), "Missing or aliased evidence: " + str(path))
                stat = path.stat()
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = stat.st_size, 0o600, 0
                with path.open("rb") as inp:
                    archive.addfile(info, inp)
                manifest.append({"path": name, "bytes": stat.st_size, "sha256": sha(path)})
        archives.append({"archive": archive_name, "bytes": archive_path.stat().st_size,
                         "sha256": sha(archive_path), "members": manifest})
    report = {"schema": "hepta.primary-gate.layered-evidence-archives.v1", "archives": archives,
              "contains_every_original_observation": True,
              "contains_original_complete_raw_inventory": True,
              "is_complete_raw_media_archive": False,
              "complete_raw_remains": str(output),
              "original_artifacts_were_not_modified_or_removed": True,
              "new_neural_calls": 0}
    write(destination / "ARCHIVE_MANIFEST.json", report)
    print(json.dumps({"status": "passed", "accepted": admitted["accepted"],
        "complete_raw_files": records["file_count"], "complete_observations": n,
        "archive_summaries": [{k: v for k, v in a.items() if k != "members"} for a in archives],
        "readback_sha256": sha(destination / "INDEPENDENT_READBACK.json")}, sort_keys=True))

if __name__ == "__main__":
    main()
