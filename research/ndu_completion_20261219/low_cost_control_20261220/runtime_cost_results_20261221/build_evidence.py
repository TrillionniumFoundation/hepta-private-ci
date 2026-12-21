"""Bundle the completed cost run, audit and exact replay inputs without rerunning."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


REPLAY = '''"""Replay the fixed 48-worker benchmark in a fresh output directory."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
base = Path(__file__).resolve().parent
manifest = json.loads((base / "DEPENDENCIES.json").read_text())
def verify():
    for name, expected in manifest["files"].items():
        data = (base / name).read_bytes()
        if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise ValueError("Replay dependency changed: " + name)
verify()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
output = args.output.resolve()
if output.exists():
    raise FileExistsError(output)
source = base / "source/low_cost_control_20261220/runtime_cost_20261221"
command = [sys.executable, str(source / "benchmark.py"), "--package", str(base / "inputs/package"),
           "--cohort", str(base / "inputs/cohort"), "--reference", str(base / "inputs/reference"),
           "--output", str(output)]
code = subprocess.run(command, check=False).returncode
if code == 0:
    code = subprocess.run([sys.executable, str(source / "analyze.py"), "--run", str(output),
                           "--output", str(output / "cost_analysis")], check=False).returncode
verify()
raise SystemExit(code)
'''


def main(args):
    root, repo, package = args.root.resolve(), args.repo.resolve(), args.package.resolve()
    source = repo / "research/ndu_completion_20261219/low_cost_control_20261220/runtime_cost_20261221"
    figures = source.parent / "runtime_cost_results_20261221"
    original = root / "runtime_cost_execution_20261221"
    audit = root / "runtime_cost_independent_audit_20261221"
    if not (audit / "MANIFEST.json").is_file():
        raise FileNotFoundError("The independent audit must be retained before packaging")
    audit_manifest = json.loads((audit / "MANIFEST.json").read_text())
    if sha(audit / "MANIFEST.json") != "7cbb5b2b34674a69987e71f14d507d937d8aaa9159de5952d51c26cd5cd8cf58":
        raise ValueError("Wrong completed audit identity")
    for name, expected in audit_manifest["files"].items():
        path = audit / name
        if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
            raise ValueError("Changed audit file: " + name)
    frozen = json.loads((source / "SOURCE_FREEZE.json").read_text())
    if sha(source / "SOURCE_FREEZE.json") != "5d832fee178807fb9c1bf549581c3d83ca8dc4104bb0812fcafd70fd4f22b980":
        raise ValueError("Wrong source freeze")
    roots = dict(package=root / "external_writers_run/reproduce", cohort=root / "external_writers_run/cohort",
                 reference=root / "external_writers_run/path_export")
    inputs = {name: roots[name.split("/", 1)[0]] / name.split("/", 1)[1] for name in frozen["inputs"]}
    for name, path in inputs.items():
        if sha(path) != frozen["inputs"][name]:
            raise ValueError("Changed fixed input: " + name)
    for name, expected in frozen["sources"].items():
        if sha(source.parent / name) != expected:
            raise ValueError("Changed fixed source: " + name)
    package.mkdir(parents=True, exist_ok=False)
    reproduce = package / "reproduce"
    for name in frozen["sources"]:
        target = reproduce / "source/low_cost_control_20261220" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source.parent / name, target)
    target = reproduce / "source/low_cost_control_20261220/runtime_cost_20261221/SOURCE_FREEZE.json"
    shutil.copyfile(source / "SOURCE_FREEZE.json", target)
    for name, path in inputs.items():
        target = reproduce / "inputs" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for name, expected in frozen["sources"].items():
        copied = reproduce / "source/low_cost_control_20261220" / name
        if sha(copied) != expected:
            raise ValueError("Copied source differs: " + name)
    for name, expected in frozen["inputs"].items():
        if sha(reproduce / "inputs" / name) != expected:
            raise ValueError("Copied input differs: " + name)
    (reproduce / "RUN.py").write_text(REPLAY)
    (reproduce / "README.md").write_text(
        "# Fixed runtime-cost replay\n\nPython 3.12.16, NumPy 2.3.5, Linux x86_64. "
        "Run `python RUN.py --output /absolute/new/output` from any directory.\n\n"
        "48 serial fresh workers use only included public inputs, frozen weights and reference payloads. "
        "Each worker has a 180-second watchdog. No network, labels, scorer, training or policy selection. "
        "Wall times depend on the current host; they are not byte-reproducible measurements. "
        "The original run and its negative cost comparisons are preserved alongside this package.\n\n"
        "This is the declared dependency subset for the benchmark. Original external manifests are "
        "unchanged; their unrelated training/evaluation files are not needed or included here.\n")
    dependencies = {p.relative_to(reproduce).as_posix(): dict(bytes=p.stat().st_size, sha256=sha(p))
                    for p in sorted(reproduce.rglob("*")) if p.is_file()}
    write(reproduce / "DEPENDENCIES.json", dict(schema="hepta.ndu.runtime-cost.replay.v1", files=dependencies))
    shutil.copytree(original, package / "execution", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(audit, package / "independent_audit", ignore=shutil.ignore_patterns("__pycache__"))
    (package / "published_results").mkdir()
    for path in sorted(figures.iterdir()):
        if path.is_file() and path.name not in ("ARCHIVES.json", "ARCHIVE_VERIFICATION.json"):
            shutil.copyfile(path, package / "published_results" / path.name)
    manifest = {p.relative_to(package).as_posix(): dict(bytes=p.stat().st_size, sha256=sha(p))
                for p in sorted(package.rglob("*")) if p.is_file()}
    write(package / "MANIFEST.json", dict(schema="hepta.ndu.runtime-cost.raw-files.v1", files=manifest))
    archive = args.archive.resolve()
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists():
        raise FileExistsError(archive)
    temporary = archive.with_name(archive.name + ".partial")
    with temporary.open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:xz", preset=6) as output:
            for path in sorted(package.rglob("*")):
                if path.is_file():
                    info = tarfile.TarInfo(path.relative_to(package).as_posix())
                    info.size, info.mode, info.mtime = path.stat().st_size, 0o644, 0
                    with path.open("rb") as content:
                        output.addfile(info, content)
    expected_members = dict(manifest)
    expected_members["MANIFEST.json"] = dict(bytes=(package / "MANIFEST.json").stat().st_size,
                                           sha256=sha(package / "MANIFEST.json"))
    seen = set()
    with tarfile.open(temporary, "r:xz") as saved:
        for member in saved:
            if not member.isfile() or member.name not in expected_members or member.name in seen:
                raise ValueError("Unexpected archive member")
            data = saved.extractfile(member).read()
            if len(data) != expected_members[member.name]["bytes"] or hashlib.sha256(data).hexdigest() != expected_members[member.name]["sha256"]:
                raise ValueError("Archive member differs: " + member.name)
            seen.add(member.name)
    if seen != set(expected_members):
        raise ValueError("Archive is incomplete")
    for name, path in inputs.items():
        if sha(path) != frozen["inputs"][name]:
            raise ValueError("Input changed during archive construction")
    for name, expected in frozen["sources"].items():
        if sha(source.parent / name) != expected:
            raise ValueError("Source changed during archive construction")
    if sha(source / "SOURCE_FREEZE.json") != "5d832fee178807fb9c1bf549581c3d83ca8dc4104bb0812fcafd70fd4f22b980":
        raise ValueError("Freeze changed during archive construction")
    temporary.rename(archive)
    write(figures / "ARCHIVES.json", dict(filename=archive.name, bytes=archive.stat().st_size,
        sha256=sha(archive), member_count=len(seen), manifest_sha256=sha(package / "MANIFEST.json"),
        replay_dependency_files=len(dependencies), all_members_verified=True, input_bytes_unchanged=True))
    print(json.dumps(json.loads((figures / "ARCHIVES.json").read_text())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "repo", "package", "archive"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
