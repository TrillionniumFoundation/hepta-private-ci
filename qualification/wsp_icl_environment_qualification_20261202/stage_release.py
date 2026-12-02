"""Create an isolated reviewed release; do not import it or contact a provider."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, maximum=1048576):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
                and before.st_nlink == 1 and before.st_size <= maximum, "regular owned bounded source")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(fd)
        require(len(raw) == before.st_size and (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "stable original source")
        return raw
    finally:
        os.close(fd)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def create(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(read(path) == raw, "created source disk words")
    return pin(raw)


def main(args):
    os.umask(0o077)
    inputs_raw = read(Path(args.inputs), 65536)
    require(sha(inputs_raw) == args.inputs_sha256, "caller-bound staging inputs")
    inputs = json.loads(inputs_raw)
    require(inputs["schema"] == "hepta.kaggle.canonical-recovery.stage-inputs.v1", "stage schema")
    old = Path(args.base_release)
    original_launcher = Path(args.base_launcher)
    output = Path(args.output)
    require(old.is_absolute() and output.is_absolute() and not old.is_symlink()
            and output.is_dir() and not output.is_symlink(), "explicit stage roots")
    original = {}
    for name, expected in inputs["base_files"].items():
        require(Path(name).name == name and name.endswith(".py"), "fixed source basenames")
        raw = read(old / name)
        require(pin(raw) == expected, "actual deployed source pin " + name)
        original[name] = raw
    require({p.name for p in old.glob("*.py")} == set(original), "all deployed Python sources inventoried")
    old_manifest_raw = read(old / "RELEASE_MANIFEST.json")
    require(pin(old_manifest_raw) == inputs["base_manifest"], "original manifest bytes")
    old_manifest = json.loads(old_manifest_raw)
    manifest_mismatches = sorted(name for name, raw in original.items()
                                 if old_manifest.get("files", {}).get(name) != sha(raw))
    require(manifest_mismatches == inputs["known_original_manifest_mismatches"], "disclosed manifest discrepancy only")
    launcher_raw = read(original_launcher)
    require(pin(launcher_raw) == inputs["base_launcher"], "unchanged official account/auth launcher")
    candidate = read(Path(args.candidate))
    require(pin(candidate) == inputs["candidate_adapter"], "reviewed candidate adapter")
    release = output / "release"
    release.mkdir(mode=0o700)
    new_files = {}
    for name, raw in original.items():
        new_files[name] = create(release / name, candidate if name == "kaggle_create_only.py" else raw)
    old_expression = "'batch':BASE/'releases/batch-0.1.14-reservation-retirement-6462'"
    new_expression = "'batch':Path(" + repr(str(release)) + ")"
    launcher = launcher_raw.decode("utf-8")
    require(launcher.count(old_expression) == 1, "one fixed release locator")
    updated_launcher = launcher.replace(old_expression, new_expression, 1).encode()
    launcher_pin = create(output / "account_launcher.py", updated_launcher)
    diff = "".join(difflib.unified_diff(launcher.splitlines(True), updated_launcher.decode().splitlines(True),
                                       fromfile="original-official-account-launcher", tofile="isolated-reviewed-account-launcher"))
    create(output / "LAUNCHER.diff", diff.encode())
    create(output / "ORIGINAL_RELEASE_MANIFEST.json", old_manifest_raw)
    manifest = {"schema": "hepta-kaggle-release-source-manifest-v1",
        "base_manifest_sha256": sha(old_manifest_raw), "base_actual_files": inputs["base_files"],
        "known_original_manifest_mismatches": manifest_mismatches, "launcher_sha256": launcher_pin["sha256"],
        "files": {name: entry["sha256"] for name, entry in new_files.items()},
        "existing_installed_release_or_wrapper_changed": False,
        "account_config_auth_permissions_credentials_changed": False}
    new_manifest_raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    new_manifest_pin = create(release / "RELEASE_MANIFEST.json", new_manifest_raw)
    for name, raw in original.items():
        require(read(old / name) == raw, "old deployment source remains unchanged")
    require(read(original_launcher) == launcher_raw and read(old / "RELEASE_MANIFEST.json") == old_manifest_raw,
            "old account launcher and manifest unchanged")
    report = {"schema": "hepta.kaggle.canonical-recovery.staged-release.v1", "status": "SOURCE_READY",
        "inputs": pin(inputs_raw), "release": str(release), "files": new_files,
        "launcher": {"path": str(output / "account_launcher.py"), **launcher_pin},
        "release_manifest": new_manifest_pin, "old_manifest_mismatches_preserved": manifest_mismatches,
        "provider_operations": 0, "scientific_submissions": 0, "new_model_calls": 0,
        "account_or_permission_changes": 0, "existing_deployment_writes": 0}
    create(output / "STAGE_RESULT.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-release", required=True)
    parser.add_argument("--base-launcher", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--inputs-sha256", required=True)
    main(parser.parse_args())
