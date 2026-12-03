"""Read existing evidence and Git objects; never execute archived code or models."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile


COMMIT = "d5acca8197dd15a078d6f4a68a91ec93306b6133"
TREE = "35721f92935a3288ff776ab3eaf6bf1dffc9216a"
RUN = 46622462661
ZIP_PINS = {
    "NATIVE_ENGINEERING_ORIGINAL.zip": (
        24620, "eb4637492a3d0af075ce45c28defbbf3bec3e48f82659c68409f11029434f631",
        15472304556, "hepta-retention-engineering-46622462661-1", 14,
    ),
    "STUDY_REFUSAL_ORIGINAL.zip": (
        1023, "ed6e9372faf82f23b39fa733455d5cbce67a6a03776ac303aa73e802f73e6a2f",
        15473745808, "hepta-retention-research-46622462661-1", 2,
    ),
}
LOG_PINS = {
    "142555468397": (
        4618, "e363f4b6d194a84cc9c22d0b48d04c8cc626ae18131cf046a9128348a11401e3",
        19437, "ab1d76db1c200041dbccec061f43c887d36c5e912fbef93cd1499f18162af006",
    ),
    "142555468744": (
        4613, "9fdb227ca58748f5a7fa764d9b4afef440160777045e6b6515dcdd4a6b4fe868",
        19411, "544172339134033a025db85c2fd6e0842f859fd75526682c1057a1f529b501b9",
    ),
    "142555470349": (
        5549, "adf8fe921d0085cb1d8d6cf40c2de60a3ea2daed44d251b7e197f84fe9bc926a",
        21869, "b606b4815908176c9e1b735841427decd737ece5a59022a02bce06e9743d52e8",
    ),
    "142555470879": (
        13608, "7c5d62c446217594c9b5c5b6db327b3e2c8f5305349b512b782e2445127dfffa",
        59123, "4e4fdcee74589e6c45185a0ae5e67983f568036efa0e96b5a9a1cedf66000f84",
    ),
}
COMMANDS = [
    ("native-tests", ["just", "test", "--locked", "-p", "codex-hepta-neuron", "--retries", "0"]),
    ("release-build", ["cargo", "build", "--locked", "--release", "-p", "codex-hepta-neuron",
                       "--example", "digits_head_compare", "--example", "digits_retention",
                       "--example", "digits_weight_program"]),
    ("format-check", ["cargo", "fmt", "--package", "codex-hepta-neuron", "--", "--check"]),
    ("unmodified-source", ["git", "diff", "--exit-code"]),
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def git(repo, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), *args])


def object_bytes(repo, kind, oid):
    raw = git(repo, "cat-file", kind, oid)
    actual = hashlib.sha1(f"{kind} {len(raw)}\0".encode() + raw).hexdigest()
    require(actual == oid, f"Git {kind} object identity: {oid}")
    return raw


def read_zip(raw, count):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) == count, "ZIP member count/uniqueness")
        require(all(not p.endswith("/") for p in names), "unexpected ZIP directory member")
        members = {p: archive.read(p) for p in names}
    manifest = json.loads(members["MANIFEST.json"])
    require(set(manifest) == set(members) - {"MANIFEST.json"}, "manifest exact coverage")
    for path, record in manifest.items():
        require(record == identity(members[path]), f"manifest member: {path}")
    return members, {"members": count, "manifest_entries": len(manifest),
                     "manifest": identity(members["MANIFEST.json"])}


def run(args):
    root = Path(__file__).resolve().parent
    original_names = list(ZIP_PINS) + ["API_ARTIFACTS.json.gz"]
    original_names += [f"{j}.{suffix}" for j in LOG_PINS
                       for suffix in ("CONTAINER.json", "FULL_JOB.log.gz")]
    originals = {name: (root / name).read_bytes() for name in original_names}
    api = json.loads(gzip.decompress(originals["API_ARTIFACTS.json.gz"]))
    require(api["total_count"] == len(api["artifacts"]) == 2, "artifact API count")
    artifacts = {item["id"]: item for item in api["artifacts"]}
    require(set(artifacts) == {15472304556, 15473745808}, "artifact API identities")
    zips, zip_receipts = {}, {}
    for name, (size, digest, artifact_id, artifact_name, count) in ZIP_PINS.items():
        raw = originals[name]
        require(identity(raw) == {"bytes": size, "sha256": digest}, f"original ZIP: {name}")
        api_item = artifacts[artifact_id]
        require(api_item["size_in_bytes"] == size and api_item["digest"] == f"sha256:{digest}",
                f"artifact API bytes: {name}")
        require(api_item["name"] == artifact_name and api_item["workflow_run"]["id"] == RUN
                and api_item["workflow_run"]["head_sha"] == COMMIT, f"artifact API source: {name}")
        zips[name], receipt = read_zip(raw, count)
        zip_receipts[name] = {**identity(raw), **receipt, "artifact_id": artifact_id}

    logs, log_receipts = {}, {}
    for job, (gz_size, gz_sha, raw_size, raw_sha) in LOG_PINS.items():
        container = json.loads(originals[f"{job}.CONTAINER.json"])
        compressed = originals[f"{job}.FULL_JOB.log.gz"]
        raw = gzip.decompress(compressed)
        require(identity(compressed) == {"bytes": gz_size, "sha256": gz_sha}, f"gzip: {job}")
        require(identity(raw) == {"bytes": raw_size, "sha256": raw_sha}, f"raw log: {job}")
        require(container == {"gzip_bytes": gz_size, "gzip_sha256": gz_sha,
                "raw_bytes": raw_size, "raw_sha256": raw_sha, "job_id": int(job),
                "scope": "complete connector-decoded UTF-8 job log, lossless gzip"},
                f"log container: {job}")
        logs[job] = re.sub(r"\x1b\[[0-9;]*m", "", raw.decode("utf-8"))
        require(f"EXPECTED_SOURCE: {COMMIT}" in logs[job], f"job source guard: {job}")
        log_receipts[job] = container

    native = zips["NATIVE_ENGINEERING_ORIGINAL.zip"]
    source = json.loads(native["SOURCE.json"])
    after = json.loads(native["SOURCE_AFTER.json"])
    require(source["commit"] == COMMIT and source["tree"] == TREE, "SOURCE commit/tree")
    require(source["workflow_run"] == str(RUN) and source["workflow_attempt"] == "1", "run/attempt")
    require(source["files"] == after and len(after) == 116, "116 unchanged source files")
    require(source["mode"] == "engineering" and source["authority"] == "DENY_ALL"
            and source["archived_evidence_bytes_hashed"] is True, "source scope")
    commit = object_bytes(args.repo, "commit", COMMIT)
    require(commit.splitlines()[0] == f"tree {TREE}".encode(), "actual commit tree")
    object_bytes(args.repo, "tree", TREE)
    leaves = {}
    for entry in git(args.repo, "ls-tree", "-r", "-z", COMMIT).split(b"\0"):
        if entry:
            header, path = entry.split(b"\t", 1)
            mode, kind, oid = header.decode().split()
            leaves[path.decode()] = (mode, kind, oid)
    fixed = {"AGENTS.md", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "justfile",
             "scripts/run-nextest.py", "scripts/just-shell.py", "scripts/format.py",
             "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml"}
    expected = fixed | {p for p in leaves if p.startswith(("codex-rs/hepta-neuron/",
                       "qualification/dense-retention-20261130/"))
                       or p == ".github/workflows/hepta-native-retention-research.yml"}
    require(set(after) == expected, "complete source selection against actual Git tree")
    source_receipts = {}
    for path, expected_sha in sorted(after.items()):
        mode, kind, oid = leaves[path]
        require(kind == "blob" and mode in ("100644", "100755"), f"regular Git source: {path}")
        raw = object_bytes(args.repo, "blob", oid)
        require(sha(raw) == expected_sha, f"raw Git source bytes: {path}")
        source_receipts[path] = {**identity(raw), "git_blob": oid,
                                 "archived_source_decoded": False}

    execution = json.loads(native["EXECUTION.json"])
    require(execution["mode"] == "engineering" and execution["status"] == "engineering_completed"
            and execution["scientific_study_executed"] is False, "execution scope")
    require(len(execution["commands"]) == 4, "four commands")
    job_objects = []
    for line in logs["142555470879"].splitlines():
        payload = line.split(" ", 1)[-1]
        if payload.startswith("{"):
            value = json.loads(payload)
            if "argv" in value:
                job_objects.append(value)
    require(job_objects == execution["commands"], "full job command receipts and order")
    for command, (name, argv) in zip(execution["commands"], COMMANDS):
        require(command["name"] == name and command["argv"] == argv and command["exit_code"] == 0,
                f"original command: {name}")
        require(command == json.loads(native[f"logs/{name}.json"]), f"command sidecar: {name}")
        require(command["wall_seconds"] >= 0 and command["child_cpu_seconds"] >= 0, "cost scope")
    test_log = native["logs/native-tests.log"].decode("utf-8")
    passes = re.findall(r"^\s*PASS\s+\[[^\]]+\]\s+\(\s*(\d+)/243\)\s+(\S+)\s+(\S+)\s*$", test_log, re.M)
    require(len(passes) == 243 and {int(n) for n, _, _ in passes} == set(range(1, 244)), "PASS ordinals")
    require(len({(binary, test) for _, binary, test in passes}) == 243, "unique binary/test pairs")
    require(not re.search(r"^\s*(FAIL|SKIP|RETRY|ABORT|TIMEOUT|TRY)\b", test_log, re.M), "unexpected test status")
    summary = re.findall(r"Summary\s+\[[^\]]+\]\s+(\d+) tests run: (\d+) passed, (\d+) skipped", test_log)
    require(summary == [("243", "243", "0")], "native summary")
    controls = logs["142555470879"]
    control_command = "##[group]Run python3 qualification/dense-retention-20261130/test_lifecycle_guard.py"
    engineering_command = "##[group]Run python3 qualification/dense-retention-20261130/run_ci.py --mode engineering"
    require(controls.count(control_command) == 1 and controls.count("Ran 3 tests in ") == 1,
            "three Python controls executed")
    require(controls.index(control_command) < controls.index("Ran 3 tests in ") < controls.index(engineering_command),
            "Python controls precede engineering")
    require(re.search(r"Z OK\s*$", controls, re.M) is not None, "Python controls OK")
    require(sha(native["MANIFEST.json"]) in controls, "full job manifest binding")
    outcome = json.loads(native["OUTCOME.json"])
    require(outcome["engineering_qualified"] is True and outcome["candidate_gate_passed"] is None
            and outcome["authority"] == "DENY_ALL", "engineering outcome")
    for key in ("dataset_downloaded", "benchmark_execution_inputs_loaded", "scientific_study_executed",
                "final_decoded", "final_scored", "adoption", "reward"):
        require(outcome[key] is False, f"no study authority: {key}")
    binaries = json.loads(native["BINARIES.json"])
    require(set(binaries) == {"compare", "editor", "retained"}
            and all(re.fullmatch("[0-9a-f]{64}", v) for v in binaries.values()), "build digests")

    refusal = json.loads(zips["STUDY_REFUSAL_ORIGINAL.zip"]["REFUSAL.json"])
    require(refusal["status"] == "blocked_consumed_final" and refusal["native_commands_executed"] == 0
            and refusal["authority"] == "DENY_ALL" and refusal["candidate_gate_passed"] is None,
            "closed study refusal")
    for key in ("dataset_downloaded", "benchmark_execution_inputs_loaded", "scientific_study_executed",
                "final_decoded", "final_scored", "archived_evidence_bytes_hashed", "adoption", "reward"):
        require(refusal[key] is False, f"study stopped before work: {key}")
    study_log = logs["142555470349"]
    require("run_ci.py --mode study" in study_log and "Process completed with exit code 3." in study_log,
            "actual study exit 3")
    printed = [json.loads(line.split(" ", 1)[-1]) for line in study_log.splitlines()
               if line.split(" ", 1)[-1].startswith('{"schema": "hepta.consumed-study-refusal.v1"')]
    require(printed == [refusal], "actual stdout refusal equals archived receipt")
    router_receipts = {}
    for job, base, path in (
        ("142555468397", "6c268010bb34198b89723f32738c968ea856de3e", "hepta-native-kernel-router-research.yml"),
        ("142555468744", "3d33174a7d2d50c80b666f86000c10c3aec736f3", "hepta-native-router-research.yml"),
    ):
        text = logs[job]
        require(f"fatal: Not a valid object name {base}^{{commit}}" in text
                and "Process completed with exit code 128." in text, f"original checkout guard failure: {job}")
        require("No files were found with the provided path:" in text, f"no router output: {job}")
        groups = re.findall(r"##\[group\]Run (.*)", text)
        require(groups == ["actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd",
                           "set -euo pipefail", "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"],
                f"no native/data/model step reached: {job}")
        workflow_path = f".github/workflows/{path}"
        workflow = object_bytes(args.repo, "blob", leaves[workflow_path][2])
        require(workflow.index(f"git cat-file -e {base}".encode()) < workflow.index(b"python3 qualification/"),
                f"guard precedes study source: {job}")
        router_receipts[job] = {"exit_code": 128, "missing_base": base, "executed_step_groups": groups,
                                "workflow": {"path": workflow_path, **identity(workflow)},
                                "data_steps_reached": 0, "model_steps_reached": 0,
                                "status": "FAILED_CHECKOUT_GUARD"}
    require(all((root / name).read_bytes() == raw for name, raw in originals.items()), "originals unchanged")
    result = {
        "schema": "hepta.lifecycle-independent-readback.v1", "status": "VERIFIED_WITH_ORIGINAL_FAILURES",
        "source_commit": COMMIT, "source_tree": TREE, "workflow_run": RUN, "workflow_attempt": 1,
        "verifier": identity(Path(__file__).read_bytes()),
        "original_files": {name: identity(raw) for name, raw in originals.items()},
        "originals_unchanged": True, "zip_readbacks": zip_receipts, "full_job_logs": log_receipts,
        "selected_source_files": source_receipts, "selected_source_count": 116,
        "source_before_after_equal": True, "source_archives_raw_hash_only": True,
        "engineering": {"tests_passed": 243, "unique_binary_test_pairs": 243, "tests_skipped": 0,
                        "retries": 0, "python_controls_passed": 3, "example_builds": 3,
                        "example_executions": 0, "commands": execution["commands"],
                        "complete_wall_seconds": execution["complete_wall_seconds"],
                        "binary_digests_only": binaries, "binary_bytes_retained": False},
        "study": {"status": refusal["status"], "exit_code": 3, "receipt": refusal},
        "router_jobs": router_receipts, "scientific_study_executed": False,
        "new_native_executions": 0, "new_model_executions": 0, "admitted_tasks": 0,
        "limits": ["116 selected source files, not a full dependency or executable snapshot",
                   "BINARIES contains producer digests only; no ELF bytes independently rehashed",
                   "job logs are complete connector-decoded UTF-8 text in lossless gzip",
                   "data/model nonexecution is scoped to these archived jobs and pinned guarded source",
                   "four command CPU values are child-process scope; complete wall is enclosing scope"],
    }
    with args.output.open("x") as target:
        json.dump(result, target, indent=2, sort_keys=True, allow_nan=False)
        target.write("\n")
    print(json.dumps({"status": result["status"], "output": str(args.output),
                      "selected_source_count": 116, "native_passed": 243, "python_passed": 3,
                      "native_or_model_executed_by_reader": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("READBACK.json"))
    run(parser.parse_args())
