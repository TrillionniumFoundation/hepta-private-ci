"""Publish a new recovery checkpoint from exact core bytes and new fixed evidence."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
T8 = SOURCE / "t8"
CHECKPOINT = ROOT / "checkpoint-primary-v1"
PREFIX = "research/cell_system_review_20261227/"
BASE = PREFIX + "t8/"
CHECKPOINT_ID = "t8-primary-recovery-static-20261227-v1"
CORE = ["PROTOCOL.json", "METHOD.md", "guard_curvature.py", "guard_session.py",
        "rules.py", "run_online_guard.py", "preflight.py", "run_bounded.py",
        "build_cloud_bundle.py", "cloud_template.py.in"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def save(path, value):
    with path.open("x") as out:
        json.dump(value, out, sort_keys=True, indent=2)
        out.write("\n")


def record(path, repo_path, kind, original_repo_path=None):
    data = path.read_bytes()
    row = {"repo_path": repo_path, "local_path": str(path), "bytes": len(data),
           "sha256": sha(data), "git_blob_sha1": blob(data), "kind": kind}
    if original_repo_path is not None:
        row["original_repo_path"] = original_repo_path
    return row


def main():
    original_raw = (ROOT / "ORIGINAL_PUBLICATION_MANIFEST.json").read_bytes()
    original = json.loads(original_raw)
    expected = {row["repo_path"]: row for row in original["files"]}
    if sha(original_raw) != "95d69fb5bdeec13de3f50b9d7c98b8e3dc6b4a066fc92422605aca89140230ba":
        raise ValueError("Original manifest identity differs")
    fixed_raw = (CHECKPOINT / "PREFLIGHT_RESULT_RECOVERY_1.json").read_bytes()
    fixed = json.loads(fixed_raw)
    execution = json.loads((CHECKPOINT / "STATIC_EXECUTION.json").read_bytes())
    if (execution["exit_code"] != 0 or execution["timeout"] or execution["changed_sources"]
            or fixed["status"] != "passed" or not execution["not_the_original_ROG_execution"]):
        raise ValueError("New recovery fixed check has not passed")
    if set(fixed["source_sha256"]) != set(CORE):
        raise ValueError("The new fixed check must cover exactly the unchanged10 core inputs")
    for name in CORE:
        data = (T8 / name).read_bytes()
        old = expected[BASE + name]
        if (len(data) != old["bytes"] or sha(data) != old["sha256"] or blob(data) != old["git_blob_sha1"]
                or sha(data) != fixed["source_sha256"][name]):
            raise ValueError("Core source changed: " + name)
    dependencies = []
    for old in original["unchanged_repo_dependencies"]:
        rel = old["repo_path"][len(PREFIX):]
        path = SOURCE / rel
        row = record(path, old["repo_path"], "exact_original_frozen_dependency")
        if any(row[key] != old[key] for key in ("bytes", "sha256", "git_blob_sha1")):
            raise ValueError("Frozen dependency changed: " + rel)
        dependencies.append(row)
    with (T8 / "PREFLIGHT_CHECKS.json").open("xb") as out:
        out.write(fixed_raw)
    portable_dependencies = [
        {"repo_path": row["repo_path"],
         "source_relative_path": "../" + row["repo_path"][len(PREFIX):],
         "bytes": row["bytes"], "sha256": row["sha256"], "git_blob_sha1": row["git_blob_sha1"]}
        for row in dependencies]
    save(T8 / "DEPENDENCIES.json", {
        "schema": "hepta.cell.T8.recovery-frozen-dependencies.v1",
        "checkpoint_id": CHECKPOINT_ID,
        "scope": "New portable inventory of the same10 exact frozen dependencies; not the old ROG metadata bytes.",
        "original_publication_manifest_sha256": sha(original_raw),
        "T7_source_commit": "d03960646fbb1b00f2a7a54b13c453dc74e1c603",
        "recovery_GitHub_reference_commit": "66837aac10f5fd6a76637a49de41470673195461",
        "core_and_dependency_bytes_unchanged": True,
        "files": portable_dependencies,
    })
    locked = {name: sha((T8 / name).read_bytes()) for name in CORE + ["PREFLIGHT_CHECKS.json", "DEPENDENCIES.json"]}
    locked.update({"../" + row["repo_path"][len(PREFIX):]: row["sha256"] for row in dependencies})
    save(T8 / "SOURCE_LOCK.json", {
        "schema": "hepta.cell.T8.source-lock.v1",
        "checkpoint_id": CHECKPOINT_ID,
        "files": dict(sorted(locked.items())),
        "original_ROG_source_lock_sha256": original["source_lock_sha256"],
        "original_ROG_preflight_result_sha256": original["final_preflight_result_sha256"],
        "original_ROG_preflight_result_available": False,
        "core_and_frozen_dependency_bytes_unchanged": True,
        "scientific_protocol_changed": False,
        "final_fixed_preflight_sha256": sha(fixed_raw),
        "review_scope": "Root-reviewed original core recovered with all identities equal; new actual fixed rational/AST check, not a recreated ROG timing record.",
        "new_study_worlds_generated": 0, "fit_calls": 0, "native_calls": 0,
        "GitHub_freeze_required_before_science": True,
    })
    build_plan = {"checkpoint_id": CHECKPOINT_ID, "scope": "New source packaging only, no model import or science",
                  "source_lock_sha256": sha((T8 / "SOURCE_LOCK.json").read_bytes()),
                  "builder_sha256": sha((T8 / "build_cloud_bundle.py").read_bytes()),
                  "wall_budget_seconds": 60, "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
    save(CHECKPOINT / "CLOUD_BUILD_PLAN.json", build_plan)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    with (CHECKPOINT / "cloud-build.stdout").open("xb") as out, (CHECKPOINT / "cloud-build.stderr").open("xb") as err:
        completed = subprocess.run([sys.executable, "-B", str(T8 / "build_cloud_bundle.py")],
                                   stdout=out, stderr=err, timeout=60, check=False)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    changed = [name for name, digest in locked.items() if sha((T8 / name).read_bytes()) != digest]
    save(CHECKPOINT / "CLOUD_BUILD_EXECUTION.json", {
        "checkpoint_id": CHECKPOINT_ID, "not_the_original_ROG_build": True,
        "exit_code": completed.returncode, "changed_sources": changed,
        "child_cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
        "child_launch_wait_wall_seconds": time.perf_counter() - start,
        "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0,
    })
    if completed.returncode != 0 or changed:
        raise RuntimeError("New packaging failed; preserve all partial evidence")

    # Original availability is evaluated by bytes, not merely by a current
    # same-named file. New metadata deliberately does not match the old record.
    availability = []
    matched_originals = []
    for old in original["files"]:
        suffix = old["repo_path"][len(BASE):]
        candidates = [T8 / suffix, ROOT / "original-recovered" / suffix]
        found = None
        for path in candidates:
            if path.is_file():
                data = path.read_bytes()
                if len(data) == old["bytes"] and sha(data) == old["sha256"] and blob(data) == old["git_blob_sha1"]:
                    found = path
                    break
        row = {"original_repo_path": old["repo_path"], "original_remote_path": old["remote_path"],
               "bytes": old["bytes"], "sha256": old["sha256"], "git_blob_sha1": old["git_blob_sha1"],
               "original_bytes_available": found is not None,
               "recovered_local_path": str(found) if found is not None else None,
               "status": "exact_original_recovered" if found is not None else "original_bytes_not_recovered_ROG_unreachable"}
        availability.append(row)
        if found is not None:
            matched_originals.append((old, found))
    missing = [row for row in availability if not row["original_bytes_available"]]
    save(ROOT / "ORIGINAL_AVAILABILITY.json", {
        "scope": "Availability of exact old bytes; this is not an assertion that every original manifest item is downloadable.",
        "original_manifest_sha256": sha(original_raw), "files": availability,
        "original_public_items_recovered_excluding_manifest": len(matched_originals),
        "original_public_items_unavailable": len(missing),
        "original_manifest_itself_available": True,
        "original20_core_and_dependencies_available": True,
        "old_ROG_unobserved_time_values_guessed": False,
        "original_ROG_scientific_execution_started": False,
        "new_T8_scientific_execution_started": False,
    })
    overview = f"""# T8 primary recovery checkpoint

