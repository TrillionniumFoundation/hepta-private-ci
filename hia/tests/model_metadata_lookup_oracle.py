"""Compile whole models-manager sources with captured actual Cargo dependencies."""
import json
import os
from pathlib import Path
import re
import tomllib

from model_metadata_lookup_common import ROOT, command, identity, track

FIXTURE = Path(__file__).resolve().parent / "fixtures/model_metadata_lookup"
REFERENCE_REVISION = "550ceb4bb925a9704f2d26bfef1199dcf87460ab"
REFERENCE_TREE = "11c16e89b1f18b8a8c43a8c685265f31fe2ec2a0"
PROFILES = {
    "checked": ["-C", "opt-level=0", "-C", "overflow-checks=yes", "-C", "debug-assertions=yes"],
    "optimized": ["-C", "opt-level=3", "-C", "overflow-checks=no", "-C", "debug-assertions=no"],
}
PACKAGE_PREFIX = "codex-rs/models-manager/"
NEW_PACKAGE_FILES = {
    PACKAGE_PREFIX + "src/hia_native_model_metadata_lookup.rs",
    PACKAGE_PREFIX + "src/hia_native_model_metadata_lookup_tests.rs",
}
CASES = 1131

def capture_dependencies(work, library, rustc, cargo, report, base):
    wrapper = work / "capture-lookup-rustc.py"
    wrapper.write_text(
        "#!" + os.path.realpath(os.sys.executable) + "\n"
        "import json,os,sys\nfrom pathlib import Path\n"
        "args=sys.argv[2:]\n"
        "if '--crate-name' in args and args[args.index('--crate-name')+1]=='codex_models_manager':\n"
        " externs=dict(args[i+1].split('=',1) for i,v in enumerate(args) if v=='--extern')\n"
        " environment={k:v for k,v in os.environ.items() if k.startswith('CARGO_PKG_') or k in ('CARGO_MANIFEST_DIR','CARGO_MANIFEST_PATH','OUT_DIR')}\n"
        " with Path(os.environ['HIA_MODEL_LOOKUP_CAPTURE']).open('x') as stream:\n"
        "  json.dump({'compiler':sys.argv[1],'argv':args,'externs':externs,'cargo_package_environment':environment},stream,indent=2)\n"
        "os.execv(sys.argv[1],sys.argv[1:])\n"
    )
    wrapper.chmod(0o755)
    track(report, wrapper)
    package = tomllib.loads((ROOT / (PACKAGE_PREFIX + "Cargo.toml")).read_text())
    declared = package["dependencies"]
    optional = {name.replace("-", "_") for name, value in declared.items()
                if isinstance(value, dict) and value.get("optional", False)}
    assert optional == {"codex_utils_hia_native"}
    all_names = {name.replace("-", "_") for name in declared}
    target = work / "cargo-target"
    assert not target.exists()
    versions = {}
    for mode in ("default", "native"):
        env = base.copy()
        for key in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
            env.pop(key, None)
        capture_path = work / ("compiler-" + mode + ".json")
        env.update(RUSTC=str(rustc), RUSTC_WORKSPACE_WRAPPER=str(wrapper),
                   HIA_MODEL_LOOKUP_CAPTURE=str(capture_path), CARGO_TARGET_DIR=str(target),
                   CARGO_BUILD_JOBS="2", CODEX_HIA_TOOLCHAIN_JSON=str(ROOT / "hia/toolchain.json"))
        argv = [cargo, "build", "--locked", "--offline", "-p", "codex-models-manager",
                "--lib", "--target-dir", target, "--message-format=json"]
        if mode == "native":
            env["CODEX_HIA_NATIVE_LIB_DIR"] = str(library)
            argv += ["--features", "hia-native"]
        else:
            env.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
        output = command(argv, work, "cargo-" + mode, report, env, timeout=1800)
        units = [row for line in output.read_text().splitlines()
                 if (row := json.loads(line)).get("reason") == "compiler-artifact"]
        capture = json.loads(capture_path.read_bytes())
        assert Path(capture["compiler"]).resolve() == rustc.resolve()
        assert ('feature="hia-native"' in capture["argv"]) == (mode == "native")
        expected = all_names if mode == "native" else all_names - optional
        assert set(capture["externs"]) == expected, (mode, expected, capture["externs"])
        linked = {}
        for name in sorted(expected):
            metadata = capture["externs"][name]
            matches = [unit for unit in units
                       if unit["target"]["name"].replace("-", "_") == name
                       and metadata in unit["filenames"]]
            assert len(matches) == 1, (name, metadata)
            libraries = [Path(p) for p in matches[0]["filenames"] if p.endswith(".rlib")]
            if "proc-macro" in matches[0]["target"]["kind"]:
                libraries = [Path(metadata)]
            assert len(libraries) == 1, (name, matches[0]["filenames"])
            linked[name] = track(report, libraries[0])
            track(report, Path(metadata))
        artifacts = {}
        for unit in units:
            if unit["target"]["name"] == "codex_models_manager":
                continue  # Cargo rewrites its own top-level .rlib; drivers compile full source instead.
            for value in unit["filenames"]:
                path = Path(value)
                if path.suffix in (".rlib", ".rmeta", ".so", ".a"):
                    artifacts[str(path)] = track(report, path)
        argv = capture["argv"]
        searches = [argv[i + 1] for i, value in enumerate(argv) if value == "-L"]
        cfgs = [argv[i + 1] for i, value in enumerate(argv) if value == "--cfg"]
        checks = [argv[i + 1] for i, value in enumerate(argv) if value == "--check-cfg"]
        assert Path(capture["cargo_package_environment"]["CARGO_MANIFEST_DIR"]).resolve() == (ROOT / PACKAGE_PREFIX).resolve()
        versions[mode] = dict(
            dependencies=linked, library_searches=searches, cfgs=cfgs, check_cfgs=checks,
            compiler_capture=track(report, capture_path),
            cargo_package_environment=capture["cargo_package_environment"],
            cargo_build_jobs=2, captured_artifact_inventory=artifacts,
            actual_dependency_profiles=[
                dict(package_id=u["package_id"], name=u["target"]["name"],
                     features=u["features"], profile=u["profile"])
                for u in units if u["target"]["name"].replace("-", "_") in expected],
        )
    report["actual_cargo_dependencies"] = versions
    report["dependency_scope"] = "Every actual direct extern and all returned dependency Rust artifact identities (excluding Cargo's unused top-level owner output); default/native feature closures are independently captured, not presumed identical."
    return versions

