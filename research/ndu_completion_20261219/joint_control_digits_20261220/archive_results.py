"""Allowlisted, identity-checked result delivery; standard library only.
No training, native execution, network or upload. Producers must be finished.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

SEEDS = (1103, 2207, 3301)
ARMS = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")
SPLITS = ("validation", "test")
SOURCES = ("PROTOCOL.md", "model.py", "data.py", "train.py", "test_joint.py",
           "evaluate.py", "summarize.py", "run_evaluation.py", "hia_bridge.py",
           "hia_native_rollout.py", "adaptivity_bound.py", "archive_results.py", "REPRODUCING.md")
DATA = ("manifest.json", "train.npz", "validation_inputs.npz",
        "validation_targets.npz", "test_inputs.npz", "test_targets.npz")
EXPORTS = ("manifest.json", "evaluator.npz", "sampled_outputs.npz",
           "traces.jsonl", "stochastic.png", "greedy_actor.png")
PREFLIGHT = ("test_results.json", "preparation_summary.json", "tests.stdout.log",
             "tests.stderr.log", "prepare.stdout.log", "prepare.stderr.log")
FROZEN_SOURCE = {
    "model.py": "e970eaea1247cfa312d452145a0a2f1126be19ca5387c77161e103f3ac0f9a4d",
    "data.py": "9c949c117fd3a860b5baef521c9dd9e520acc10b5c2366d4628dcfec7b5d53db",
    "train.py": "4219b07802ac31628d2c363e88135084c5b847ed5a5a8ceb1a82823f1d2f63e1",
    "test_joint.py": "3137ccd51efa8c9a0182e51e9e3c6b9c698502449bfc1e2a6f38773986c22567",
    "PROTOCOL.md": "a5e5beac797c5300e253f7081d6eb5232af8e4c0022125f1b1d152be9dc66788",
    "evaluate.py": "97f9b793d42ef872b81a0a9547fe427b763b3104b37b191fadeb1be16a6dea4d",
    "summarize.py": "f7c69c17c60fa540d4ad0e6abbcef7753168eebbf32625b72c0941999560ee2f",
    "run_evaluation.py": "0034a67dc58ad4b67656cbf0e9e7aba045a3217924d0b266d5f08903993c4ad6",
    "hia_bridge.py": "cd332ad80f50efa1f94bfadd1cfeefba768a4a006033e5678371546ade5700fb",
}
TRAIN_SHA = "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5"
KERNEL_SHA = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"
KERNEL_SOURCE_BLOB = "e6fde1737afad12fd089a828d13aa943a7b93323"
PREFIX = "hepta-ndu-joint-20261220"
CHUNK = 1024 * 1024
EXTRA_SUFFIXES = (".py", ".hia", ".json", ".jsonl", ".npz", ".png", ".md",
                  ".txt", ".csv", ".log", ".stdout", ".stderr", ".bin",
                  ".elf", ".so", ".c", ".h")
PHASE_LOG = re.compile(r"run/logs-(export-validation|test)/[0-9]{3}\.(stdout|stderr)")
SOURCE_MANIFEST = re.compile(r"SOURCE_MANIFEST(?:_STAGE[0-9]+)?\.json")


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def safe_relative(value):
    if not isinstance(value, str) or "\\" in value:
        raise ValueError("invalid relative path")
    parts = PurePosixPath(value).parts
    if not parts or PurePosixPath(value).is_absolute():
        raise ValueError("absolute or empty archive path: " + value)
    if any(part in ("", ".", "..") or part.startswith(".") for part in parts):
        raise ValueError("hidden or escaping archive path: " + value)
    if "/".join(parts) != value or any(ord(char) < 32 for char in value):
        raise ValueError("noncanonical archive path: " + value)
    return value


def regular_path(root, relative, missing_ok=False):
    current = root
    parts = PurePosixPath(safe_relative(relative)).parts
    for index, part in enumerate(parts):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            if missing_ok:
                return None
            raise
        if stat.S_ISLNK(info.st_mode):
            raise ValueError("symlink excluded: " + relative)
        if index < len(parts) - 1 and not stat.S_ISDIR(info.st_mode):
            raise ValueError("non-directory component: " + relative)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("non-regular file excluded: " + relative)
    return current


def fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def identity(path):
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("not a regular file: " + str(path))
    digest = hashlib.sha256()
    git_blob = hashlib.sha1(("blob " + str(before.st_size) + "\0").encode("ascii"))
    size = 0
    with path.open("rb") as handle:
        if fingerprint(os.fstat(handle.fileno())) != fingerprint(before):
            raise RuntimeError("file changed while opening: " + str(path))
        while True:
            chunk = handle.read(CHUNK)
            if not chunk:
                break
            digest.update(chunk)
            git_blob.update(chunk)
            size += len(chunk)
        after = os.fstat(handle.fileno())
    if fingerprint(before) != fingerprint(after) or size != before.st_size:
        raise RuntimeError("file changed while reading: " + str(path))
    return {"bytes": size, "sha256": digest.hexdigest(),
            "git_blob_sha1": git_blob.hexdigest()}, fingerprint(before)


def byte_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": hashlib.sha1(("blob " + str(len(raw)) + "\0").encode("ascii") + raw).hexdigest()}


def read_json(root, relative):
    path = regular_path(root, relative)
    size_limit = (64 if relative == "run/hia_q16_replay.json" else 16) * CHUNK
    if path.stat().st_size > size_limit:
        raise ValueError("unexpectedly large metadata file: " + relative)
    return json.loads(path.read_bytes())


def discover_scoped_files(root):
    """Inspect names/types only in artifact trees; do not traverse symlinks."""
    found = []
    for top in ("src", "data", "kernel", "run"):
        directory = root / top
        if not directory.exists():
            continue
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("invalid scoped directory: " + top)
        stack = [directory]
        while stack:
            for child in sorted(stack.pop().iterdir()):
                relative = child.relative_to(root).as_posix()
                info = child.lstat()
                if stat.S_ISLNK(info.st_mode):
                    raise ValueError("symlink under artifact scope: " + relative)
                if stat.S_ISDIR(info.st_mode):
                    if child.name == "__pycache__" and top == "src":
                        continue
                    stack.append(child)
                elif stat.S_ISREG(info.st_mode):
                    found.append(relative)
                else:
                    raise ValueError("special file under artifact scope: " + relative)
    return sorted(found)


def default_allowlist():
    selected = {"src/" + name for name in SOURCES}
    selected.update("data/" + name for name in DATA)
    selected.update("run/preflight/" + name for name in PREFLIGHT)
    selected.update(("SOURCE_MANIFEST.json", "SOURCE_MANIFEST_STAGE4.json",
                     "kernel/native_image.elf.bin", "kernel/source.hia",
                     "run/training/manifest.json", "run/training/summary.json",
                     "run/external_evaluator.npz", "run/static_selection.json",
                     "run/summary/summary.json", "run/summary/paired_differences.npz",
                     "run/export-validation-started.json", "run/export-validation-finished.json",
                     "run/test-started.json", "run/test-finished.json", "run/native_summary.json",
                     "run/hia_q16_replay.json", "run/adaptivity_bound.json"))
    for seed in SEEDS:
        base = "run/training/seed_" + str(seed) + "/"
        selected.update(base + name for name in ("initial.npz", "warmup.npz", "warmup.jsonl", "summary.json"))
        for arm in ARMS:
            selected.update(base + arm + suffix for suffix in (".npz", ".jsonl", "_training.json"))
        for split in SPLITS:
            for arm in ARMS:
                base = "run/exports/" + split + "/" + str(seed) + "/" + arm + "/"
                selected.update(base + name for name in EXPORTS)
                base = "run/scores/" + split + "/" + str(seed) + "/" + arm + "/"
                selected.update((base + "summary.json", base + "per_input_metrics.npz"))
                base = "run/native/" + split + "/" + str(seed) + "/" + arm + "/"
                selected.update(base + name for name in (
                    "report.json", "native_outputs.npz", "native_traces.jsonl", "native_greedy_actor.png"))
    omitted = {"run/exports/" + split + "/" + str(seed) + "/" + arm + "/terminal_law.npz"
               for split in SPLITS for seed in SEEDS for arm in ARMS}
    return selected, omitted


def validate_extra(relative):
    relative = safe_relative(relative)
    if not relative.startswith(("src/", "kernel/", "run/")):
        raise ValueError("extra files must be inside src/, kernel/, or run/: " + relative)
    if not relative.endswith(EXTRA_SUFFIXES) or relative.endswith("/terminal_law.npz"):
        raise ValueError("extra-file type excluded: " + relative)
    if "__pycache__" in PurePosixPath(relative).parts:
        raise ValueError("bytecode caches are excluded")
    return relative


def rebuild_recipe(relative, record):
    _, _, split, seed, arm, _ = PurePosixPath(relative).parts
    output = "rebuilt_terminal_laws/" + split + "/" + seed + "/" + arm
    return {"omitted_path": relative, **record,
            "reason": "Large exact terminal law; retained checkpoint, inputs, evaluator and source reconstruct it.",
            "command_argv_from_archive_root": [
                "python", "src/evaluate.py", "export",
                "--checkpoint", "run/training/seed_" + seed + "/" + arm + ".npz",
                "--inputs", "data/" + split + "_inputs.npz", "--train", "data/train.npz",
                "--evaluator", "run/external_evaluator.npz", "--seed", seed, "--output-dir", output],
            "rebuilt_path": output + "/terminal_law.npz",
            "restore_rule": "Check bytes and SHA256 before copying only terminal_law.npz to omitted_path; preserve original export manifests.",
            "identity_limit": "Different CPU/software bytes are a new reproduction and must not replace an archived identity claim."}


def build_plan(root, source_commit, extra_files, allow_incomplete):
    selected, omitted_names = default_allowlist()
    selected.update(validate_extra(relative) for relative in extra_files)
    scoped = set(discover_scoped_files(root))
    selected.update(relative for relative in scoped if PHASE_LOG.fullmatch(relative))
    for path in root.iterdir():
        if SOURCE_MANIFEST.fullmatch(path.name):
            selected.add(path.name)
    if (root / "runtime_summary.json").exists():
        selected.add("runtime_summary.json")
    missing, records, snapshots = [], {}, {}
    for relative in sorted(selected | omitted_names):
        path = regular_path(root, relative, missing_ok=True)
        if path is None:
            missing.append(relative)
            continue
        records[relative], snapshots[relative] = identity(path)
    unexpected = sorted(scoped - selected - omitted_names)
    missing.sort()
    if (missing or unexpected) and not allow_incomplete:
        raise ValueError(json.dumps({"missing_required": missing, "unallowlisted_artifacts": unexpected,
            "instruction": "Supply each reviewed supplementary artifact with --extra-file. --allow-incomplete preserves an explicitly incomplete run."}, sort_keys=True))
    integrity = []
    def check(relative, digest, field="sha256"):
        if relative in records:
            if records[relative][field] != digest:
                raise ValueError("registered identity mismatch: " + relative)
            integrity.append(relative)
    for name, digest in FROZEN_SOURCE.items():
        check("src/" + name, digest)
    check("data/train.npz", TRAIN_SHA)
    check("kernel/native_image.elf.bin", KERNEL_SHA)
    check("kernel/source.hia", KERNEL_SOURCE_BLOB, "git_blob_sha1")
    if "data/manifest.json" in records:
        for name, item in read_json(root, "data/manifest.json")["files"].items():
            if name not in DATA or "/" in name:
                raise ValueError("unexpected data manifest member: " + name)
            check("data/" + name, item["sha256"])
    if "run/training/manifest.json" in records:
        manifest = read_json(root, "run/training/manifest.json")
        check("data/train.npz", manifest["train_npz_sha256"])
        for name, digest in manifest["source_sha256"].items():
            if name not in FROZEN_SOURCE:
                raise ValueError("unexpected source in training manifest")
            check("src/" + name, digest)
    for split in SPLITS:
        for seed in SEEDS:
            for arm in ARMS:
                base = "run/exports/" + split + "/" + str(seed) + "/" + arm + "/"
                if base + "manifest.json" in records:
                    manifest = read_json(root, base + "manifest.json")
                    for name, item in manifest["files"].items():
                        if name not in EXPORTS and name != "terminal_law.npz":
                            raise ValueError("unexpected export manifest member: " + name)
                        check(base + name, item["sha256"])
                        if base + name in records and records[base + name]["bytes"] != item["bytes"]:
                            raise ValueError("export byte count mismatch: " + base + name)
                    check("run/external_evaluator.npz", manifest["evaluator_sha256"])
                base = "run/native/" + split + "/" + str(seed) + "/" + arm + "/"
                if base + "report.json" in records:
                    native = read_json(root, base + "report.json")
                    for name, item in native["files"].items():
                        if name not in ("native_outputs.npz", "native_traces.jsonl", "native_greedy_actor.png"):
                            raise ValueError("unexpected native report member: " + name)
                        check(base + name, item["sha256"])
                        if base + name in records and records[base + name]["bytes"] != item["bytes"]:
                            raise ValueError("native byte count mismatch: " + base + name)
    phases = {}
    for relative in ("run/training/summary.json", "run/export-validation-finished.json",
                     "run/test-finished.json", "run/preflight/test_results.json",
                     "run/native_summary.json", "run/hia_q16_replay.json", "run/adaptivity_bound.json"):
        if relative in records:
            metadata = read_json(root, relative)
            phases[relative] = {key: metadata[key] for key in ("status", "passed", "errors", "failures") if key in metadata}
    plan = {"schema": "hepta.ndu.joint-digits.delivery.v1", "declared_source_commit": source_commit,
            "source_commit_scope": "Caller-supplied revision; offline packaging verifies file identities, not repository membership.",
            "archive_prefix": PREFIX,
            "files": {relative: records[relative] for relative in sorted(selected & set(records))},
            "omitted_terminal_laws": [rebuild_recipe(relative, records[relative])
                                     for relative in sorted(omitted_names & set(records))],
            "missing_required": missing, "unallowlisted_artifacts": unexpected,
            "coverage": "incomplete" if missing or unexpected else "complete",
            "phase_statuses_without_metric_filtering": phases,
            "registered_identity_checks": sorted(set(integrity)),
            "preservation": "All allowlisted logs and metrics are byte-for-byte, including failures and negative results.",
            "excluded_scopes": ["virtual environments", "credentials", "other projects", "src/__pycache__"],
            "extra_file_allowlist": sorted(set(extra_files)), "producers_must_be_finished": True}
    return plan, snapshots


def zip_info(relative, size):
    info = zipfile.ZipInfo(PREFIX + "/" + relative, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    info.file_size = size
    return info


def write_archive(root, destination, plan, snapshots, max_zip_bytes):
    destination.mkdir(mode=0o700, exist_ok=False)
    archive = destination / "hepta-ndu-joint-20261220.zip"
    try:
        generated = {
            "OMITTED_FILES.json": json_bytes({"schema": "hepta.ndu.joint-digits.omissions.v1",
                                              "files": plan["omitted_terminal_laws"]}),
            "README_DELIVERY.md": (
                "# Joint digits experiment delivery\n\n"
                "Read src/PROTOCOL.md and src/REPRODUCING.md for the fixed protocol and reproduction steps.\n"
                "All allowlisted results and failure logs are preserved without filtering metrics.\n"
                "ARCHIVE_MANIFEST.json records payload identities and missing/unallowlisted artifacts.\n"
                "OMITTED_FILES.json records each excluded terminal law, size/SHA/Git-blob identity and reconstruction argv.\n"
                "Run reconstruction from this extracted root into fresh rebuilt_terminal_laws/ directories.\n"
                "Check each rebuilt terminal law before restoring only the missing file to the original export directory.\n"
                "Preserve original export manifests: newly generated manifests contain new timings.\n"
                "The manifest excludes its own hash; the external DELIVERY_RECEIPT.json covers it and the complete ZIP.\n"
                "Git-blob SHA1 values identify bytes; they do not claim outputs were individually uploaded to GitHub.\n"
                "No virtual environment or credentials are included. Packaging runs no experiment commands.\n"
            ).encode("utf-8")}
        manifest = dict(plan)
        manifest["generated_files"] = {name: byte_identity(raw) for name, raw in generated.items()}
        manifest["manifest_self_hash_scope"] = "Covered by the external delivery receipt; excluded from its own inventory."
        generated["ARCHIVE_MANIFEST.json"] = json_bytes(manifest)
        expected = dict(plan["files"])
        expected.update({name: byte_identity(raw) for name, raw in generated.items()})
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as zipped:
            for relative, record in sorted(plan["files"].items()):
                path = regular_path(root, relative)
                digest, size = hashlib.sha256(), 0
                with path.open("rb") as source, zipped.open(zip_info(relative, record["bytes"]), "w", force_zip64=True) as target:
                    if fingerprint(os.fstat(source.fileno())) != snapshots[relative]:
                        raise RuntimeError("artifact changed before writing: " + relative)
                    while True:
                        chunk = source.read(CHUNK)
                        if not chunk:
                            break
                        target.write(chunk)
                        digest.update(chunk)
                        size += len(chunk)
                    if fingerprint(os.fstat(source.fileno())) != snapshots[relative]:
                        raise RuntimeError("artifact changed during writing: " + relative)
                if size != record["bytes"] or digest.hexdigest() != record["sha256"]:
                    raise RuntimeError("input identity changed: " + relative)
            for name, raw in sorted(generated.items()):
                zipped.writestr(zip_info(name, len(raw)), raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        for relative, snapshot in snapshots.items():
            if fingerprint(regular_path(root, relative).stat(follow_symlinks=False)) != snapshot:
                raise RuntimeError("artifact changed during packaging: " + relative)
        with zipfile.ZipFile(archive, "r") as zipped:
            if len(zipped.namelist()) != len(expected) or set(zipped.namelist()) != {PREFIX + "/" + name for name in expected}:
                raise RuntimeError("ZIP inventory mismatch")
            for name, record in expected.items():
                digest, size = hashlib.sha256(), 0
                with zipped.open(PREFIX + "/" + name) as handle:
                    while True:
                        chunk = handle.read(CHUNK)
                        if not chunk:
                            break
                        digest.update(chunk)
                        size += len(chunk)
                if size != record["bytes"] or digest.hexdigest() != record["sha256"]:
                    raise RuntimeError("ZIP member verification failed: " + name)
        archive_record, _ = identity(archive)
        if archive_record["bytes"] > max_zip_bytes:
            raise ValueError("ZIP exceeds delivery budget; partial output retained for an explicitly chosen delivery route.")
        for name, raw in generated.items():
            with (destination / name).open("xb") as handle:
                handle.write(raw)
        receipt = {"schema": "hepta.ndu.joint-digits.delivery-receipt.v1",
                   "created_at_utc": datetime.now(timezone.utc).isoformat(),
                   "archive": {"filename": archive.name, **archive_record},
                   "sidecars": {name: byte_identity(raw) for name, raw in generated.items()},
                   "coverage": plan["coverage"], "payload_files": len(plan["files"]),
                   "omitted_terminal_laws": len(plan["omitted_terminal_laws"]),
                   "original_payload_bytes": sum(item["bytes"] for item in plan["files"].values()),
                   "omitted_bytes": sum(item["bytes"] for item in plan["omitted_terminal_laws"]),
                   "zip_members_verified": len(expected),
                   "failure_and_negative_metrics_preserved": True, "network_or_upload_performed": False}
        with (destination / "DELIVERY_RECEIPT.json").open("xb") as handle:
            handle.write(json_bytes(receipt))
        return receipt
    except BaseException as error:
        failure = {"schema": "hepta.ndu.joint-digits.delivery-failure.v1",
                   "type": type(error).__name__, "error": str(error),
                   "partial_outputs_retained": True, "success": False}
        with (destination / "DELIVERY_INCOMPLETE.json").open("xb") as handle:
            handle.write(json_bytes(failure))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "build"))
    parser.add_argument("--work-dir", type=Path, default=Path("/tmp/hepta-ndu-joint-f6da4ddb"))
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--delivery-name", default="delivery_v1")
    parser.add_argument("--extra-file", action="append", default=[],
                        help="One exact reviewed file below src/, kernel/, or run/; no glob.")
    parser.add_argument("--allow-incomplete", action="store_true",
                        help="Preserve an explicitly failed/incomplete run; identity mismatches still fail.")
    parser.add_argument("--max-zip-bytes", type=int, default=95000000)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("--source-commit requires a full lowercase Git commit SHA")
    if not re.fullmatch(r"delivery_[A-Za-z0-9][A-Za-z0-9_-]*", args.delivery_name):
        parser.error("--delivery-name must be one new delivery_... child directory")
    if args.max_zip_bytes <= 0:
        parser.error("--max-zip-bytes must be positive")
    work = args.work_dir.absolute()
    if not work.is_dir() or work.is_symlink() or work.resolve() != work:
        parser.error("--work-dir must be a real directory without symlink components")
    plan, snapshots = build_plan(work, args.source_commit, args.extra_file, args.allow_incomplete)
    result = plan if args.mode == "plan" else write_archive(
        work, work / args.delivery_name, plan, snapshots, args.max_zip_bytes)
    print(json_bytes(result).decode("utf-8"), end="")


if __name__ == "__main__":
    main()