This is a new packaging/evidence checkpoint on the exact original10 scientific
core files and10 frozen dependencies. The scientific protocol, seeds
278001..278024, three arms, A-only guard, 48-candidate cap and assessment barrier
are unchanged. No T8 study world, fit or native call has been executed.

The local execution environment and old functions.store cache were lost. ROG
originals were previously durable but its connector is now unreachable. Source
views, retained creation text and GitHub dependencies recovered all20 exact
source identities. The final METHOD tail and preflight syntax condition were
restored from their actual creation edits and checked against bytes, SHA256 and
Git blob SHA1. An initially mistyped METHOD candidate failed the hash gate and
was not installed as an original.

## New fixed evidence, not old timestamps

The old ROG PREFLIGHT_RESULT_2/PREFLIGHT_CHECKS raw bytes remain unavailable.
Their expected hash is retained in the ORIGINAL_ROG publication manifest.
No unseen timing field was guessed. A new, explicitly authorized fixed
rational/AST preflight was executed on the exact recovered source set:

- checkpoint: {CHECKPOINT_ID}
- result SHA256: {sha(fixed_raw)}
- child CPU seconds: {execution["child_cpu_seconds"]}
- child launch/wait wall seconds: {execution["child_launch_wait_wall_seconds"]}
- exit: {execution["exit_code"]}; changed sources: {execution["changed_sources"]}
- study worlds / fits / native calls: 0 / 0 / 0