def materialize(kind, work, original, report):
    directory = work / ("source-" + kind) / "models-manager"
    directory.mkdir(parents=True)
    original_paths = {path for path in original if path.startswith(PACKAGE_PREFIX)}
    if kind == "original":
        paths = original_paths
    else:
        root = ROOT / PACKAGE_PREFIX
        actual = {PACKAGE_PREFIX + path.relative_to(root).as_posix()
                  for path in root.rglob("*") if path.is_file()}
        assert actual == original_paths | NEW_PACKAGE_FILES, sorted(actual ^ (original_paths | NEW_PACKAGE_FILES))
        paths = actual
    additions = {
        PACKAGE_PREFIX + "src/lib.rs": FIXTURE / "driver.rs.txt",
        PACKAGE_PREFIX + "src/manager.rs": FIXTURE / "driver_manager_bridge.rs.txt",
    }
    if kind == "current":
        additions[PACKAGE_PREFIX + "src/hia_native_model_metadata_lookup.rs"] = FIXTURE / "driver_native_bridge.rs.txt"
    rows = []
    for path in sorted(paths):
        raw = original[path] if kind == "original" else (ROOT / path).read_bytes()
        suffix = b""
        if path in additions:
            suffix = b"\n" + additions[path].read_bytes()
            track(report, additions[path])
        destination = directory / path.removeprefix(PACKAGE_PREFIX)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw + suffix)
        assert destination.read_bytes() == raw + suffix
        assert destination.read_bytes()[:len(raw)] == raw
        rows.append(dict(source_path=path, source_bytes=len(raw),
                         appended_bytes=len(suffix), materialized=track(report, destination)))
    report.setdefault("materialized_sources", {})[kind] = {
        "files": rows, "complete_models_manager_package": True,
        "complete_production_source_prefixes_unchanged": True,
        "only_fixed_test_driver_and_private_access_appended": True,
        "no_business_implementation_recreated": True,
    }
    return directory

