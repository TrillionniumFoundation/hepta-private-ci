"""Package only public frozen sources and a real exact environment descriptor."""
import argparse
import base64
import json
from pathlib import Path
import re
import zlib
from execution_binding import (CORE_COMMIT, CORE_MANIFEST, MAX_INPUT, checked_json,
                               identity, verify_files)

TEMPLATE = '''import time
ENTRY_STARTED = time.perf_counter()
import base64, hashlib, json, os
from pathlib import Path
import sys, zlib
CONFIG = json.loads(__CONFIG__)
PACKED = __PACKED__
if hashlib.sha256(PACKED.encode("ascii")).hexdigest() != __PACKED_SHA__:
    raise ValueError("Frozen public source envelope changed")
decoded = zlib.decompress(base64.b64decode(PACKED, validate=True))
if len(decoded) > 2 << 20:
    raise ValueError("Public source envelope extent")
sources = json.loads(decoded)
stage = Path.cwd()/"natural_memory_sources"
stage.mkdir(mode=0o700, exist_ok=False)
for name, source in sources.items():
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("Canonical frozen public source path")
    raw = source.encode("utf-8")
    if len(raw) > 4 << 20:
        raise ValueError("Native source file extent")
    target = stage/path
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
sys.path.insert(0, str(stage/"execution"))
from runtime_entry import main
main(CONFIG, stage, Path(__file__).resolve(), ENTRY_STARTED)
'''


def build(args):
    core, execution, upstream = (Path(p).resolve() for p in (args.core_root, args.execution_root, args.upstream_root))
    core_manifest = checked_json(core/"SOURCE_MANIFEST.json", CORE_MANIFEST)
    execution_manifest = checked_json(execution/"SOURCE_MANIFEST.json", args.execution_manifest_sha256)
    verify_files(core, core_manifest["files"])
    verify_files(execution, execution_manifest["files"])
    pins = json.loads((core/"UPSTREAM_PINS.json").read_bytes())
    verify_files(upstream, pins["files"])
    environment = checked_json(args.environment_lock, args.environment_lock_sha256)
    if (set(environment) != {"python", "packages"}
            or set(environment["packages"]) != {"torch", "numpy", "scipy", "mpmath"}
            or any(not isinstance(v, str) or not v for v in (environment["python"], *environment["packages"].values()))):
        raise ValueError("A real complete exact environment lock is required")
    if not re.fullmatch("[0-9a-f]{40}", args.execution_freeze_commit):
        raise ValueError("Owner-published execution source commit required")
    config = checked_json(args.task_configuration, args.task_configuration_sha256)
    if (config["schema"] != "natural-memory-private-task-configuration-v1"
            or sum(row["bytes"] for row in config["inputs"].values()) > MAX_INPUT):
        raise ValueError("Genuine bounded private-task configuration required")
    config["scientific_arguments"] = {"environment_lock_sha256": args.environment_lock_sha256,
        "execution_freeze_commit": args.execution_freeze_commit,
        "execution_manifest_sha256": args.execution_manifest_sha256}
    sources = {}
    for prefix, root, names in (
            ("core", core, [*core_manifest["files"], "SOURCE_MANIFEST.json"]),
            ("execution", execution, [*execution_manifest["files"], "SOURCE_MANIFEST.json"]),
            ("upstream", upstream, pins["files"])):
        for name in names:
            raw = (root/name).read_bytes()
            text = raw.decode("utf-8")
            if text.encode("utf-8") != raw:
                raise ValueError("Only exact public UTF-8 source bytes are packable")
            sources[prefix+"/"+name] = text
    sources["environment/ENVIRONMENT_LOCK.json"] = Path(args.environment_lock).read_bytes().decode("utf-8")
    encoded = json.dumps(sources, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    packed = base64.b64encode(zlib.compress(encoded, 9)).decode("ascii")
    entry = TEMPLATE.replace("__PACKED_SHA__", repr(identity(packed.encode())["sha256"]))
    entry = entry.replace("__PACKED__", repr(packed))
    entry = entry.replace("__CONFIG__", repr(json.dumps(config, sort_keys=True, separators=(",", ":"))))
    raw = entry.encode("utf-8")
    if len(raw) > 256 << 10:
        raise ValueError("The full Colab entry exceeds the actual 256-KiB admission")
    compile(raw, "ENTRY.py", "exec")
    output = Path(args.output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (output/"ENTRY.py").open("xb") as stream:
        stream.write(raw)
    artifacts = [f"natural_originals.part{i:02d}" for i in range(1, 21)]
    artifacts += ["natural_originals.index.json", "ENTRY_EXECUTION.json"]
    receipt = {"schema": "natural-memory-public-source-payload-build-v1", "entry": identity(raw),
        "configuration_sha256": args.task_configuration_sha256, "core_commit": CORE_COMMIT,
        "core_manifest_sha256": CORE_MANIFEST, "execution_commit": args.execution_freeze_commit,
        "execution_manifest_sha256": args.execution_manifest_sha256,
        "environment_lock_sha256": args.environment_lock_sha256,
        "public_source_members": len(sources), "source_map_uncompressed_bytes": len(encoded),
        "private_input_bytes_embedded_in_code": 0, "private_inputs_remain_separately_declared": True,
        "entry_compiled_without_execution": True, "declared_artifacts": artifacts,
        "scientific_executions": 0, "native_plan_and_owned_execute_not_performed_by_builder": True}
    with (output/"BUILD_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("core-root", "execution-root", "upstream-root", "execution-manifest-sha256",
                 "execution-freeze-commit", "environment-lock", "environment-lock-sha256",
                 "task-configuration", "task-configuration-sha256", "output"):
        parser.add_argument("--"+name, required=True)
    print(json.dumps(build(parser.parse_args()), sort_keys=True))
