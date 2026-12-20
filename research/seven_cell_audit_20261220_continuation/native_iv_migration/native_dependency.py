"""Load only the previously built and qualified IV-W transport's verified bytes."""

import json
import sys
from pathlib import Path
from types import ModuleType

from .migration_io import relative, require, sha


def open_native(args, protocol, captured, namespace):
    spec = protocol["native"]
    manifest_path = Path(args.native_manifest)
    raw = captured.read(
        manifest_path, spec["source_pin"], "native/SOURCE_MANIFEST.json"
    )
    manifest = json.loads(raw)
    require(
        manifest["schema"] == "hepta.native-iv-w.source.v1"
        and manifest["publication_commit"] == spec["publication_commit"]
        and len(manifest["files"]) == 14,
        "complete qualified native source identity",
    )
    source = Path(args.native_source_root).resolve()
    source_bytes = {}
    for name, item in manifest["files"].items():
        require(str(relative(name)) == Path(name).name, "flat native source capsule")
        source_bytes[name] = captured.read(
            source / name, item["sha256"], "native/source/" + name, item["bytes"]
        )
    require(
        sha(source_bytes["native_runtime.py"]) == spec["runtime_pin"],
        "exact previously qualified caller",
    )
    build_root = Path(args.build).resolve()
    build = json.loads(
        captured.read(
            build_root / "BUILD_RESULT.json",
            spec["build_pin"],
            "native/BUILD_RESULT.json",
        )
    )
    require(
        build["schema"] == "hepta.temporal-iv.native-build.v1"
        and build["status"] == "PASS"
        and build["source_pin"] == spec["source_pin"]
        and build["source_unchanged"] is True
        and build["compiler_sources_unchanged"] is True
        and build["publication_commit"] == spec["publication_commit"]
        and build["library_sha256"] == spec["library_pin"]
        and build["library"] == "libtemporal_iv_w_q8.so",
        "successful original native build",
    )
    captured.read(
        build_root / "SOURCE_MANIFEST.json",
        spec["source_pin"],
        "native/BUILD_SOURCE_MANIFEST.json",
    )
    library = build_root / build["library"]
    captured.read(library, spec["library_pin"], "native/" + build["library"], 140072)
    qualification = Path(args.qualification_root).resolve()
    retained = {}
    for name, pin in spec["qualification_files"].items():
        retained[name] = captured.read(
            qualification / name, pin, "native/qualification/" + name
        )
    result = json.loads(retained["RESULT.json"])
    require(
        result["schema"] == "hepta.temporal-iv.native-fixture.v1"
        and result["status"] == "PASS"
        and result["source_pin"] == spec["source_pin"]
        and result["build_result_pin"] == spec["build_pin"]
        and result["library_sha256"] == spec["library_pin"]
        and result["native_calls"] == 58
        and result["postcheck_errors"] == []
        and result["native_source_unchanged"] is True
        and result["reference_source_unchanged"] is True
        and result["build_inputs_unchanged"] is True
        and result["completed"]
        == {
            "candidate_cases": 18,
            "hold_cases": 6,
            "rejected_cases": 34,
            "valid_completed_input_rows": 3091,
            "candidate_fold_rows": 2575,
        },
        "successful fixed 58-call qualification, not a new qualification run",
    )
    name = namespace + ".qualified_native_transport"
    require(name not in sys.modules, "fresh native transport module")
    module = ModuleType(name)
    module.__file__, module.__package__ = str(source / "native_runtime.py"), namespace
    sys.modules[name] = module
    exec(  # noqa: S102 -- complete external source capsule verified before execution.
        compile(source_bytes["native_runtime.py"], module.__file__, "exec"),
        module.__dict__,
    )
    require(
        module.NativeInstrumentalVariables.__module__ == name,
        "loaded native caller origin",
    )
    return module.NativeInstrumentalVariables(
        library,
        spec["library_pin"],
        trace_path=Path(args.output) / "NATIVE_TRACE.jsonl",
    )
