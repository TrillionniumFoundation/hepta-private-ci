"""Archive completed active-budget evidence and an exact dependency replay capsule."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

FREEZE = "7966f6ef71e5835d242f3ac17dee343d5a06af5b3bb3079642641326c6a0f74b"
AUDIT = "47f294c61b9c6301574c314136ac16ee13b018ea5f695eaa11a5d9e1ad859509"
FORMAL = "96ef9de24cace947bf81cd0b0f05de1f8a894317c01939e340a344eefd88967e"
PLOT = "50d5e5f0f5a95cf8fa3dc983b23956e05f8ed9b58b50969c79972f2ab6e86adc"
STAGES = {
    "prepared": "ee14259d1433081dde389bde4c10446bd742e53a6066bc96f94d50a85a86973b",
    "qualification": "3c6ed7e8038278b1cd7a684b55c178a047cf6ad12a4ae08ed911d8f9f46e4f9d",
    "law_export": "eea7123ae27092f2cce65cf2880130311a7d1c98cf7cb68974faa27bc44e98ca",
    "law_scores": "8e6964207be2b4453d3ddcc67cc4b4f5a4b19e69199de0428b8889bf678831ed",
    "path_export": "b4e94e89a3abda13137da7243d2e4927e909ba7f8846354ef26d9cfe024f76b3",
    "path_scores": "3956ce2231f5df0411ca66e5c688ed7d25245bd166ab4e1fe997ec32971d5fc5",
    "analysis": "f5b3fa91fbc00470f73a9a3d9cbe6de5920f31642266986aa128b643a95c8b74",
}


def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def inventory(directory):
    found = {}
    for path in sorted(directory.rglob("*")):
        if "__pycache__" in path.parts:
            continue
        if path.is_symlink():
            raise ValueError("Symbolic links are not archive inputs")
        if path.is_file():
            found[path.relative_to(directory).as_posix()] = dict(bytes=path.stat().st_size, sha256=sha(path))
    return found


def verify(directory, expected):
    if inventory(directory) != expected:
        raise ValueError("Input/copy inventory changed: " + directory.name)


REPLAY = '''"""Replay the frozen zero-update train/validation diagnostic from any cwd."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

