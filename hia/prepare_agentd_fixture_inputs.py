"""Prepare actual, replayable Agentd qualification inputs before CI owner tests.

The immutable wheel is a distribution source, not a package-resolution request.
Every extracted runtime file must also match the existing exact-tokenizer pins.
The original qualification fixture generator and engine tests remain unchanged.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

import agentd_fixture_inputs as fixture


WHEEL = {
    "filename": "tokenizers-0.22.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    "url": "https://files.pythonhosted.org/packages/d0/c6/dc3a0db5a6766416c32c034286d7c2d406da1f498e4de04ab1b8959edd00/tokenizers-0.22.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    "bytes": 3250221,
    "sha256": "e2ef6063d7a84994129732b47e7915e8710f27f99f3a3260b8a38fc7ccd083f4",
    "metadata_source": "https://pypi.org/pypi/tokenizers/0.22.1/json",
}
GENERATOR = "test_generation_tokenizer_artifact.py"
TEMP_ENV = "HIA_VALIDATION_TMP_ROOT"
ARCHIVE = "agentd-fixture-preparation.tar.gz"
METADATA_MEMBERS = {"tokenizers-0.22.1.dist-info/" + name for name in ("METADATA", "WHEEL", "RECORD")}


def require(condition, message):
    fixture.require(condition, "preparation " + message)


def wheel_bytes(local=None):
    expected = {key: WHEEL[key] for key in ("bytes", "sha256")}
    if local is not None:
        raw, record = fixture.observe(local, expected, WHEEL["bytes"])
        return raw, record
    with urllib.request.urlopen(WHEEL["url"], timeout=60) as response:
        require(response.geturl() == WHEEL["url"], "wheel download redirected")
        raw = response.read(WHEEL["bytes"] + 1)
    require(len(raw) == WHEEL["bytes"] and hashlib.sha256(raw).hexdigest() == WHEEL["sha256"],
            "downloaded wheel pin differs")
    return raw, None


def extract_runtime(wheel, root, pins):
    require(isinstance(pins, dict) and len(pins) == 25, "current runtime pin population differs")
    expected = set(pins) | METADATA_MEMBERS
    records = {}
    with zipfile.ZipFile(wheel) as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        require(len(names) == len(set(names)) and set(names) == expected,
                "wheel member population differs")
        require(sum(member.file_size for member in members) <= 32 * 1024 * 1024,
                "wheel expanded size exceeds bound")
        for member in members:
            path = PurePosixPath(member.filename)
            mode = member.external_attr >> 16
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in member.filename
                    and path.as_posix() == member.filename and not member.is_dir()
                    and stat.S_IFMT(mode) in (0, stat.S_IFREG) and not member.flag_bits & 1,
                    "wheel member is not an ordinary independent file")
            if member.filename not in pins:
                require(member.file_size <= 1024 * 1024, "wheel metadata exceeds bound")
                continue
            pin = pins[member.filename]
            require(set(pin) == {"bytes", "sha256"} and type(pin["bytes"]) is int
                    and 0 < pin["bytes"] <= fixture.MAX_FILE and member.file_size == pin["bytes"],
                    "runtime member size differs")
            raw = archive.read(member)
            require(hashlib.sha256(raw).hexdigest() == fixture.sha(pin["sha256"]),
                    "runtime member SHA256 differs")
            records[member.filename] = fixture.copy_input(raw, root / member.filename)
    fixture.tree(root, pins)
    return records


def make_socket_base(parent, environment):
    parent = fixture.physical(parent)
    require(parent.is_dir(), "socket parent is not a directory")
    temp = fixture.physical(environment["TMPDIR"])
    require(parent.stat().st_dev == temp.stat().st_dev,
            "socket parent and actual TMPDIR are on different filesystems")
    base = Path(tempfile.mkdtemp(prefix="af-", dir=parent))
    base.chmod(0o700)
    ancestors = fixture.protected_directory(base)
    probe = fixture.prepare_socket({**environment, fixture.SOCKET_ENV: str(base)})
    # prepare_socket has removed its nested fixture paths. This empty, owned
    # probe child is not the published base; owner profiles create their own.
    Path(probe["path"]).rmdir()
    return {"path": str(base), "ancestors": ancestors, "probe": probe,
            "probe_child_removed": True, "filesystem_device": base.stat().st_dev}


def engine_report(raw):
    report = fixture.parse(raw)
    require(report.get("schema") == "hepta.generation-tokenizer-real-engine-tests.v1"
            and report.get("passed") is True and report.get("skip_count") == 0
            and report.get("production_model_binding_qualified") is False
            and report.get("invalid_payload_cases") == 2
            and isinstance(report.get("real_engine_cases"), list)
            and len(report["real_engine_cases"]) == 7 and isinstance(report.get("binding"), dict),
            "original real-engine gate is incomplete")
    return report


def verify_archive(path, entries):
    observed = set()
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            require(member.isfile() and member.name in entries and member.name not in observed,
                    "unexpected retained archive member")
            expected = entries[member.name]
            require(member.size == expected["bytes"] and member.mode == expected["mode"],
                    "retained archive size or mode differs")
            with archive.extractfile(member) as stream:
                digest = hashlib.sha256()
                length = 0
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    length += len(block)
                    digest.update(block)
            require(length == expected["bytes"] and digest.hexdigest() == expected["sha256"],
                    "retained archive bytes differ")
            observed.add(member.name)
    require(observed == set(entries), "retained archive is incomplete")


def freeze_archive(output, entries):
    path = output / ARCHIVE
    with path.open("xb") as target:
        with tarfile.open(fileobj=target, mode="w:gz", compresslevel=1) as archive:
            for name, expected in sorted(entries.items()):
                raw, actual = fixture.observe(output / name)
                require(actual == expected, "input changed before archive")
                member = tarfile.TarInfo(name)
                member.size, member.mode = actual["bytes"], actual["mode"]
                with (output / name).open("rb") as source:
                    archive.addfile(member, source)
                require(fixture.observe(output / name)[1] == expected, "input changed during archive")
        target.flush()
        os.fsync(target.fileno())
    path.chmod(0o400)
    verify_archive(path, entries)
    return fixture.observe(path)[1]


def publish_environment(path, values):
    require(set(values) == {fixture.INPUT_ENV, fixture.SHA_ENV, fixture.SOCKET_ENV, TEMP_ENV},
            "published environment fields differ")
    require(values[TEMP_ENV] == values[fixture.SOCKET_ENV]
            and all(isinstance(value, str) and value and not any(ord(c) < 32 or ord(c) == 127 for c in value)
                    for value in values.values()), "published environment values differ")
    fixture.sha(values[fixture.SHA_ENV])
    path = fixture.physical(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "GITHUB_ENV is not an independent file")
    payload = "".join(key + "=" + value + "\n" for key, value in sorted(values.items())).encode()
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        require(fixture.identity(os.fstat(descriptor)) == fixture.identity(before), "GITHUB_ENV changed before opening")
        require(os.write(descriptor, payload) == len(payload), "GITHUB_ENV append was incomplete")
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def prepare(repo, output, socket_parent, environment, python, wheel=None):
    require(sys.platform == "linux" and os.uname().machine == "x86_64", "requires the locked Linux x86_64 runtime")
    sys.dont_write_bytecode = True
    temporary = fixture.physical(environment["TMPDIR"])
    temporary_info = temporary.lstat()
    require(stat.S_ISDIR(temporary_info.st_mode) and temporary_info.st_uid == os.geteuid()
            and stat.S_IMODE(temporary_info.st_mode) == 0o700, "actual parent TMPDIR must be private mode 0700")
    repo, output = fixture.physical(repo), fixture.physical(output)
    require(output.parent.is_dir() and not output.exists(), "output must be a new directory")
    output.mkdir(mode=0o700)
    sources, retained = {}, {}

    def retain(name, raw, executable=False):
        record = fixture.copy_input(raw, output / name, executable)
        retained[name] = record
        return record

    for name in (*fixture.SCRIPTS, GENERATOR):
        raw, record = fixture.observe(repo / "scripts" / name, maximum=128 * 1024)
        sources["scripts/" + name] = record
        retain("scripts/" + name, raw)
    for name in ("agentd_fixture_inputs.py", "prepare_agentd_fixture_inputs.py"):
        raw, record = fixture.observe(repo / "hia" / name, maximum=128 * 1024)
        sources["hia/" + name] = record
        retain("preparation-source/" + name, raw)
    raw, python_original = fixture.observe(python)
    require(python_original["mode"] & 0o111, "Python is not executable")
    python_record = retain("python", raw, executable=True)
    raw, wheel_original = wheel_bytes(wheel)
    wheel_record = retain("origin/" + WHEEL["filename"], raw)
    pins = fixture.parse((output / "scripts" / fixture.SCRIPTS[2]).read_bytes())
    require(pins["schema"] == "hepta.exact-tokenizer-pins.v1", "runtime pin schema differs")
    runtime = output / "runtime"
    for name, record in extract_runtime(Path(wheel_record["path"]), runtime, pins["runtime_files"]).items():
        retained["runtime/" + name] = record
    assets = output / "assets"
    assets.mkdir(mode=0o700)
    spec = importlib.util.spec_from_file_location("hia_agentd_original_qualification_fixture",
                                                 output / "scripts" / GENERATOR)
    original_fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original_fixture)
    manifest_path, manifest, _ = original_fixture.fixture(assets)
    require(set(manifest["assets"]) == set(fixture.ASSETS), "original qualification asset population differs")
    for name in (*fixture.ASSETS, manifest_path.name):
        path = assets / name
        path.chmod(0o400)
        retained["assets/" + name] = fixture.observe(path)[1]
    command = [python_record["path"], "-I", "-S", "-B", str(output / "scripts" / GENERATOR),
               "--runtime-root", str(runtime)]
    result = subprocess.run(command, env=fixture.producer_environment(environment),
                            capture_output=True, timeout=400)
    # Preserve failed diagnostics too. A failed gate never publishes inputs.
    try:
        require(result.returncode == 0 and not result.stderr and 0 < len(result.stdout) <= 64 * 1024,
                "original real-engine tests failed")
        report = engine_report(result.stdout)
    except (ValueError, UnicodeError):
        (output / "engine-tests.stdout").write_bytes(result.stdout)
        (output / "engine-tests.stderr").write_bytes(result.stderr)
        raise
    retained["engine-tests.json"] = retain("engine-tests.json", result.stdout)
    doc = {"schema": fixture.INPUT_SCHEMA, "qualification_only": True,
           "runtime": {"python": python_record["path"], "python_sha256": python_record["sha256"],
                       "producer": str(output / "scripts" / fixture.SCRIPTS[0]),
                       "runtime_root": str(runtime), "artifact_root": str(assets), "manifest": str(manifest_path)},
           "selection": {"provider_id": manifest["provider_id"], "model": manifest["model"],
                         "revision": manifest["revision"],
                         "manifest_sha256": retained["assets/" + manifest_path.name]["sha256"],
                         "counting_profile_sha256": original_fixture.OWNER.digest(
                             original_fixture.OWNER.canonical(manifest["counting_profile"]))},
           "binding": report["binding"], "assets": manifest["assets"]}
    fixture.input_document(fixture.encoded(doc))
    retain("inspect.json", fixture.inspect(doc, environment))
    retain("python-host.json", fixture.host_facts(python_record["path"], environment))
    input_record = retain("QUALIFICATION_INPUT.json", fixture.encoded(doc))
    require(input_record["bytes"] <= 16 * 1024, "input exceeds original consumer bound")
    socket_record = make_socket_base(socket_parent, environment)
    published = {fixture.INPUT_ENV: input_record["path"], fixture.SHA_ENV: input_record["sha256"],
                 fixture.SOCKET_ENV: socket_record["path"], TEMP_ENV: socket_record["path"]}
    observed = [*sources.values(), python_original, *retained.values()]
    if wheel_original is not None:
        observed.append(wheel_original)
    for expected in observed:
        require(fixture.observe(expected["path"])[1] == expected, "physical source or prepared input changed")
    inventories = [fixture.tree(runtime, pins["runtime_files"]),
                   fixture.tree(assets, {*fixture.ASSETS, manifest_path.name}),
                   fixture.tree(output / "scripts", {*fixture.SCRIPTS, GENERATOR})]
    require(fixture.protected_directory(socket_record["path"]) == socket_record["ancestors"],
            "socket base changed during preparation")
    preparation = {"schema": "codex.hia.agentd-fixture-preparation.v1", "passed": True,
        "qualification_only": True, "production_model_binding_qualified": False,
        "wheel_selection": WHEEL, "source_root": str(repo), "sources": sources,
        "original_python": python_original, "original_wheel": wheel_original,
        "files": retained, "inventories": inventories, "environment": published,
        "original_engine_command": command, "original_engine_cases": 7,
        "original_invalid_payload_cases": 2, "skipped": 0, "actual_current_inspect": True,
        "inputs_unchanged": True, "socket": socket_record,
        "host_scope": "Python executable retained; standard library and operating system are host facts"}
    preparation_record = fixture.copy_input(fixture.encoded(preparation), output / "preparation.json")
    archived = {**retained, "preparation.json": preparation_record}
    archive = freeze_archive(output, archived)
    for expected in observed:
        require(fixture.observe(expected["path"])[1] == expected, "physical input changed before publication")
    for expected in inventories:
        require(fixture.tree(expected["path"], expected["files"]) == expected,
                "input population changed before publication")
    require(fixture.protected_directory(socket_record["path"]) == socket_record["ancestors"],
            "socket base changed before publication")
    bundle = {"schema": "codex.hia.agentd-fixture-preparation-bundle.v1", "archive": archive,
              "preparation": preparation_record, "entries": archived, "all_members_read_back": True,
              "offline_replay": "Use retained origin wheel with --wheel and a new --output; actual gates run again"}
    fixture.copy_input(fixture.encoded(bundle), output / "bundle.json")
    return preparation, bundle


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--socket-parent", type=Path, required=True)
    parser.add_argument("--python", type=Path, default=Path(sys.executable).resolve(strict=True))
    parser.add_argument("--wheel", type=Path, help="Offline input; exact same immutable wheel SHA is required")
    parser.add_argument("--github-env", type=Path)
    args = parser.parse_args(argv)
    sys.dont_write_bytecode = True
    preparation, bundle = prepare(args.repo, args.output, args.socket_parent, dict(os.environ),
                                  args.python, args.wheel)
    if args.github_env is not None:
        publish_environment(args.github_env, preparation["environment"])
    print(json.dumps({"schema": preparation["schema"], "passed": True,
                      "environment": preparation["environment"], "archive": bundle["archive"],
                      "original_engine_cases": 7, "original_invalid_payload_cases": 2,
                      "qualification_only": True, "production_model_binding_qualified": False}, sort_keys=True))


if __name__ == "__main__":
    main()