The new PREFLIGHT_CHECKS, DEPENDENCIES, SOURCE_LOCK and cloud bundle therefore have
new identities. They must not be labelled as the old ROG source-lock or cloud
entry. The core files and frozen dependencies themselves match the original
publication identities exactly.

## Original evidence availability

{len(matched_originals)} of the original41 public-file byte payloads are
recovered, plus the original publication manifest itself.
{len(missing)} original payloads remain unavailable. ORIGINAL_AVAILABILITY.json
lists every item and its exact old identity. The old manifest is retained as an
ORIGINAL_ROG reference, not as a promise that all its links are available.

Some original records were recovered deterministically from retained actual
creation/console values and accepted only when all original identities matched.
For example, the first preflight's inner timing was actually observed, while
the second preflight's unseen inner timing was not guessed. Original records
are archived separately under recovery/retained_original_bytes. They do not
replace the new execution and its measured cost.

## Review, freeze and execution

Root previously reviewed the identical mathematical and numerical source path.
The new fixed execution rechecks twelve rational AD cases, six strict-floor and
sign cases, interval edge cases, and the exact inverse AST relation to T7 fit.
This does not claim that a retired peer completed T8 implementation review.

Root must push and verify the new source freeze before the single scientific
run. Cloud priority remains HeptaRuntime Colab/Kaggle where an owned resource is
available. New allocation, submit and science counts in this recovery are zero.
The prior RESOURCE_SELECTION raw record is available only if individually marked
as recovered; missing prior provider evidence is not replaced by fabricated logs.

