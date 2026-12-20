"""Source, build and stage artifacts for the published native owner loop."""

import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
LS_RELATIVE = Path(
    "research/seven_cell_audit_20261220_continuation/hia_temporal_identification_native/native_runtime.py"
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def pinned(path, expected):
    if sha(path) != expected:
        raise ValueError("external artifact pin differs: " + str(path))
    return read(path)


def clock():
    return {
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall": time.perf_counter(),
        "cpu": time.process_time(),
    }


def elapsed(start):
    end = clock()
    return {
        "started_utc": start["utc"],
        "ended_utc": end["utc"],
        "wall_seconds": end["wall"] - start["wall"],
        "process_cpu_seconds": end["cpu"] - start["cpu"],
    }


def sources():
    paths = [
        path
        for name in ("hepta_cells", "hepta_pred1")
        for path in (REPO / "scripts" / name).glob("*.py")
    ]
    paths += list(HERE.glob("*.py")) + [
        HERE / "loop_protocol.json",
        HERE / "LOOP_CONTRACT_ZH.md",
        REPO / LS_RELATIVE,
    ]
    permitted = {path.resolve() for path in paths}
    local_modules = {path.stem for path in HERE.glob("*.py")} | {
        "hepta_cell_native_ls_runtime_v1"
    }
    for name, module in tuple(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        relevant = (
            name.split(".", 1)[0] in ("hepta_cells", "hepta_pred1")
            or name in local_modules
        )
        relevant |= (
            name == "__main__"
            and origin is not None
            and Path(origin).name == "run_loop.py"
        )
        if relevant and (origin is None or Path(origin).resolve() not in permitted):
            raise ValueError("loaded module is outside this fixed source tree: " + name)
    return {
        str(path.relative_to(REPO)): {"sha256": sha(path), "bytes": path.stat().st_size}
        for path in sorted(paths)
    }


def verify_source(manifest_path, expected):
    manifest = pinned(manifest_path, expected)
    listed = {
        row["path"]: {"sha256": row["sha256"], "bytes": row["bytes"]}
        for row in manifest["files"]
    }
    if len(listed) != len(manifest["files"]) or listed != sources():
        raise ValueError("exact source closure differs from the external manifest")
    return manifest


def file_row(root, path):
    path = Path(path)
    return {
        "path": str(path.relative_to(root)),
        "sha256": sha(path),
        "bytes": path.stat().st_size,
    }


def verify_files(root, records):
    for row in records:
        path = (root / row["path"]).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or path.stat().st_size != row["bytes"]
            or sha(path) != row["sha256"]
        ):
            raise ValueError("retained model/input bytes differ")


def load_index(root, index_pin):
    index = pinned(root / "INDEX.json", index_pin)
    if pinned(root / "SOURCE.json", index["source_sha256"]) != sources():
        raise ValueError("owner loop source changed between stages")
    protocol = pinned(root / "PROTOCOL.json", index["protocol_sha256"])
    if protocol != read(HERE / "loop_protocol.json"):
        raise ValueError("owner protocol differs from published source")
    verify_files(root, index["files"])
    return protocol, index


def native_ls(root, protocol, trace_path):
    """Load only the pinned stdlib transport; fitting remains inside HIA."""
    libraries = read(root / "LIBRARIES.json")
    if libraries["ls_build_sha256"] != protocol["native_fit"]["build_result_sha256"]:
        raise ValueError("estimator build is outside the fixed protocol")
    build = pinned(root / "libraries/BUILD_RESULT.json", libraries["ls_build_sha256"])
    if (
        build["source_pin"] != protocol["native_fit"]["source_manifest_sha256"]
        or build["library_sha256"] != protocol["native_fit"]["library_sha256"]
    ):
        raise ValueError("estimator source or library is outside the fixed protocol")
    manifest = pinned(root / "libraries/LS_SOURCE_MANIFEST.json", build["source_pin"])
    required = {
        "schema": "hepta.temporal-identification.native-build.v1",
        "status": "PASS",
        "source_unchanged": True,
        "library": protocol["native_fit"]["library_name"],
    }
    if any(build.get(key) != value for key, value in required.items()):
        raise ValueError("native estimator lacks its fixed successful build")
    runtime_path = REPO / LS_RELATIVE
    raw = runtime_path.read_bytes()
    runtime_sha = hashlib.sha256(raw).hexdigest()
    runtime_row = manifest["files"].get("native_runtime.py", {})
    if (
        runtime_row.get("sha256") != runtime_sha
        or runtime_row.get("bytes") != len(raw)
        or runtime_sha != protocol["native_fit"]["runtime_sha256"]
    ):
        raise ValueError("native runtime is not the build's published transport")
    library = root / "libraries" / build["library"]
    if (
        sha(library) != build["library_sha256"]
        or library.stat().st_size != build["library_bytes"]
    ):
        raise ValueError("native estimator library differs from its build")
    name = "hepta_cell_native_ls_runtime_v1"
    module = sys.modules.get(name)
    if module is None:
        module = ModuleType(name)
        module.__file__ = str(runtime_path)
        # Only bytes already matched to the externally pinned build transport.
        exec(compile(raw, str(runtime_path), "exec"), module.__dict__)  # noqa: S102
        sys.modules[name] = module
    elif (
        Path(module.__file__).resolve() != runtime_path
        or sha(module.__file__) != runtime_sha
    ):
        raise ValueError("conflicting estimator transport already loaded")
    sources()
    return module.NativeWideLeastSquares(
        library, build["library_sha256"], trace_path=trace_path
    )
