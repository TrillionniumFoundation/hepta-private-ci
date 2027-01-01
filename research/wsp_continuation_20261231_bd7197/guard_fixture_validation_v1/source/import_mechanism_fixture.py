"""Draft stdlib-only import mechanism fixture, not a replay of the v5 audit."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import argparse
import resource
import time

from frozen_source_loader import install_source_only_finder

sys.dont_write_bytecode = True


def one_case(parent, package, source_only):
    root = (parent / package).resolve()
    root.mkdir()
    bodies = {
        "__init__.py": "",
        "admission.py": "VALUE = 2\n",
        "contract.py": "from . import admission as A\nVALUE = A.VALUE - 1\n",
        "verify.py": "from . import contract as C\nfrom . import admission as A\nVALUE = C.VALUE + A.VALUE\n",
    }
    descriptors = {}
    for filename, body in bodies.items():
        target = root / filename
        target.write_text(body, encoding="utf-8")
        name = package if filename == "__init__.py" else package + "." + filename[:-3]
        descriptors[name] = (str(target), hashlib.sha256(target.read_bytes()).hexdigest())
    allowed = {item[0] for item in descriptors.values()}
    state = {"bound_read_attempts": 0, "denied_read_paths": [], "denied_write_paths": []}
    write_mask = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def guard(event, args):
        if event != "open" or isinstance(args[0], int):
            return
        raw, mode, flags = args
        source = Path(os.fsdecode(raw)).resolve()
        if not source.is_relative_to(root):
            return
        relative = str(source.relative_to(root))
        if source.is_dir() and not (flags & write_mask):
            return
        if flags & write_mask:
            state["denied_write_paths"].append(relative)
            raise PermissionError("Fixture immutable input write refused")
        if str(source) in allowed:
            state["bound_read_attempts"] += 1
            return
        state["denied_read_paths"].append(relative)
        raise PermissionError("Fixture unbound input read refused")

    # This local toy guard records the denied names. It is not substituted into
    # the frozen v5 source and does not supply missing historical path records.
    sys.addaudithook(guard)
    finder = install_source_only_finder(package, descriptors) if source_only else None
    imported = importlib.import_module(package + ".verify")
    assert imported.VALUE == 3
    assert state["bound_read_attempts"] == 4
    assert state["denied_write_paths"] == []
    assert not list(root.rglob("*.pyc"))
    if source_only:
        assert state["denied_read_paths"] == []
    else:
        assert len(state["denied_read_paths"]) == 4
        assert all(path.endswith(".pyc") for path in state["denied_read_paths"])
    if finder is not None:
        sys.meta_path.remove(finder)
    return {"source_only": source_only, "value": imported.VALUE, **state}


def main():
    entered = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if sys.flags.optimize:
        raise RuntimeError("Assertions are required")
    if sys.implementation.name != "cpython" or sys.pycache_prefix is not None:
        raise RuntimeError("Fixture requires CPython with its default cache layout")
    forbidden_imports = {"numpy", "scipy", "torch", "laya", "transformers", "safetensors", "random", "secrets"}
    if forbidden_imports.intersection(sys.modules):
        raise RuntimeError("Unexpected numerical or RNG module already imported")
    rejected_imports = []
    forbidden_operations = []

    class RefuseNumericalImports:
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0] in forbidden_imports:
                rejected_imports.append(fullname)
                raise ImportError("Metadata fixture refuses numerical/model/RNG imports")
            return None

    def refuse_process_and_network(event, values):
        if event in {"subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn", "os.system", "os.exec", "socket.__new__"}:
            forbidden_operations.append(event)
            raise RuntimeError("Metadata fixture refuses child processes and network")

    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    sys.meta_path.insert(0, RefuseNumericalImports())
    sys.addaudithook(refuse_process_and_network)
    parent = Path(args.work_dir).resolve()
    output = Path(args.output).resolve()
    if parent.exists() or output.exists():
        raise FileExistsError("Metadata fixture identity already exists; no replay")
    output.parent.mkdir(parents=True, exist_ok=True)
    parent.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(parent))
    try:
        results = [
            one_case(parent, "wsp_fixture_default", False),
            one_case(parent, "wsp_fixture_source_only", True),
        ]
    finally:
        sys.path.remove(str(parent))
    assert rejected_imports == []
    assert forbidden_operations == []
    assert not forbidden_imports.intersection(sys.modules)
    value = {
        "schema": "hepta.import-mechanism-fixture.v2",
        "execution_id": "bd7197-guard-loader-metadata-v1-once",
        "status": "completed",
        "results": results,
        "scope": "New toy import mechanism, not historical v5 denied-path reconstruction",
        "guard_read_counts_scope": "Import-time reads after each toy guard installation; descriptor construction is separate",
        "numpy_imports": 0, "model_imports": 0, "reference_calls": 0,
        "readout_checks": 0, "generator_replays": 0, "bootstrap_replays": 0,
        "explicit_rng_api_calls": 0, "temporary_random_names_used": False,
        "process_initialization_entropy_not_instrumented": True,
        "rejected_numerical_or_rng_imports": rejected_imports,
        "forbidden_child_or_network_attempts": forbidden_operations,
        "old_v5_source_modified": False,
        "fixed_work_directory_retained": str(parent),
        "elapsed_inside_main_seconds": time.monotonic() - entered,
    }
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with output.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(output.parent, os.O_DIRECTORY)
    os.fsync(directory)
    os.close(directory)
    assert output.read_bytes() == raw
    print(json.dumps(value, sort_keys=True))


if __name__ == "__main__":
    main()