Use run_bounded.py with a new owned attempt directory and the real frozen
40-hex commit, or the newly identified cloud_entry_t8.py. The frozen native
library requires Linux x86-64. Collect the cloud artifact, separate finalization
record, final stdout and actual lifecycle receipt. New fixed-check and packaging
costs are recovery costs, separate from any future study budget.
"""
    with (ROOT / "RECOVERY_CHECKPOINT.md").open("x") as out:
        out.write(overview)

    publication = []
    for name in CORE + ["PREFLIGHT_CHECKS.json", "DEPENDENCIES.json", "SOURCE_LOCK.json",
                         "cloud_entry_t8.py", "CLOUD_BUNDLE.json"]:
        publication.append(record(T8 / name, BASE + name, "actual_primary_source_or_checkpoint"))
    recovery_files = [
        ("RECOVERY_CHECKPOINT.md", "RECOVERY_CHECKPOINT.md"),
        ("ORIGINAL_PUBLICATION_MANIFEST.json", "recovery/ORIGINAL_ROG_PUBLICATION_MANIFEST.json"),
        ("ORIGINAL_AVAILABILITY.json", "recovery/ORIGINAL_AVAILABILITY.json"),
        ("VIEW_RECOVERY_RESULT.json", "recovery/VIEW_RECOVERY_RESULT.json"),
        ("DEPENDENCIES_RECOVERY_RESULT.json", "recovery/DEPENDENCIES_RECOVERY_RESULT.json"),
        ("CORE_LAST_TWO_RECOVERY_RESULT.json", "recovery/CORE_LAST_TWO_RECOVERY_RESULT.json"),
        ("EXACT_CORE_AND_DEPENDENCIES_RECOVERY.json", "recovery/EXACT_CORE_AND_DEPENDENCIES_RECOVERY.json"),
        ("KNOWN_RECORDS_RECOVERY_RESULT.json", "recovery/KNOWN_RECORDS_RECOVERY_RESULT.json"),
        ("run_static_checkpoint.py", "recovery/run_static_checkpoint.py"),
        ("recover_known_original_records.py", "recovery/recover_known_original_records.py"),
        ("build_primary_publication.py", "recovery/build_primary_publication.py"),
    ]
    for local, repo in recovery_files:
        publication.append(record(ROOT / local, BASE + repo, "actual_recovery_record_or_tool"))
    for path in sorted(CHECKPOINT.iterdir()):
        if path.is_file():
            publication.append(record(path, BASE + "recovery/checkpoint-primary-v1/" + path.name,
                                      "actual_new_fixed_check_or_packaging_evidence"))
    for old, path in matched_originals:
        suffix = old["repo_path"][len(BASE):]
        if suffix in CORE:
            continue
        publication.append(record(path, BASE + "recovery/retained_original_bytes/" + suffix,
                                  "exact_recovered_original_bytes", old["repo_path"]))
    if len({row["repo_path"] for row in publication}) != len(publication):
        raise ValueError("Duplicate primary publication path")
    manifest = {
        "schema": "hepta.cell.T8.primary-recovery-publication-manifest.v1",
        "checkpoint_id": CHECKPOINT_ID,
        "scope": "Only actually available recovered files and newly executed fixed evidence; not the old complete ROG publication.",
        "files": publication, "unchanged_repo_dependencies": dependencies,
        "source_lock_sha256": sha((T8 / "SOURCE_LOCK.json").read_bytes()),
        "cloud_bundle": json.loads((T8 / "CLOUD_BUNDLE.json").read_bytes()),
        "new_fixed_preflight_sha256": sha(fixed_raw),
        "original_ROG_manifest_sha256": sha(original_raw),
        "original_ROG_unavailable_file_count": len(missing),
        "source_code_and_scientific_protocol_unchanged": True,
        "manifest_self_entry_omitted_to_avoid_self_hash": True,
        "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0,
        "cloud_runtime_allocations": 0, "scientific_submissions": 0,
        "run_entry_after_root_GitHub_freeze": {
            "bounded": str(T8 / "run_bounded.py"),
            "arguments": ["ABSENT_OWNED_ATTEMPT_DIRECTORY", "--freeze-commit", "ROOT_VERIFIED_40_HEX_COMMIT"],
            "cloud_source": str(T8 / "cloud_entry_t8.py"),
        },
    }
    manifest_path = ROOT / "PRIMARY_PUBLICATION_MANIFEST.json"
    save(manifest_path, manifest)
    self_record = record(manifest_path, BASE + "PUBLICATION_MANIFEST.json", "new_primary_publication_manifest")
    all_entries = publication + dependencies + [self_record]
    if len({row["repo_path"] for row in all_entries}) != len(all_entries):
        raise ValueError("Duplicate archive path")
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:") as archive:
        for row in sorted(all_entries, key=lambda row: row["repo_path"]):
            data = Path(row["local_path"]).read_bytes()
            if sha(data) != row["sha256"] or len(data) != row["bytes"] or blob(data) != row["git_blob_sha1"]:
                raise ValueError("Publication member changed before transport packaging")
            item = tarfile.TarInfo(row["repo_path"])
            item.size, item.mtime, item.mode = len(data), 0, 0o644
            archive.addfile(item, io.BytesIO(data))
    packed = gzip.compress(stream.getvalue(), mtime=0)
    archive_path = ROOT / "T8_PRIMARY_RECOVERY_PUBLICATION.tar.gz"
    with archive_path.open("xb") as out:
        out.write(packed)
    receipt = {"checkpoint_id": CHECKPOINT_ID,
               "publication_manifest": self_record,
               "publication_files_excluding_manifest": len(publication),
               "unchanged_dependencies": len(dependencies),
               "archive": {"local_path": str(archive_path), "bytes": len(packed), "sha256": sha(packed),
                           "members": len(all_entries)},
               "source_lock_sha256": manifest["source_lock_sha256"],
               "cloud_bundle": manifest["cloud_bundle"],
               "new_fixed_preflight_sha256": sha(fixed_raw),
               "original_unavailable_count": len(missing),
               "new_study_worlds": 0, "fit_calls": 0, "native_calls": 0}
    save(ROOT / "PRIMARY_PACKAGE_RECEIPT.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()