base = Path(__file__).resolve().parent
def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()
def write(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\\n")
def read(path):
    return json.loads(path.read_text())
def verify_package():
    expected = read(base / "DEPENDENCIES.json")["files"]
    actual = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
    if actual != set(expected) | {"DEPENDENCIES.json"}:
        raise ValueError("Unexpected replay dependency membership")
    for name, entry in expected.items():
        path = base / name
        if path.is_symlink() or path.stat().st_size != entry["bytes"] or sha(path) != entry["sha256"]:
            raise ValueError("Replay dependency changed: " + name)
    return sha(base / "DEPENDENCIES.json")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
output = parser.parse_args().output.resolve()
if output == base or base in output.parents:
    raise ValueError("Output must be outside the immutable replay capsule")
output.mkdir(parents=True, exist_ok=False)
logs = output / "execution"
logs.mkdir()
source = base / "source/low_cost_control_20261220/active_budget_20261220"
mapping = read(base / "ASSET_MAPPING.json")
targets = {"assets/bundle/data/train.npz", "assets/bundle/data/validation_targets.npz"}
def identities(include_targets):
    observed = {}
    for logical, entry in mapping.items():
        if not include_targets and logical in targets:
            continue
        digest = sha(base / entry["path"])
        if digest != entry["sha256"]:
            raise ValueError("Frozen identity changed: " + logical)
        observed[logical] = digest
    return dict(include_targets=include_targets, identity=observed,
                skipped_targets=[] if include_targets else sorted(targets))
common = ["--bundle", str(base / "inputs/bundle"), "--raw-training", str(base / "inputs/raw/training"),
          "--pre-training", str(base / "inputs/pre/training")]
prepared = ["--prepared", str(output / "prepared")]
qualified = ["--qualification", str(output / "qualification/report.json")]
exported = ["--export", str(output / "law_export")]
scores = ["--scores", str(output / "law_scores")]
commands = [
    ("prepare", True, ["run_laws.py", "prepare", *common, "--output", str(output / "prepared")]),
    ("qualification", False, ["qualify_budget.py", *common, *prepared, "--output", str(output / "qualification")]),
    ("law_export", False, ["run_laws.py", "export", *common, *prepared, *qualified, "--output", str(output / "law_export")]),
    ("law_scores", True, ["score_laws.py", *common, *prepared, *exported, "--output", str(output / "law_scores")]),
    ("path_export", False, ["run_paths.py", "export", *common, *prepared, *exported, *scores, *qualified,
                            "--output", str(output / "path_export")]),
    ("path_scores", True, ["run_paths.py", "score", *common, *prepared, *scores,
                           "--paths", str(output / "path_export"), "--output", str(output / "path_scores")]),
    ("analysis", False, ["analyze.py", *common, *scores, "--paths", str(output / "path_scores"),
                         "--output", str(output / "analysis")]),
]
outcomes, code, failure = [], 1, None
try:
    dependencies = verify_package()
    runtime = dict(python=platform.python_version(), numpy=importlib.metadata.version("numpy"),
                   system=platform.system(), machine=platform.machine())
    write(logs / "ADMISSION.json", dict(dependencies_sha256=dependencies, runtime=runtime,
        package_checks_hash_target_bytes=True, package_checks_decode_target_arrays=False,
        per_stage_scope="54 complete identities for prepare/scoring; 52 otherwise",
        training_updates=0, new_samples=0, rerun_is_not_new_statistical_evidence=True))
    if runtime != dict(python="3.12.16", numpy="2.3.5", system="Linux", machine="x86_64"):
        raise ValueError("This capsule supports the recorded Python/NumPy and Linux x86_64 profile only")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    for name, include_targets, arguments in commands:
        write(logs / (name + ".BEFORE.json"), identities(include_targets))
        command = [sys.executable, str(source / arguments[0]), *arguments[1:]]
        begin = datetime.datetime.now(datetime.timezone.utc).isoformat()
        start = time.perf_counter()
        with (logs / (name + ".stdout.log")).open("xb") as stdout, (logs / (name + ".stderr.log")).open("xb") as stderr:
            child = subprocess.run(command, cwd=source, env=env, stdout=stdout, stderr=stderr)
        result = dict(stage=name, command=command, begin_utc=begin, exit_code=child.returncode,
            end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_seconds=time.perf_counter() - start,
            outer_audit_includes_targets=include_targets, stdout_sha256=sha(logs / (name + ".stdout.log")),
            stderr_sha256=sha(logs / (name + ".stderr.log")))
        write(logs / (name + ".result.json"), result)
        outcomes.append(result)
        print(json.dumps(result, sort_keys=True), flush=True)
        write(logs / (name + ".AFTER.json"), identities(include_targets))
        if child.returncode:
            code = child.returncode
            break
    else:
        code = 0
    if verify_package() != dependencies:
        raise ValueError("Replay dependency manifest changed during execution")
except Exception as error:
    failure, code = dict(type=type(error).__name__, message=str(error)), 1
finally:
    write(logs / "RUN_RESULT.json", dict(passed=code == 0 and len(outcomes) == 7,
        outcomes=outcomes, failure=failure, exit_code=code, training_updates=0, new_samples=0))
raise SystemExit(code)
'''


def archive_directory(directory, archive, expected):
    archive = archive.resolve()
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists():
        raise FileExistsError(archive)
    temporary = archive.with_name(archive.name + ".partial")
    with temporary.open("xb") as raw, tarfile.open(fileobj=raw, mode="w:xz", preset=6) as output:
        for name in sorted(expected):
            path = directory / name
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = path.stat().st_size, 0o644, 0
            with path.open("rb") as handle:
                output.addfile(info, handle)
    seen = set()
    with tarfile.open(temporary, "r:xz") as saved:
        for member in saved:
            if not member.isfile() or member.name in seen or member.name not in expected:
                raise ValueError("Unexpected archive member")
            with saved.extractfile(member) as content:
                digest = hashlib.file_digest(content, "sha256").hexdigest()
            if member.size != expected[member.name]["bytes"] or digest != expected[member.name]["sha256"]:
                raise ValueError("Archive member differs: " + member.name)
            seen.add(member.name)
    if seen != set(expected):
        raise ValueError("Incomplete archive")
    verify(directory, expected)
    temporary.rename(archive)
    return dict(filename=archive.name, bytes=archive.stat().st_size, sha256=sha(archive),
                member_count=len(seen), all_members_verified=True)


def main(args):
    root, repo, package = args.root.resolve(), args.repo.resolve(), args.package.resolve()
    source = repo / "research/ndu_completion_20261219/low_cost_control_20261220/active_budget_20261220"
    public = source.parent / "active_budget_results_20261221"
    original, audit = root / "active_budget_run", root / "active_budget_results_independent_audit_20261221"
    retained = dict(original=original, source_execution=root / "active_budget_source_review",
                    source_review=root / "active_budget_independent_review_20261221", independent_audit=audit)
    protected = [repo, *retained.values()]
    if any(package == directory or directory in package.parents or package in directory.parents for directory in protected):
        raise ValueError("Package must be a fresh directory outside all source/evidence trees")
    destinations = [args.archive.resolve(), args.replay_archive.resolve()]
    if len(set(destinations)) != 2 or any(path.exists() or package == path or package in path.parents for path in destinations):
        raise ValueError("Two distinct new archive paths outside the package are required")
    pins = {source / "SOURCE_FREEZE.json": FREEZE, audit / "MANIFEST.json": AUDIT,
            original / "execution/FORMAL_RESULT.json": FORMAL, public / "PLOT_VALUES.json": PLOT}
    if any(sha(path) != expected for path, expected in pins.items()):
        raise ValueError("Wrong published source/result/audit/plot identity")
    for name, expected in read(audit / "MANIFEST.json")["files"].items():
        path = audit / name
        if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
            raise ValueError("Changed independent audit file: " + name)
    audit_report, audit_manifest = read(audit / "AUDIT.json"), read(audit / "MANIFEST.json")
    if (audit_report["passed"] is not True or audit_manifest["models_rerun"] is not False
            or audit_manifest["targets_rescored"] is not False or read(original / "execution/FORMAL_RESULT.json")["passed"] is not True):
        raise ValueError("A completed passing audit and formal run are required")
    for stage, digest in STAGES.items():
        directory = original / stage
        if sha(directory / "manifest.json") != digest:
            raise ValueError("Changed stage manifest: " + stage)
        data = read(directory / "manifest.json")
        if data["source_freeze_sha256"] != FREEZE:
            raise ValueError("Wrong stage source binding")
        actual = {p.name for p in directory.iterdir() if p.is_file()}
        if actual != set(data["files"]) | {"manifest.json"}:
            raise ValueError("Unexpected stage membership")
        for name, expected in data["files"].items():
            if Path(name).name != name or sha(directory / name) != expected:
                raise ValueError("Changed stage artifact: " + name)
    frozen = read(source / "SOURCE_FREEZE.json")["identity"]
    if {key: len(value) for key, value in frozen.items()} != dict(sources=11, parents=9, assets=34):
        raise ValueError("Wrong 11 + 9 + 34 dependency closure")
    mapping, originals = {}, {}
    for group, entries in frozen.items():
        for name, digest in entries.items():
            if group in ("sources", "parents"):
                path = (source if group == "sources" else source.parent) / name
                relative = Path("source/low_cost_control_20261220") / ("active_budget_20261220" if group == "sources" else "") / name
            else:
                family, suffix = name.split("/", 1)
                if family == "bundle":
                    path = root / "prior_digits/hepta-ndu-joint-20261220" / suffix
                    relative = Path("inputs/bundle") / suffix
                else:
                    directory = root / ("low_cost_run" if family == "raw" else "preconditioned_run")
                    suffix = "validation/selection.json" if suffix == "validation_selection.json" else "training/" + suffix
                    path, relative = directory / suffix, Path("inputs") / family / suffix
            if sha(path) != digest:
                raise ValueError("Changed frozen dependency: " + group + "/" + name)
            mapping[group + "/" + name] = dict(path=relative.as_posix(), sha256=digest)
            originals[relative.as_posix()] = path
    snapshots = {name: inventory(directory) for name, directory in retained.items()}
    publication = {name: entry for name, entry in inventory(public).items()
                   if name not in ("ARCHIVES.json", "PUBLISH_MANIFEST.json")}
    package.mkdir(parents=True, exist_ok=False)
    replay = package / "reproduce"
    for name, path in originals.items():
        target = replay / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    shutil.copyfile(source / "SOURCE_FREEZE.json", replay / "source/low_cost_control_20261220/active_budget_20261220/SOURCE_FREEZE.json")
    shutil.copyfile(original / "execution/ORCHESTRATION_SCOPE.json", replay / "ORIGINAL_ORCHESTRATION_SCOPE.json")
    for entry in mapping.values():
        if sha(replay / entry["path"]) != entry["sha256"]:
            raise ValueError("Copied dependency differs")
    write(replay / "ASSET_MAPPING.json", mapping)
    (replay / "RUN.py").write_text(REPLAY)
    (replay / "requirements.txt").write_text("numpy==2.3.5\n")
    write(replay / "RUNTIME.json", dict(python="3.12.16", numpy="2.3.5", system="Linux", machine="x86_64",
        source_commit="76e990cefbccbae7636b87581c745193ec57af4f", source_freeze_sha256=FREEZE,
        training_updates=0, new_samples=0, generator_rerun_during_archive_build=False))
    (replay / "README.md").write_text(
        "# Active-budget portable replay\n\n"
        "Supported recorded profile: Python 3.12.16, NumPy 2.3.5, Linux x86_64; stdlib plus NumPy only. "
        "Install dependencies separately if needed; RUN.py never downloads or installs anything.\n\n"
        "Run `python /absolute/capsule/RUN.py --output /absolute/new/output` from any directory. "
        "The output must be new and outside this capsule. Seven stages run serially: prepare, two-input "
        "qualification, exact-law export, law score, actual-path export, path score, analysis. "
        "Every stage retains stdout/stderr, exit, wall time and before/after identity checks; first failure stops.\n\n"
        "All 11 new sources, 9 parent dependencies and 34 original assets are included without modification. "
        "Historical model.py/train.py are provenance bytes, not imported training code. This is the declared "
        "dependency closure, not the entire original training bundle. No training, new data, test or external "
        "writer evaluation occurs. Replaying reused train/validation data creates no new statistical evidence.\n\n"
        "Initial/final complete capsule checks hash target-bearing bytes but do not decode their arrays. "
        "Stage identity checks cover 54 entries for preparation/scoring and 52 otherwise. Scientific export "
        "and qualification processes receive no target arrays. ORIGINAL_ORCHESTRATION_SCOPE.json preserves "
        "the original outer driver's broader post-qualification hashing; it was not erased or rerun.\n\n"
        "MAC is the frozen micro-model Linear metric, not wall-time cost. Wall time, absolute paths and host "
        "metadata can differ on replay. Packaging this capsule is not evidence that it has been executed.\n")
    write(replay / "DEPENDENCIES.json", dict(schema="hepta.active-budget.replay.v1", files=inventory(replay)))
    for name, directory in retained.items():
        shutil.copytree(directory, package / name, ignore=shutil.ignore_patterns("__pycache__"))
        verify(package / name, snapshots[name])
    for name in publication:
        target = package / "published_results" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(public / name, target)
    verify(package / "published_results", publication)
    write(package / "MANIFEST.json", dict(schema="hepta.active-budget.complete-evidence.v1",
        source_freeze_sha256=FREEZE, independent_audit_manifest_sha256=AUDIT,
        files=inventory(package), models_rerun_during_archive_build=False))
    for name, directory in retained.items():
        verify(directory, snapshots[name])
    for relative, path in originals.items():
        if sha(path) != sha(replay / relative):
            raise ValueError("Original dependency changed during copying")
    full_inventory, replay_inventory = inventory(package), inventory(replay)
    full = archive_directory(package, args.archive, full_inventory)
    portable = archive_directory(replay, args.replay_archive, replay_inventory)
    for name, directory in retained.items():
        verify(directory, snapshots[name])
    if any(sha(path) != expected for path, expected in pins.items()):
        raise ValueError("Pinned evidence changed during archive construction")
    for relative, path in originals.items():
        if sha(path) != sha(replay / relative):
            raise ValueError("Original dependency changed during archive construction")
    final_publication = {name: entry for name, entry in inventory(public).items()
                         if name not in ("ARCHIVES.json", "PUBLISH_MANIFEST.json")}
    if final_publication != publication:
        raise ValueError("Public result source changed during archive construction")
    write(public / "ARCHIVES.json", dict(schema="hepta.active-budget.archives.v1", complete=full, portable=portable,
        source_freeze_sha256=FREEZE, evidence_manifest_sha256=sha(package / "MANIFEST.json"),
        replay_dependencies_sha256=sha(replay / "DEPENDENCIES.json"), frozen_dependency_count=len(mapping),
        original_inputs_unchanged=True, models_rerun_during_archive_build=False))
    print(json.dumps(read(public / "ARCHIVES.json"), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "repo", "package", "archive", "replay-archive"):
        parser.add_argument("--" + name, required=True, type=Path)
    main(parser.parse_args())
