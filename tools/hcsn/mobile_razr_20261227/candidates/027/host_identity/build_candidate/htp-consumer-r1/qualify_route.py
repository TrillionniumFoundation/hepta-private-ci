#!/usr/bin/env python3
"""HOST-only import isolation and source-pin rejection checks; no phone work."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import types


def record(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def qualify(base, output):
    output.mkdir()
    source = base / "htp316_route.py"
    raw = source.read_bytes()
    before = record(source)
    module = types.ModuleType("explicit_route_host_test")
    module.__file__ = str(source)
    exec(compile(raw, str(source), "exec"), module.__dict__)
    prior = {name: sys.modules.get(name) for name in ("htp316_receipt_contract", "htp316_native_journal")}
    poison = {name: types.ModuleType(name) for name in prior}
    try:
        for name, value in poison.items():
            value.PROFILE = "HOST_ONLY_STALE_MODULE"
            sys.modules[name] = value
        contract, workflow = module.load_modules(base)
        assert contract.PROFILE == "hepta-leased-stem-htp-fp32-f64-state316-notally"
        assert workflow.c is contract and workflow.native.c is contract
        assert all(sys.modules[name] is poison[name] for name in poison)
    finally:
        for name, value in prior.items():
            if value is None:
                del sys.modules[name]
            else:
                sys.modules[name] = value
    changed = output / "changed-source"
    changed.mkdir()
    for name in module.PINS:
        shutil.copyfile(base / name, changed / name)
    with (changed / "ordinary_htp316_note_workflow.py").open("ab") as stream:
        stream.write(b"\n")
    try:
        module.load_modules(changed)
    except ValueError as error:
        rejection = str(error)
    else:
        raise AssertionError("Changed source was accepted")
    assert rejection == "HTP316_ROUTE_SOURCE_IDENTITY: ordinary_htp316_note_workflow.py"
    assert record(source) == before
    result = {"schema": "hepta.htp316.route-host-qualification.v1", "scope": "HOST_FIXTURE_ONLY",
              "passed": 2, "total": 2,
              "tests": [{"name": "foreign_import_cache_ignored_without_global_mutation", "passed": True},
                        {"name": "changed_source_rejected_before_exec", "passed": True, "rejection": rejection}],
              "source_before": before, "source_after": record(source),
              "loaded_pins": {name: record(base / name) for name in module.PINS},
              "phone_operations": 0, "actual_business_validation_run": False,
              "actual_installed_model_loaded": False}
    with (output / "RESULT.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": 2, "total": 2, "scope": "HOST_FIXTURE_ONLY"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    qualify(Path(__file__).resolve().parent, args.output.resolve())
