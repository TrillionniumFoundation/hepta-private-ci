"""Create one public-only Tool source/config epoch; never start a learning child."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import time

ARCHIVE_SHA = "0fdbe5b63fd0f0436104975efded262515bab2c2410e274b14a7c99a91541980"
SOURCES_SHA = "95d4776f7e0a4f32a6f48cd457d927dc5cebeabe8133f778f4d7d7a76347a9a5"
FILES = ("__init__.py", "common.py", "exposure.py", "belief.py", "planner.py", "child_identity.py",
    "child.py", "stage_belief.py", "stage_identity.py", "stage_child.py")
PACKAGE = "experiments/stateful_tool_loop_v2/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)+"\n").encode()


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync(path.parent)


def prepare(archive, output):
    wall, cpu = time.monotonic(), time.process_time()
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError("launch this preparer with Python -I -B -S")
    raw = archive.read_bytes()
    if sha(raw) != ARCHIVE_SHA:
        raise ValueError("exact original ten-file source archive required")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    sync(output.parent)
    write(output/"PREPARATION-PLAN.json", encoded(dict(schema="hepta.tool-host-preparation-plan.v1",
        archive_sha256=ARCHIVE_SHA, archive_bytes=len(raw), source_manifest_sha256=SOURCES_SHA,
        maximum_elapsed_seconds=25, planned_learning_children=2, planned_tool_calls=0,
        original_source_epoch="unchanged public ten-file closure; host runtime identity measured below",
        native_source_custody="outside this preparer; the Rust gate must separately bind its compiled source snapshot",
        retry_authorized=False)))
    try:
        project = output/"public-project"
        for path in (project, project/"experiments", project/"experiments/stateful_tool_loop_v2"):
            path.mkdir(mode=0o700)
            sync(path.parent)
        pins = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as package:
            members = package.getmembers()
            if len(members) != 10 or {m.name for m in members} != {PACKAGE+n for n in FILES}:
                raise ValueError("exact public archive member roster required")
            for member in members:
                if not member.isfile() or not 0 <= member.size <= 512*1024:
                    raise ValueError("regular bounded public files only")
                data = package.extractfile(member).read()
                if len(data) != member.size:
                    raise ValueError("complete public member required")
                name = member.name.removeprefix(PACKAGE)
                pins[name] = sha(data)
                write(project/member.name, data)
        if sha(encoded(pins)[:-1]) != SOURCES_SHA:
            raise ValueError("complete original source mapping differs")
        sys.path.insert(0, str(project))
        from experiments.stateful_tool_loop_v2.stage_identity import identity
        actual = identity()
        if actual["project_module_sha256"] != pins:
            raise ValueError("runtime import read another public closure")
        config = dict(schema="hepta.tool-state-native-host-config.v1", python=str(Path(sys.executable).resolve()),
            python_sha256=actual["runtime"]["executable_sha256"], project_root=str(project), source_pins=pins,
            runtime_sha256=sha(encoded(actual["runtime"])[:-1]), maximum_elapsed_seconds=25, identity=actual)
        write(output/"CONFIG.json", encoded(config))
        write(output/"IDENTITY.json", encoded(actual))
        report = dict(schema="hepta.tool-host-preparation-result.v1", status="PREPARED_NOT_EXECUTED",
            config_sha256=sha(encoded(config)), complete_identity_sha256=sha(encoded(actual)[:-1]),
            source_manifest_sha256=SOURCES_SHA, runtime_sha256=config["runtime_sha256"],
            preparation_cpu_seconds=time.process_time()-cpu, preparation_wall_seconds=time.monotonic()-wall,
            timing_scope="after argument parsing through source extraction and identity/config writes; final report write excluded",
            learning_children=0, tool_calls=0, neural_forwards=0, independent_science_n=0, native_authority=False,
            rust_config_environment=str(output/"CONFIG.json"), rust_realm_environment=str(output/"native-run"))
        write(output/"PREPARATION-RETURN.json", encoded(report))
        return report
    except Exception as error:
        write(output/"PREPARATION-FAILURE.json", encoded(dict(error_type=type(error).__name__, error=str(error),
            learning_children=0, tool_calls=0, retry_authorized=False)))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.parent.resolve(strict=True)/args.output.name
    print(json.dumps(prepare(args.archive, output), sort_keys=True))
