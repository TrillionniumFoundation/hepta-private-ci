"""Package virtual-budget evidence and its 451-dependency offline replay."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

FREEZE = "fa4c1a29743487ad4908821be8b48a3cea193c8a852b6abfd7f8baca46dcdb5e"
FORMAL = "f0aa8bf643d88028d1dfd654b58798f160abecb8930b0463ea888bb477cb4f60"
COMMIT = "0a19089fd8ebf2ff5172dada75c852d9289a77e4"
STAGES = {
    "qualification": "560b1ac5dc8cdf53f42aad9e5866fda5808d2334a0992f544919e935bc5b453e",
    "law_export": "b4877ce6d3a3d25fe3c2d29c00ed7143c560a60d3fbab7593bd8b48bd523f0d2",
    "law_scores": "bb338e80b92bff3c4412c06b796e0f0c8080016a41ca27a138a383c74b02a741",
    "path_export": "3a5c90e0928827baddf849f9f37b3aeadbd4301f6fdb1688a4633a30e1482717",
    "path_scores": "d2d62e9ba47fbbb560f5e0dcdbeb8b2e957859c04782ae2289c472ba46a6b33c",
    "analysis": "d1ae49faee95a29184e614fe3c78bcb697a21ef7c89e2ac3a0c39b65399d2b19",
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
source = base / "source/low_cost_control_20261220/virtual_budget_20261221"
mapping = read(base / "ASSET_MAPPING.json")
targets = {"assets/bundle/data/train.npz", "assets/bundle/data/validation_targets.npz",
           "baseline/prepared/train_targets.npz", "baseline/prepared/validation_targets.npz"}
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
          "--pre-training", str(base / "inputs/pre/training"), "--baseline", str(base / "inputs/baseline")]
qualified = ["--qualification", str(output / "qualification/report.json")]
exported = ["--export", str(output / "law_export")]
scores = ["--scores", str(output / "law_scores")]
commands = [
    ("qualification", False, ["qualify_virtual.py", *common, "--output", str(output / "qualification")]),
    ("law_export", False, ["laws_virtual.py", "export", *common, *qualified, "--output", str(output / "law_export")]),
    ("law_scores", True, ["laws_virtual.py", "score", *common, *exported, "--output", str(output / "law_scores")]),
    ("path_export", False, ["paths_virtual.py", "export", *common, *exported, *qualified,
                            "--output", str(output / "path_export")]),
    ("path_scores", True, ["paths_virtual.py", "score", *common, *scores,
                           "--paths", str(output / "path_export"), "--output", str(output / "path_scores")]),
    ("analysis", False, ["analyze_virtual.py", *common, *scores, "--paths", str(output / "path_scores"),
                         "--output", str(output / "analysis")]),
]
outcomes, code, failure = [], 1, None
try:
    dependencies = verify_package()
    runtime = dict(python=platform.python_version(), numpy=importlib.metadata.version("numpy"),
                   system=platform.system(), machine=platform.machine())
    write(logs / "ADMISSION.json", dict(dependencies_sha256=dependencies, runtime=runtime,
        package_checks_hash_target_bytes=True, package_checks_decode_target_arrays=False,
        per_stage_scope="451 complete identities for scoring; 447 otherwise",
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
    write(logs / "RUN_RESULT.json", dict(passed=code == 0 and len(outcomes) == 6,
        outcomes=outcomes, failure=failure, exit_code=code, training_updates=0, new_samples=0))
raise SystemExit(code)
'''


def main(args):
    root, repo, package, audit = args.root.resolve(), args.repo.resolve(), args.package.resolve(), args.audit.resolve()
    source = repo / "research/ndu_completion_20261219/low_cost_control_20261220/virtual_budget_20261221"
    public, original = source.parent / "virtual_budget_results_20261221", root / "virtual_budget_run"
    retained = dict(original=original, source_execution=root / "virtual_budget_source_review_20261221",
        source_review=root / "control_contracts_independent_review_20261221/virtual_budget",
        driver_review=root / "control_contracts_independent_review_20261221/virtual_budget_driver",
        plot_execution=root / "virtual_budget_plot_20261221", independent_audit=audit)
    if any(not directory.is_dir() for directory in retained.values()):
        raise FileNotFoundError("Complete raw run, both source reviews, plot history and result audit are required")
    protected = [repo, root / "active_budget_run", *retained.values()]
    if any(package == path or path in package.parents or package in path.parents for path in protected):
        raise ValueError("Package must be a fresh directory outside source/evidence trees")
    destinations = [args.archive.resolve(), args.replay_archive.resolve()]
    if len(set(destinations)) != 2 or any(path.exists() or package == path or package in path.parents for path in destinations):
        raise ValueError("Two distinct new archive paths outside the package are required")
    pins = {source / "SOURCE_FREEZE.json": FREEZE, original / "execution/FORMAL_RESULT.json": FORMAL,
            audit / "MANIFEST.json": args.audit_manifest_sha256}
    if any(sha(path) != expected for path, expected in pins.items()):
        raise ValueError("Wrong completed source/run/audit identity")
    audit_meta, audit_report = read(audit / "MANIFEST.json"), read(audit / "AUDIT.json")
    if (audit_report["passed"] is not True or audit_meta["models_rerun"] is not False
            or audit_meta["targets_rescored"] is not False
            or audit_report["inference_executed"] is not False or audit_report["target_scoring_executed"] is not False
            or audit_meta.get("source_freeze_sha256", FREEZE) != FREEZE
            or read(original / "execution/FORMAL_RESULT.json")["passed"] is not True):
        raise ValueError("A passing independent audit and complete formal run are required")
    for name, expected in audit_meta["files"].items():
        path = audit / name
        if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
            raise ValueError("Changed independent audit artifact: " + name)
    for stage, digest in STAGES.items():
        directory = original / stage
        if sha(directory / "manifest.json") != digest:
            raise ValueError("Changed formal stage manifest")
        data = read(directory / "manifest.json")
        if (data["source_freeze_sha256"] != FREEZE
                or {p.name for p in directory.iterdir() if p.is_file()} != set(data["files"]) | {"manifest.json"}):
            raise ValueError("Wrong formal stage identity/membership")
        for name, expected in data["files"].items():
            if Path(name).name != name or sha(directory / name) != expected:
                raise ValueError("Changed completed formal artifact")
    frozen = read(source / "SOURCE_FREEZE.json")["identity"]
    groups = {group: sum(name.startswith(group + "/") for name in frozen)
              for group in ("sources", "active_sources", "parents", "assets", "baseline")}
    if groups != dict(sources=10, active_sources=12, parents=9, assets=34, baseline=386) or len(frozen) != 451:
        raise ValueError("Wrong declared dependency closure")
    mapping, inputs = {}, {}
    for logical, digest in frozen.items():
        group, name = logical.split("/", 1)
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe frozen relative path")
        if group in ("sources", "active_sources", "parents"):
            leaf = {"sources": "virtual_budget_20261221", "active_sources": "active_budget_20261220", "parents": ""}[group]
            path = source.parent / leaf / name
            relative = Path("source/low_cost_control_20261220") / leaf / name
        elif group == "baseline":
            path, relative = root / "active_budget_run" / name, Path("inputs/baseline") / name
        else:
            family, suffix = name.split("/", 1)
            if family == "bundle":
                path = root / "prior_digits/hepta-ndu-joint-20261220" / suffix
                relative = Path("inputs/bundle") / suffix
            else:
                directory = root / {"raw": "low_cost_run", "pre": "preconditioned_run"}[family]
                suffix = "validation/selection.json" if suffix == "validation_selection.json" else "training/" + suffix
                path, relative = directory / suffix, Path("inputs") / family / suffix
        if sha(path) != digest:
            raise ValueError("Changed frozen source/model/baseline: " + logical)
        mapping[logical] = dict(path=relative.as_posix(), sha256=digest)
        inputs[relative.as_posix()] = path
    snapshots = {name: inventory(directory) for name, directory in retained.items()}
    excluded = {"ARCHIVES.json", "ARCHIVE_VERIFICATION.json", "PUBLISH_MANIFEST.json"}
    publication = {name: item for name, item in inventory(public).items() if name not in excluded}
    package.mkdir(parents=True, exist_ok=False)
    replay = package / "reproduce"
    for name, path in inputs.items():
        target = replay / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    shutil.copyfile(source / "SOURCE_FREEZE.json", replay / "source/low_cost_control_20261220/virtual_budget_20261221/SOURCE_FREEZE.json")
    for entry in mapping.values():
        if sha(replay / entry["path"]) != entry["sha256"]:
            raise ValueError("Copied dependency differs")
    write(replay / "ASSET_MAPPING.json", mapping)
    (replay / "RUN.py").write_text(REPLAY)
    (replay / "requirements.txt").write_text("numpy==2.3.5\n")
    write(replay / "RUNTIME.json", dict(python="3.12.16", numpy="2.3.5", system="Linux", machine="x86_64",
        source_commit=COMMIT, source_freeze_sha256=FREEZE, model_updates=0, new_samples=0,
        baseline_is_saved_data_not_rerun=True, archive_build_runs_models=False))
    (replay / "README.md").write_text(
        "# Virtual-budget offline replay\n\n"
        "Recorded supported runtime: Python 3.12.16, NumPy 2.3.5, Linux x86_64. Stdlib and NumPy only. "
        "RUN.py does not install packages, download data, train parameters or call an external service.\n\n"
        "From any cwd, run `python /absolute/capsule/RUN.py --output /absolute/new/output`. "
        "The output must be new and outside this immutable capsule. Six stages run serially: two-input "
        "qualification, exact-law export, law score, actual-path export, path score, analysis. "
        "The first error stops; each completed process preserves stdout/stderr, exit, time and role-scoped "
        "before/after identities. Qualifier failure also keeps its original partial trace/report.\n\n"
        "The full 451-entry closure is included: ten new source/docs, twelve old active sources including "
        "their freeze, nine parents, thirty-four original assets, and 386 saved baseline stage files. "
        "The seven old baseline stages are read as immutable saved data; there is no full old-model rerun. "
        "The published qualifier still runs its prescribed two-input old-18k reference comparisons. "
        "No static path is regenerated or rescored. Original manifests remain unchanged.\n\n"
        "Initial/final capsule verification hashes all target-bearing bytes without decoding arrays. "
        "Per-stage checks cover 451 identities for scoring and 447 otherwise: four raw-target-bearing "
        "bundle/prepared files are skipped in qualifier/export/analysis roles. Already saved target-derived "
        "scores may be hashed for provenance. Targets never enter actor decisions. The complete archive "
        "contains the true identity-freeze and execution logs, without rewriting scope.\n\n"
        "Only previously used train/validation data is included. Replaying is not a new sample or an "
        "independent generalization test. Counts refer to exact laws or actual paths separately. "
        "Linear MAC excludes non-Linear dispatch, activations, RNG, IO and validation; no latency claim "
        "is implied. Absolute directories, time and host metadata can differ on replay. "
        "Creating this capsule does not mean it has already been executed.\n")
    write(replay / "DEPENDENCIES.json", dict(schema="hepta.virtual-budget.replay.v1", files=inventory(replay)))
    for name, directory in retained.items():
        shutil.copytree(directory, package / name, ignore=shutil.ignore_patterns("__pycache__"))
        verify(package / name, snapshots[name])
    for name in publication:
        target = package / "published_results" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(public / name, target)
    verify(package / "published_results", publication)
    write(package / "MANIFEST.json", dict(schema="hepta.virtual-budget.complete-evidence.v1",
        source_freeze_sha256=FREEZE, independent_audit_manifest_sha256=args.audit_manifest_sha256,
        models_rerun_during_archive_build=False, files=inventory(package)))
    for name, directory in retained.items():
        verify(directory, snapshots[name])
    for name, path in inputs.items():
        if sha(path) != sha(replay / name):
            raise ValueError("Original dependency changed while copying")
    full = archive_directory(package, args.archive, inventory(package))
    portable = archive_directory(replay, args.replay_archive, inventory(replay))
    for name, directory in retained.items():
        verify(directory, snapshots[name])
    if any(sha(path) != expected for path, expected in pins.items()):
        raise ValueError("Pinned evidence changed during archiving")
    for name, path in inputs.items():
        if sha(path) != sha(replay / name):
            raise ValueError("Original source/model/baseline changed during archiving")
    if {name: item for name, item in inventory(public).items() if name not in excluded} != publication:
        raise ValueError("Public source/results changed during archiving")
    write(public / "ARCHIVES.json", dict(schema="hepta.virtual-budget.archives.v1", complete=full, portable=portable,
        source_freeze_sha256=FREEZE, evidence_manifest_sha256=sha(package / "MANIFEST.json"),
        replay_dependencies_sha256=sha(replay / "DEPENDENCIES.json"), frozen_dependency_count=len(mapping),
        input_bytes_unchanged=True, models_rerun_during_archive_build=False))
    print(json.dumps(read(public / "ARCHIVES.json"), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "repo", "package", "archive", "replay-archive", "audit"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--audit-manifest-sha256", required=True)
    main(parser.parse_args())
