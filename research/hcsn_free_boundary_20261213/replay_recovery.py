"""Check or prepare isolated R19 historical inputs; never run campaigns."""

import argparse
import gzip
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time


HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "replay_sources_manifest.json"
DEPENDENCY_PIN = "b25601c9bae257ffb651c8f9354fc380d8333f38"
SOURCE_PIN = "e76b324a27d8fdb4a3aeddbf2794123c860c48d5"
MAX_BYTES = 32 * 1024 * 1024


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def relative(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError("Unsafe relative path: " + name)
    return Path(*path.parts)


def read_file(root, name):
    path = root / relative(name)
    cursor = path
    while cursor != root:
        if cursor.is_symlink():
            raise ValueError("Symlink source rejected: " + name)
        cursor = cursor.parent
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Missing, non-file or oversized input: " + name)
    return path.read_bytes()


def matches(raw, spec):
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    return (len(raw) == spec["size"] and sha256(raw) == spec["sha256"]
            and ("git_blob" not in spec or blob == spec["git_blob"]))


def gunzip(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        result = stream.read(MAX_BYTES + 1)
    if len(result) > MAX_BYTES:
        raise ValueError("Decoded object exceeds the preparation size limit")
    return result


def load_inputs(repository):
    manifest = json.loads(MANIFEST.read_bytes())
    if (manifest["schema"] != "hcsn-r19-isolated-recovery-v1"
            or manifest["dependency_commit"] != DEPENDENCY_PIN
            or manifest["component_source_commit"] != SOURCE_PIN
            or len(manifest["dependencies"]) != 18):
        raise ValueError("Unexpected fixed source manifest")
    pack = manifest["dependency_objects"]
    encoded = read_file(HERE, pack["path"])
    if not matches(encoded, pack) or pack["encoding"] != "utf-8-json-strings":
        raise ValueError("Offline dependency cache identity mismatch")
    objects = json.loads(encoded)
    if set(objects) != {x["git_blob"] for x in manifest["dependencies"]}:
        raise ValueError("Unexpected dependency object set")
    dependencies = {}
    for spec in manifest["dependencies"]:
        relative(spec["path"])
        raw = objects[spec["git_blob"]].encode("utf-8")
        if not matches(raw, spec) or spec["path"] in dependencies:
            raise ValueError("Dependency identity mismatch: " + spec["path"])
        dependencies[spec["path"]] = raw
    sources = {}
    for spec in manifest["component_files"]:
        raw = read_file(repository, spec["path"])
        if not matches(raw, spec) or spec["path"] in sources:
            raise ValueError("Pinned component source mismatch: " + spec["path"])
        sources[spec["path"]] = raw
    roots = manifest["component_roots"]
    unknown = json.loads(sources[roots["unknown"] + "/DEPENDENCY_IDENTITIES.json"])
    continuous = json.loads(sources[roots["continuous"] + "/INPUT_IDENTITIES.json"])
    native = json.loads(sources[roots["native"] + "/BASELINE_INPUTS.json"])
    if {unknown["baseline_commit"], continuous["commit"], native["commit"]} != {DEPENDENCY_PIN}:
        raise ValueError("Historical dependency source pins disagree")
    legacy = {"experiments/hcsn_unknown_generator_r18_20261101/" + name: item["git_blob_sha"]
              for name, item in unknown["exact_dependencies"].items()}
    legacy.update({item["path"]: item["git_blob"] for item in continuous["files"]})
    legacy.update({item["path"]: item["sha"] for item in native["files"]})
    if legacy != {item["path"]: item["git_blob"] for item in manifest["dependencies"]}:
        raise ValueError("Cache identities disagree with the three historical input lists")
    return manifest, dependencies, sources


def archived_files(manifest, sources):
    root = manifest["component_roots"]["unknown"]
    transport = json.loads(sources[root + "/EVIDENCE_TRANSPORT.json"])
    parts = []
    for spec in transport["parts"]:
        raw = sources[root + "/" + relative(spec["path"]).as_posix()]
        if not matches(raw, spec):
            raise ValueError("Evidence part mismatch: " + spec["path"])
        parts.append(raw)
    compressed = b"".join(parts)
    raw_tar = gunzip(compressed)
    archive = transport["archive"]
    if (len(compressed) != archive["gzip_bytes"] or sha256(compressed) != archive["gzip_sha256"]
            or len(raw_tar) != archive["tar_bytes"] or sha256(raw_tar) != archive["tar_sha256"]):
        raise ValueError("Evidence archive identity mismatch")
    objects = {}
    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as stream:
        for member in stream:
            relative(member.name)
            if not member.isfile() or member.name in objects:
                raise ValueError("Unexpected evidence tar member")
            objects[member.name] = stream.extractfile(member).read()
    expected = {"objects/" + x["sha256"] for x in transport["files"]}
    if set(objects) != expected:
        raise ValueError("Unexpected evidence object set")
    files = {}
    for spec in transport["files"]:
        path = root + "/" + relative(spec["path"]).as_posix()
        raw = objects["objects/" + spec["sha256"]]
        if not matches(raw, spec) or path in files:
            raise ValueError("Logical evidence identity mismatch: " + path)
        files[path] = raw
    return files, dict(parts=len(parts), objects=len(objects), logical_files=len(files),
                       gzip_sha256=sha256(compressed), tar_sha256=sha256(raw_tar), complete=True)


def inspect(root, manifest, evidence):
    states = {}
    for spec in manifest["dependencies"]:
        try:
            states[spec["path"]] = "EXACT" if matches(read_file(root, spec["path"]), spec) else "MISMATCH"
        except ValueError:
            states[spec["path"]] = "MISSING_OR_NONREGULAR"
    resident = 0
    for name, expected in evidence.items():
        try:
            resident += read_file(root, name) == expected
        except ValueError:
            pass
    bindings = {}
    for component, freeze_names in [("unknown", ["SOURCE_FREEZE.json", "POSTCALIBRATION_FREEZE.json"]),
                                    ("continuous", ["SOURCE_FREEZE.json", "FOLLOWUP_SOURCE_FREEZE.json"])]:
        base = root / manifest["component_roots"][component]
        for name in freeze_names:
            try:
                freeze = json.loads((base / name).read_bytes())["files"]
                pairs = freeze.items() if isinstance(freeze, dict) else ((x["path"], x["sha256"]) for x in freeze)
                valid = True
                for path, expected in pairs:
                    normalized = (base / path).resolve().relative_to(root).as_posix()
                    valid &= sha256(read_file(root, normalized)) == expected
                bindings[component + "/" + name] = valid
            except (ValueError, OSError):
                bindings[component + "/" + name] = False
    unknown = manifest["component_roots"]["unknown"]
    for freeze, publication in [("SOURCE_FREEZE.json", "SOURCE_PUBLICATION.json"),
                                ("POSTCALIBRATION_FREEZE.json", "CALIBRATION_PUBLICATION.json")]:
        receipt = json.loads(read_file(root, unknown + "/" + publication))
        bindings["unknown/" + publication] = (receipt.get("readback_verified") is True
            and receipt["freeze_sha256"] == sha256(read_file(root, unknown + "/" + freeze)))
    native = manifest["component_roots"]["native"]
    recorded = json.loads(read_file(root, native + "/confirmation01/SUMMARY.json"))
    bindings["native/confirmation_source"] = all(
        sha256(read_file(root, native + "/" + name)) == expected
        for name, expected in recorded["source_sha256"].items())
    continuous = manifest["component_roots"]["continuous"]
    negative = {name: json.loads(read_file(root, continuous + "/" + name))["passed"]
                for name in ["CONFIRMATION.json", "FOLLOWUP_RESULTS.json"]}
    ready = {}
    for component in manifest["component_roots"]:
        inputs = all(states[x["path"]] == "EXACT" for x in manifest["dependencies"] if x["component"] == component)
        frozen = all(value for key, value in bindings.items() if key.startswith(component + "/"))
        ready[component] = inputs and frozen and (component != "unknown" or resident == len(evidence))
    return dict(dependency_states=states, exact_dependencies=sum(x == "EXACT" for x in states.values()),
                resident_evidence_files=resident, frozen_bindings=bindings, source_and_evidence_ready=ready,
                historical_continuous_passed=negative)


def compiler_status(manifest):
    spec = manifest["native_compiler"]
    path = Path(spec["path"])
    result = dict(path=spec["path"], required_version=spec["version_prefix"], adaptation="NOT_ATTEMPTED",
                  status="BLOCKED", reason="Historical compiler path is missing")
    if path.is_file():
        process = subprocess.run([str(path), "--version"], capture_output=True, text=True, timeout=10)
        version = process.stdout.strip()
        result.update(version=version, exit_code=process.returncode, binary_sha256=sha256(path.read_bytes()))
        if process.returncode == 0 and version.split()[:2] == spec["version_prefix"].split():
            result.update(status="READY", reason=None)
        else:
            result["reason"] = "Historical compiler version did not match"
    return result


def cli_checks(root):
    modules = ["experiments.hcsn_unknown_generator_r19_20261101.campaign",
               "tools.hcsn.continuous_task_r19_20261101.audit",
               "tools.hcsn.continuous_task_r19_20261101.followup",
               "tools.hcsn.native_kernel_r19_20261101.verify"]
    imports = modules + ["experiments.hcsn_unknown_generator_r19_20261101.audit_reference",
                         "experiments.hcsn_unknown_generator_r19_20261101.audit_statistics"]
    import_code = ("import importlib,json,sys; from pathlib import Path; root=Path(sys.argv[1]); "
                   "sys.path.insert(0,str(root)); mods=[importlib.import_module(x) for x in sys.argv[2:]]; "
                   "assert all(Path(m.__file__).resolve().is_relative_to(root) for m in mods); "
                   "print(json.dumps({'imported':len(mods),'origins_in_isolated_root':True}))")
    help_code = ("import runpy,sys; root,module=sys.argv[1:3]; sys.path.insert(0,root); "
                 "sys.argv=[module,'--help']; runpy.run_module(module,run_name='__main__')")
    commands = [[sys.executable, "-I", "-B", "-c", import_code, str(root), *imports]]
    commands += [[sys.executable, "-I", "-B", "-c", help_code, str(root), module] for module in modules]
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
                       OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    records = []
    for command in commands:
        start = time.monotonic()
        process = subprocess.run(command, cwd=root, env=environment, capture_output=True, text=True, timeout=20)
        records.append(dict(command=command, exit_code=process.returncode,
                            wall_seconds=time.monotonic() - start, stdout=process.stdout, stderr=process.stderr))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=HERE.parents[1])
    parser.add_argument("--destination", type=Path, help="Recover into a new, nonexistent directory outside the repository")
    parser.add_argument("--check-cli", action="store_true", help="After recovery, perform imports and four --help checks only")
    args = parser.parse_args()
    if args.check_cli and args.destination is None:
        parser.error("--check-cli requires a fresh --destination")
    report = dict(schema="hcsn-r19-recovery-preparation-v1", scientific_execution="NOT_RUN",
                  scope="Source/evidence preparation and optional import/CLI checks only",
                  component_source_commit=SOURCE_PIN, dependency_commit=DEPENDENCY_PIN,
                  recovery_hint="Provide intact pinned component files via --repository; use a fresh --destination to restore cached dependencies and evidence",
                  helper_sha256=sha256(Path(__file__).read_bytes()), manifest_sha256=sha256(MANIFEST.read_bytes()))
    try:
        repository = args.repository.resolve(strict=True)
        destination = None
        if args.destination is not None:
            if args.destination.exists() or args.destination.is_symlink():
                raise ValueError("Destination must not already exist; no files were overwritten")
            destination = args.destination.resolve()
            if destination.is_relative_to(repository) or not destination.parent.is_dir():
                raise ValueError("Destination must have an existing parent and be outside the source repository")
        manifest, dependencies, sources = load_inputs(repository)
        evidence, archive = archived_files(manifest, sources)
        packages = {}
        for name in ["numpy", "scipy"]:
            try:
                packages[name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                packages[name] = "MISSING"
        report.update(verified_component_files=len(sources), verified_cached_dependencies=len(dependencies),
                      archive=archive, before=inspect(repository, manifest, evidence), compiler=compiler_status(manifest),
                      python=sys.version.split()[0], packages=packages)
        if destination is None:
            ready = all(report["before"]["source_and_evidence_ready"].values()) and report["compiler"]["status"] == "READY"
            report.update(mode="CHECK_ONLY", status="READY" if ready else "RECOVERY_OR_COMPILER_REQUIRED", writes=0)
            code = 0 if ready else 2
        else:
            writes = dict(sources)
            for change in manifest["native_byte_restorations"]:
                writes[change["destination"]] = sources[change["source"]]
            for extra in [dependencies, evidence]:
                if set(writes) & set(extra):
                    raise ValueError("Unexpected overlapping restoration paths")
                writes.update(extra)
            destination.mkdir(mode=0o700)
            for name, raw in writes.items():
                target = destination / relative(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(raw)
            after = inspect(destination, manifest, evidence)
            if not all(after["source_and_evidence_ready"].values()):
                raise ValueError("Isolated source/evidence verification failed; partial destination retained")
            checks = cli_checks(destination) if args.check_cli else []
            report.update(mode="RECOVERY", destination=str(destination), written_input_files=len(writes),
                          writes=len(writes) + 1, after=after,
                          native_byte_restorations=manifest["native_byte_restorations"], cli_checks=checks,
                          cli_status="PASSED" if checks and all(x["exit_code"] == 0 for x in checks) else ("BLOCKED" if checks else "NOT_RUN"),
                          status="PREPARED_WITH_COMPILER_BLOCKER" if report["compiler"]["status"] != "READY" else "PREPARED")
            code = 2 if report["cli_status"] == "BLOCKED" else 0
            with (destination / "RECOVERY_PREPARATION.json").open("x") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
    except (OSError, ValueError, KeyError, tarfile.TarError, subprocess.SubprocessError) as error:
        report.update(status="BLOCKED", error=str(error), scientific_execution="NOT_RUN")
        code = 2
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