def compile_and_execute(work, library, rustc, versions, original, inputs, report, environment):
    sources = {kind: materialize(kind, work, original, report) for kind in ("original", "current")}
    outputs = {}
    for kind in ("original", "current-default", "current-native"):
        mode = "native" if kind == "current-native" else "default"
        dependencies = versions[mode]["dependencies"]
        directory = sources["original" if kind == "original" else "current"]
        for profile, options in PROFILES.items():
            name = kind + "-" + profile
            binary = work / name
            argv = [rustc, "--edition=2024", "--crate-type=bin", "--crate-name",
                    "codex_models_manager", *options,
                    "--remap-path-prefix=" + str(directory) + "=codex-rs/models-manager"]
            for value in versions[mode]["cfgs"]:
                argv += ["--cfg", value]
            for value in versions[mode]["check_cfgs"]:
                argv += ["--check-cfg", value]
            for dependency, item in sorted(dependencies.items()):
                argv += ["--extern", dependency + "=" + item["path"]]
            for value in sorted({str(Path(item["path"]).parent) for item in dependencies.values()}):
                argv += ["-L", "dependency=" + value]
            for search in sorted(set(versions[mode]["library_searches"])):
                argv += ["-L", search]
            if mode == "native":
                argv += ["-L", "native=" + str(library),
                         "-C", "link-arg=-Wl,--wrap=codex_hia_model_metadata_lookup"]
                track(report, library / "libcodex_hia_model_metadata_lookup.a")
            argv += [directory / "src/lib.rs", "-o", binary]
            env = environment.copy()
            env.update(versions[mode]["cargo_package_environment"])
            env["CARGO_MANIFEST_DIR"] = str(directory)
            env["CARGO_MANIFEST_PATH"] = str(directory / "Cargo.toml")
            command(argv, work, "compile-" + name, report, env, timeout=300)
            track(report, binary)
            symbols = command(["nm", "--defined-only", "--extern-only", binary], work,
                              "symbols-" + name, report, env, timeout=30).read_text()
            for symbol in ("codex_hia_model_metadata_lookup", "__wrap_codex_hia_model_metadata_lookup"):
                present = re.search(r"\bT " + symbol + r"$", symbols, re.MULTILINE) is not None
                assert present == (mode == "native"), (name, symbol)
            answer = work / (name + ".jsonl")
            stdout = command([binary, inputs, answer], work, "execute-" + name,
                             report, env, timeout=60)
            completion = [json.loads(line.split("=", 1)[1]) for line in stdout.read_text().splitlines()
                          if line.startswith("model_metadata_lookup_whole_object=")]
            assert len(completion) == 1 and completion[0]["passed"] is True
            result = completion[0]
            assert result["cases"] == result["actual_complete_constructor_calls"] == CASES
            assert result["complete_real_object_outputs_written"]
            assert result["input_candidates_and_config_unchanged"]
            assert len(result["selection_kind_counts"]) == 3 and all(n > 0 for n in result["selection_kind_counts"])
            assert sum(result["selection_kind_counts"]) == CASES
            assert result["frames_over_one_mib"] == 5
            assert result["largest_source_frame_bytes"] == 2_100_043
            native_cases = CASES if mode == "native" else 0
            assert result["actual_native_capture_calls"] == native_cases
            assert result["actual_native_constructor_calls"] == native_cases
            assert result["actual_native_total_calls"] == 2 * native_cases
            assert result["actual_native_total_counter_installed"] == (mode == "native")
            assert sum(1 for _ in answer.open("rb")) == CASES
            outputs[name] = track(report, answer)
            report.setdefault("complete_model_profiles", {})[name] = {
                "binary": identity(binary), "output": outputs[name], "completion": result,
                "source_kind": kind, "rust_options": options,
                "actual_dependency_profile": "Actual captured Cargo dev dependencies for this default/native feature closure.",
                "warning_path_remapping": "Complete package paths remapped to the same source spelling; actual warning event names, targets and fields retained.",
                "native_link_counter": mode == "native",
                "counter_forwards_all_six_arguments_to_unchanged_real_symbol": mode == "native",
            }
    reference = Path(outputs["original-checked"]["path"])
    comparisons = {}
    for name, row in outputs.items():
        with reference.open("rb") as left, Path(row["path"]).open("rb") as right:
            for index in range(CASES):
                a, b = left.readline(), right.readline()
                assert a and b and a == b, (name, index, "complete ModelInfo/config/warning output differs")
            assert not left.read(1) and not right.read(1)
        comparisons[name] = {"equal_bytes": True, "records": CASES, "sha256": row["sha256"]}
    report["complete_byte_comparisons"] = comparisons
    report["original_rust_lookup_executed"] = True
    report["current_default_and_native_lookup_executed"] = True
    report["actual_native_typed_boundary_calls"] = sum(
        row["completion"]["actual_native_total_calls"] for row in report["complete_model_profiles"].values())
    assert report["actual_native_typed_boundary_calls"] == 4 * CASES
    return reference
