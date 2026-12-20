"""Source-gated fixture artifacts; no labels or models are made here."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OLD = Path("research/seven_cell_audit_20261220_continuation/native_parameter_owner")
LS = Path(
    "research/seven_cell_audit_20261220_continuation/hia_temporal_identification_native/native_runtime.py"
)
PROCESS_SHA = "64d290eebfc07056d3adf50a2cd1bdacd1fe2d4e83be65234052c5ac4fb816ce"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def pinned(path, expected):
    require(sha(path) == expected, "external artifact SHA differs: " + str(path))
    return read(path)


def files():
    paths = set()
    for directory in (REPO / "scripts/hepta_cells", REPO / "scripts/hepta_pred1", HERE):
        paths.update(directory.glob("*.py"))
    paths.update(
        (
            HERE / "protocol.json",
            HERE / "CONTRACT_ZH.md",
            HERE / "README.md",
            REPO / OLD / "loop_data.py",
            REPO / OLD / "loop_process.py",
            REPO / LS,
        )
    )
    return {
        str(path.relative_to(REPO)): {"sha256": sha(path), "bytes": path.stat().st_size}
        for path in sorted(paths)
    }


def verify_source(manifest_path, expected):
    manifest = pinned(manifest_path, expected)
    entries = {
        row["path"]: {"sha256": row["sha256"], "bytes": row["bytes"]}
        for row in manifest["files"]
    }
    require(
        len(entries) == len(manifest["files"]) and entries == files(),
        "exact published source closure differs",
    )
    names = {p.stem for p in HERE.glob("*.py")} | {
        "__main__",
        "hepta_fit_fixture_data",
        "hepta_fit_fixture_process",
        "hepta_fit_native_runtime",
    }
    for name, module in tuple(sys.modules.items()):
        if name.startswith(("hepta_cells", "hepta_pred1")) or name in names:
            location = getattr(module, "__file__", None)
            require(location is not None, "loaded project module has no actual origin")
            relative = str(Path(location).resolve().relative_to(REPO))
            require(
                relative in entries and sha(location) == entries[relative]["sha256"],
                "loaded module is outside the frozen source closure",
            )
    return manifest


def load_verified(relative, alias, expected):
    path = REPO / relative
    raw = path.read_bytes()
    require(
        hashlib.sha256(raw).hexdigest() == expected and alias not in sys.modules,
        "actual helper source or unique module alias differs",
    )
    module = ModuleType(alias)
    module.__file__ = str(path)
    sys.modules[alias] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)  # noqa: S102 -- exact externally pinned source bytes
    return module


def open_dependencies(root, protocol, forward_library=None, estimator_build=None):
    if forward_library is not None:
        build = pinned(
            estimator_build / "BUILD_RESULT.json", protocol["estimator_build_sha256"]
        )
        require(
            build["status"] == "PASS" and build["source_unchanged"],
            "native estimator build did not pass",
        )
        sources = pinned(estimator_build / "SOURCE_MANIFEST.json", build["source_pin"])
        require(
            sources["files"]["native_runtime.py"]["sha256"]
            == protocol["estimator_runtime_sha256"],
            "build transport source differs",
        )
        library = estimator_build / "libtemporal_identification_q8.so"
        require(
            sha(library)
            == build["library_sha256"]
            == protocol["estimator_library_sha256"],
            "actual estimator library differs",
        )
        directory = root / "libraries"
        directory.mkdir()
        for source, name, expected in (
            (forward_library, "forward.so", protocol["forward_library_sha256"]),
            (library, "estimator.so", protocol["estimator_library_sha256"]),
            (
                estimator_build / "BUILD_RESULT.json",
                "BUILD_RESULT.json",
                protocol["estimator_build_sha256"],
            ),
        ):
            require(sha(source) == expected, "source library identity differs")
            shutil.copyfile(source, directory / name)
            require(sha(directory / name) == expected, "copied library differs")
        write(
            root / "LIBRARIES.json",
            {
                "forward_original": str(forward_library),
                "estimator_original": str(library),
                "build_original": str(estimator_build),
                "source_pin": build["source_pin"],
            },
        )
    for name, key in (
        ("forward.so", "forward_library_sha256"),
        ("estimator.so", "estimator_library_sha256"),
        ("BUILD_RESULT.json", "estimator_build_sha256"),
    ):
        require(
            sha(root / "libraries" / name) == protocol[key],
            "retained native library/build differs",
        )
    native = load_verified(
        LS, "hepta_fit_native_runtime", protocol["estimator_runtime_sha256"]
    )
    data = load_verified(
        OLD / "loop_data.py",
        "hepta_fit_fixture_data",
        protocol["inherited_teacher_source_sha256"],
    )
    process = load_verified(
        OLD / "loop_process.py", "hepta_fit_fixture_process", PROCESS_SHA
    )
    return native, data, process


def seal_files(root):
    return [
        {
            "path": str(path.relative_to(root)),
            "sha256": sha(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and not path.name.startswith("owner.sqlite")
        and not path.name.endswith(("_ATTEMPT.json", "_PROCESS.json"))
    ]


def check_files(root, entries):
    for row in entries:
        path = (root / row["path"]).resolve()
        require(
            root in path.parents
            and path.is_file()
            and path.stat().st_size == row["bytes"]
            and sha(path) == row["sha256"],
            "sealed fixture evidence changed: " + row["path"],
        )
