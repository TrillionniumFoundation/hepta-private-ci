"""Publish exact migration evidence with declared path/metadata projection.

This collection step runs no scientific consumer, model, native code or gate.
The private candidate and its raw attempts stay unchanged.
"""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile

PREFIX = "research/cell_rsi_audit_20261228/validation/document_migration"
HISTORICAL = "6f9c1d5adba582098378573a56cee66a112c15ec"
BASE = "a575de73aea72663c56aee2ec75fd9a4c5b22c27"
RETIRED = "research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def archive_bytes(items):
    target = io.BytesIO()
    with tarfile.open(fileobj=target, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, raw in sorted(items.items()):
            logical = PurePosixPath(name)
            if logical.is_absolute() or ".." in logical.parts:
                raise ValueError("unsafe publication member")
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            archive.addfile(info, io.BytesIO(raw))
    return gzip.compress(target.getvalue(), mtime=0)


def normalize_source_archive(raw):
    items = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for item in archive.getmembers():
            if not item.isfile() or item.name in items:
                raise ValueError("unexpected original source archive member")
            items[item.name] = archive.extractfile(item).read()
    return archive_bytes(items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-directory", type=Path, required=True)
    args = parser.parse_args()
    task = args.task_directory.resolve()
    repo = task / "candidate"
    publication = task / "publication_v3"
    publication.mkdir(exist_ok=False)
    evidence = publication / PREFIX
    evidence.mkdir(parents=True)
    final = task / "attempts/007-regression"
    candidate = json.loads((final / "CANDIDATE.json").read_bytes())
    regression = json.loads((final / "consumer/RESULT.json").read_bytes())
    source_freeze = json.loads((final / "consumer/SOURCE_FREEZE.json").read_bytes())
    unchanged = json.loads((final / "SOURCE_UNCHANGED.json").read_bytes())
    if not regression["passed"] or len(regression["checks"]) != 20:
        raise ValueError("final regression is not the expected successful attempt")
    if not unchanged["unchanged"] or unchanged["source_sha256"] != source_freeze["source_sha256"]:
        raise ValueError("final source identities changed")
    if candidate["source_sha256"] != source_freeze["source_sha256"] or candidate["candidate_parent"] != BASE:
        raise ValueError("candidate/source freeze disagreement")
    patch = (final / "candidate.patch").read_bytes()
    if sha(patch) != candidate["patch_sha256"]:
        raise ValueError("candidate patch changed")
    put(task / "MIGRATION_v3.patch", patch)

    projection = []
    replacements = ((str(repo), "<repository>"), (str(task), "<task-directory>"),
                    (str(Path.home()), "<operator-home>"))

    def project(name, raw):
        if name.startswith("RUNTIME_OBSERVATIONS") and name.endswith(".json"):
            observed = json.loads(raw)
            for job in observed["jobs"].values():
                for stream in ("stdout", "stderr"):
                    log = job["logs"][stream]
                    original_bytes = bytes.fromhex(log["bytes_hex"])
                    text = log["text"]
                    for old, new in replacements:
                        text = text.replace(old, new)
                    if text != log["text"]:
                        del log["bytes_hex"]
                        del log["text"]
                        log["projected_text"] = text
                        log["projected_bytes_hex"] = text.encode().hex()
                        log["original_stream_sha256"] = sha(original_bytes)
                        log["original_stream_bytes"] = len(original_bytes)
                        log["projected_stream_bytes"] = len(text.encode())
                        log["projection"] = "Account/work-directory prefixes only; status, original byte sizes and offsets retain observed values."
            value = encoded(observed)
            method = "Explicit structured stream projection; original raw stream hash retained; no hidden unprojected hexadecimal copy"
        elif name.endswith("SOURCE.tar.gz"):
            value = normalize_source_archive(raw)
            method = "tar ownership/names/timestamps normalized; every source payload unchanged"
        else:
            value = raw
            method = "account/work-directory prefix projection only"
            try:
                text = raw.decode()
                for old, new in replacements:
                    text = text.replace(old, new)
                value = text.encode()
            except UnicodeDecodeError:
                method = "unchanged binary"
        projection.append({"source": "<task-directory>/" + name,
                           "original_bytes": len(raw), "original_sha256": sha(raw),
                           "published_bytes": len(value), "published_sha256": sha(value),
                           "changed": value != raw, "method": method})
        return value

    attempt_items = {}
    for attempt in ("004-regression", "005-regression", "006-regression", "006-late-failure-discovery", "007-regression", "007-integration-latest", "008-prepare-current"):
        folder = task / "attempts" / attempt
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            name = path.relative_to(task).as_posix()
            if path.name == "candidate.patch":
                continue
            attempt_items[name] = project(name, path.read_bytes())
    put(evidence / "ATTEMPTS.tar.gz", archive_bytes(attempt_items))
    direct = {
        "CANDIDATE.json": "CANDIDATE.json",
        "SOURCE_UNCHANGED.json": "SOURCE_UNCHANGED.json",
        "RESULT.json": "consumer/RESULT.json",
        "SOURCE_FREEZE.json": "consumer/SOURCE_FREEZE.json",
        "COLLECTION.json": "consumer/collection.json",
        "NATIVE_COLLECTION.json": "consumer/native.json",
        "LATE_NATIVE_CLI.json": "consumer/late_native_cli.json",
        "late_native_cli.stdout.txt": "consumer/late_native_cli.stdout.txt",
        "late_native_cli.stderr.txt": "consumer/late_native_cli.stderr.txt",
        "late_native_cli.process.json": "consumer/late_native_cli.process.json",
        "development_docs.stdout.txt": "development_docs.stdout.txt",
        "development_docs.stderr.txt": "development_docs.stderr.txt",
        "development_docs.process.json": "development_docs.process.json",
    }
    for target, original in direct.items():
        name = "attempts/007-regression/" + original
        put(evidence / target, project(name, (task / name).read_bytes()))
    prior_failure = "attempts/006-late-failure-discovery/RESULT.json"
    put(evidence / "PRE_FIX_FALSE_SUCCESS.json",
        project(prior_failure, (task / prior_failure).read_bytes()))
    for name, digest in source_freeze["source_sha256"].items():
        raw = (repo / name).read_bytes()
        if sha(raw) != digest:
            raise ValueError("current candidate source changed: " + name)
        put(publication / name, raw)

    policy_files = ["docs/DEVELOPMENT.md", "docs/governance/DOCUMENT_SYSTEM.json",
                    "docs/evidence/INDEX.json", "scripts/hepta-docs.py"]
    policy = {}
    for name in policy_files:
        current = (repo / name).read_bytes()
        identities = {"working_sha256": sha(current), "bytes": len(current)}
        for label, commit in (("candidate_parent", BASE), ("historical_anchor", HISTORICAL)):
            p = subprocess.run(["git", "--no-replace-objects", "-c", "protocol.allow=never",
                                "-C", str(repo), "show", commit + ":" + name],
                               capture_output=True, check=True)
            if p.stdout != current:
                raise ValueError("policy or original verifier changed: " + name)
            identities[label + "_sha256"] = sha(p.stdout)
        policy[name] = identities
    put(evidence / "POLICY_PRESERVATION.json", encoded({
        "unchanged": True, "files": policy, "allowlist_or_classifier_change": False}))
    observations = json.loads((task / "RUNTIME_OBSERVATIONS_v3.json").read_bytes())
    for job in observations["jobs"].values():
        status, logs = job["status"], job["logs"]
        if status["state"] != "succeeded" or status["exit_code"] != 0 or not status["output_complete"]:
            raise ValueError("remote execution observation not successful/complete")
        for stream in ("stdout", "stderr"):
            if not logs[stream]["eof"] or logs[stream]["offset"] != 0:
                raise ValueError("partial observed runtime logs")
            if bytes.fromhex(logs[stream]["bytes_hex"]).decode() != logs[stream]["text"]:
                raise ValueError("observed log byte/text disagreement")
    put(evidence / "RUNTIME_OBSERVATIONS.json",
        project("RUNTIME_OBSERVATIONS_v3.json", (task / "RUNTIME_OBSERVATIONS_v3.json").read_bytes()))

    recovery = {
        "schema": "hepta.editing-migration.recovery-scope.v1",
        "earlier_local_raw_files_recovered": False,
        "reason": "The original local executor became offline and was reset. A later direct path probe found both original /tmp task directories absent.",
        "scope": "The following records preserve observed tool-output facts; they are not recovered original process files or invented reruns.",
        "observed_local_preparation_attempts": [
            {"attempt": "001 local clone preparation", "returncode": 128,
             "message_excerpt": "remote: warning: lazy fetching disabled; some objects may not be available; remote: fatal: could not fetch c6510053659ab27d106adc79f20500e109faadc9 from promisor remote",
             "scientific_consumers_executed": 0},
            {"attempt": "002 local source materialization", "returncode": 1,
             "exception": "ValueError: unsafe historical path: tools/hcsn/direct_stem_20261227/../foundation_20261227/artifacts.py",
             "resolution": "Normalize the original verified relative source address, then apply canonical in-repository path validation. Raw traversal requests remain rejected.",
             "scientific_consumers_executed": 0},
            {"attempt": "003 local source materialization", "returncode": 0,
             "observed_stdout": {"files": 552, "bytes": 10559470, "active_inputs": 310},
             "scientific_consumers_executed": 0}
        ],
        "retained_remote_attempts": {
            "004-regression": "17 checks and original development gate passed; the later partial-report API compatibility case was not yet included.",
            "005-regression": "18 checks, original development gate and diff check passed; all original source and process files remain retained remotely and are projected in ATTEMPTS.tar.gz.",
            "006-regression": "19 then-current checks passed. The subsequently discovered late failure was not covered; this source is superseded, not a final qualification.",
            "006-late-failure-discovery": "Actual prior CLI false success reproduced: all 25 original checks completed, final materialized check raised, but prior report passed=true and exit=0. Full raw evidence retained.",
            "007-regression": "20 checks passed after the fail-closed wrapper and CLI fix. Identical late injection now retains caller prefix and 25 original checks while passed=false and actual CLI exit=1.",
            "007-integration-latest": "Preparation at ca51 applied the delta, then redundant staging of an already removed path failed with exit 128. No final common-tree gate ran.",
            "008-prepare-current": "Explicit authorized fetch of 0db failed with curl 56/connection reset/early EOF. No current worktree or final gate was produced; original failed logs are retained."
        },
        "no_prior_failure_relabelled_as_success": True,
        "no_repeat_model_native_or_training_execution": True,
    }
    put(evidence / "RECOVERY_SCOPE.json", encoded(recovery))
    gate_data = {}
    for label in ("consumer_regression", "development_docs", "diff_check"):
        data = json.loads((final / (label + ".process.json")).read_bytes())
        if data["returncode"] != 0:
            raise ValueError("final gate failed: " + label)
        gate_data[label] = {"returncode": data["returncode"], "wall_seconds": data["wall_seconds"],
                            "stdout_sha256": sha((final / (label + ".stdout.txt")).read_bytes()),
                            "stderr_sha256": sha((final / (label + ".stderr.txt")).read_bytes())}
    put(evidence / "GATES.json", encoded({
        "schema": "hepta.editing-migration.gates.v1",
        "candidate": candidate, "gates": gate_data,
        "regression_checks": 20, "historical_files": 552, "historical_bytes": 10559470,
        "current_producer_input_files": 310, "preserved_original_current_files": 549,
        "publication_artifacts_added_after_source_candidate_tests": True,
        "new_model_calls": 0, "new_native_calls": 0, "training_steps": 0,
        "actual_producer_invoked": False, "current_production_qualification": False}))
    put(evidence / "PROJECTION.json", encoded({
        "schema": "hepta.editing-migration.public-projection.v1",
        "scientific_result_conclusions_changed": False,
        "files": projection,
        "review_patch_excluded_from_active_publication": {
            "source": "<task-directory>/MIGRATION_v3.patch", "sha256": sha(patch), "bytes": len(patch),
            "reason": "Review/application artifact only; its removal hunk contains the historical receipt. Do not re-add it to the active evidence tree."}}))
    put(evidence / "publish_evidence.py", Path(__file__).read_bytes())
    readme = """# Historical editing evidence migration: verified candidate

The exact six-path source delta passed both real historical saved-data consumers,
20 migration checks, the original development document gate and git diff checking.
The tested parent is a575de73aea72663c56aee2ec75fd9a4c5b22c27; its staged source
candidate tree is 847fe7299cd4d617318d3fb12ecce8d4340df822. Apply only the listed
delta to the current target. Do not overlay that entire older source tree.

The original code and evidence remain in published historical commit
6f9c1d5adba582098378573a56cee66a112c15ec. The resolver reads 552 exact files
(10,559,470 bytes), restores original paths only in temporary storage, calls the
unchanged historical consumers and removes the temporary storage. The current
producer's 310 retained inputs/sources are checked separately. The final run
preserved all 549 original current files other than the retired receipt and the
two explicitly replaced facades.

The original collection consumer rechecked 61 ZIP members, source identities,
three saved 54/56/54-check runs and their raw arrays. The original native
collection consumer passed all 25 source/archive/manifest/result checks. These
are saved-evidence checks, not new native execution. Actual producer execution,
model forward calls, native calls and training steps are all absent here.

One negative case injects a changed manifest only in a fresh temporary
snapshot. The real original native verifier rejects it; the current facade
preserves the caller prefix and all partial original checks while leaving
passed=false. Missing Git source, changed current producer inputs/source,
restored active status paths, failed status, hash drift, unsafe paths and Git
replace indirection are also covered. RESULT.json contains all 20 outcomes.

The final fault injection happens only after the original native verifier has
passed all 25 checks. A failed final materialized check now resets the caller's
passed field while retaining its prefix and all original checks; the actual
facade CLI writes passed=false and exits 1. The outer wrapper also covers
closure, active input, original verifier and temporary-context exit errors,
then rethrows. The CLI independently closes its passed field on exceptions.
The real pre-fix false success is retained in PRE_FIX_FALSE_SUCCESS.json and
the complete discovery logs; it is a recorded defect, not qualification.

The resolver overwrites inherited GIT_ALLOW_PROTOCOL with an empty deny-all
allowlist, retaining GIT_NO_LAZY_FETCH=1 and GIT_TERMINAL_PROMPT=0. A local-only
file-transport control succeeds with inherited file permission and explicit
protocol.file.allow=always; the same command under the actual resolver
environment rejects with exit 128. No external URL is involved in that check.

See ARCHIVED_EVIDENCE.md in the editing directory for the current navigation,
immutable links to the original report and receipt, and exact policy reasoning.
The original scientific report and both publication manifests are unchanged.
The earlier baseline report's separate external archive was a proposed route,
not a new canonical requirement. This migration uses already-published Git
history; it does not issue a new external execution/release receipt.

SOURCE_FREEZE.json and SOURCE_UNCHANGED.json bind the five complete source/nav
files before and after the final gates. PUBLIC_FILES.json includes those files
and both executable verifiers needed to reproduce the migration. The full
historical closure, all 004/005/006/007 reports/logs and complete source snapshots are
inside ATTEMPTS.tar.gz, together with the pre-fix discovery and both failed
common-tree preparation attempts. Tar metadata and account/work-directory projections are
explicitly mapped by original and published hashes in PROJECTION.json.

RECOVERY_SCOPE.json distinguishes the earlier local preparation failures,
preserved from observed tool output, from the complete retained remote attempts.
The initial local raw files did not survive the executor reset. No missing log
or old source version is claimed to have been recovered or reconstructed.

Reproduce in an authorized clone with the pinned historical objects and NumPy:

~~~sh
python3 -B tools/hcsn/verify_editing_evidence_migration.py --output-dir /tmp/hepta-migration-new-run
python3 -B scripts/hepta-docs.py verify --profile development
~~~

Use an absent output directory. Missing historical Git objects fail explicitly;
the resolver never fetches them or substitutes current-tree material.

The source candidate passed the full development profile with legacyPaths=0
and historicalEvidenceRevalidated=false. Historical verification was performed
separately by the two real consumers. The publication artifacts were collected
after those source gates; integration on the latest target still needs its own
ordinary gate. No release, runtime, model, promotion or RSI claim is made.
"""
    put(evidence / "README.md", readme.encode())
    files = []
    for path in sorted(publication.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            if len(raw) > 512000:
                raise ValueError("public blob exceeds unchanged limit")
            if len(Path.home().as_posix()) > 1 and Path.home().as_posix().encode() in raw:
                raise ValueError("unprojected private endpoint/path")
            files.append({"path": path.relative_to(publication).as_posix(),
                          "bytes": len(raw), "sha256": sha(raw)})
    manifest_path = PREFIX + "/PUBLIC_FILES.json"
    manifest = {
        "schema": "hepta.editing-migration.public-files.v1",
        "source_candidate_tree": candidate["candidate_tree"],
        "source_candidate_parent": BASE,
        "files": files,
        "publish_paths": [x["path"] for x in files] + [manifest_path],
        "delete_paths": [{"path": RETIRED, "preserved_commit": HISTORICAL,
                          "original_bytes": 732,
                          "original_sha256": "341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99"}],
        "manifest_self": {"path": manifest_path, "reason": "No self-referential hash"},
        "maximum_blob_bytes": 512000,
        "largest_other_blob_bytes": max(x["bytes"] for x in files),
        "do_not_overlay_entire_candidate_tree": True,
        "exclude_private_task_artifacts_and_review_patch": True,
    }
    put(publication / manifest_path, encoded(manifest))
    handoff = {"MIGRATION.patch": patch}
    for path in sorted(publication.rglob("*")):
        if path.is_file():
            handoff["overlay/" + path.relative_to(publication).as_posix()] = path.read_bytes()
    raw = archive_bytes(handoff)
    put(task / "HANDOFF_v3.tar.gz", raw)
    summary = {"handoff_bytes": len(raw), "handoff_sha256": sha(raw),
               "patch_bytes": len(patch), "patch_sha256": sha(patch),
               "public_paths": len(manifest["publish_paths"]),
               "public_manifest_sha256": sha((publication / manifest_path).read_bytes()),
               "largest_public_blob_bytes": max(x["bytes"] for x in files)}
    put(task / "HANDOFF_v3.json", encoded(summary))
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
