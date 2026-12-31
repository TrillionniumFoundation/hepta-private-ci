"""Build the actual model-cache owner with captured real Cargo dependencies."""
import json
import os
from pathlib import Path
import re

from model_cache_freshness_common import ROOT, command, identity, track

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/model_cache_freshness"
REFERENCE_REVISION = "518f21957f4c511126dfc9954b6175aaa822a3ce"
REFERENCE_TREE = "a5ed420cb8d9ba05016f1d85ad9eaa6715113ce1"
PROFILES = {
    "checked": ["-C", "opt-level=0", "-C", "overflow-checks=yes", "-C", "debug-assertions=yes"],
    "optimized": ["-C", "opt-level=3", "-C", "overflow-checks=no", "-C", "debug-assertions=no"],
}
DIRECT_DEPENDENCIES = {"codex_protocol", "codex_utils_time", "serde", "serde_json", "tokio", "tracing"}
WORKSPACE_CRATES = {
    "codex_models_manager": "models-manager/src/lib.rs",
    "codex_protocol": "protocol/src/lib.rs",
    "codex_utils_time": "utils/time/src/lib.rs",
}
NATIVE_DEPENDENCY_FEATURES = {
    "model-cache-freshness", "model-metadata-lookup", "timestamp-deadline",
    "timestamp-validation", "timestamp-arithmetic", "timestamp-epoch",
    "timestamp-format", "timestamp-calendar",
}
# Cargo reports the empty default feature and shared bridge switch separately
# from the eight features that each produce a static HIA archive.
NATIVE_CARGO_FEATURES = NATIVE_DEPENDENCY_FEATURES | {"default", "hia-native"}

def captured_metadata(capture, name):
    args = capture["argv"]
    assert args.count("--crate-name") == args.count("--out-dir") == 1
    assert args[args.index("--crate-name") + 1] == name
    suffixes = [args[i + 1].removeprefix("extra-filename=")
                for i, arg in enumerate(args[:-1])
                if arg == "-C" and args[i + 1].startswith("extra-filename=")]
    assert len(suffixes) == 1 and re.fullmatch(r"-[0-9a-f]+", suffixes[0])
    return str(Path(args[args.index("--out-dir") + 1]) / ("lib" + name + suffixes[0] + ".rmeta"))

def resolved_unit(units, name, metadata):
    matches = [unit for unit in units
               if unit["target"]["name"] == name and metadata in unit["filenames"]]
    assert len(matches) == 1, (name, metadata)
    assert len([p for p in matches[0]["filenames"] if p.endswith(".rlib")]) == 1
    return matches[0]

def comparable_workspace_flags(capture, name, mode, version, native_searches):
    """Remove only the captured feature edge and its verified native link paths."""
    args, normalized, externs = capture["argv"], [], []
    seen = {"metadata": 0, "extra-filename": 0, "feature": 0, "bridge": 0, "time": 0}
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("-C", "--extern", "--cfg", "-L"):
            value = args[index + 1]
            index += 2
            if arg == "-C" and value.split("=", 1)[0] in ("metadata", "extra-filename"):
                key, fingerprint = value.split("=", 1)
                assert re.fullmatch(r"-?[0-9a-f]+", fingerprint)
                seen[key] += 1
                continue
            if arg == "--extern":
                dependency, metadata = value.split("=", 1)
                externs.append((dependency, metadata))
                if dependency == "codex_utils_time":
                    assert name == "codex_protocol" and metadata == version["compiler_externs"][dependency]
                    seen["time"] += 1
                    value = dependency + "=<admitted-time-unit>"
                elif dependency == "codex_utils_hia_native":
                    assert name == "codex_utils_time" and mode == "native"
                    assert metadata == version["compiler_externs"][dependency]
                    seen["bridge"] += 1
                    continue
            if arg == "--cfg" and value == 'feature="hia-native"':
                assert name == "codex_utils_time" and mode == "native"
                seen["feature"] += 1
                continue
            if arg == "-L" and value in native_searches:
                assert mode == "native"
                continue
            normalized.extend((arg, value))
        else:
            normalized.append(arg)
            index += 1
    assert len(externs) == len(dict(externs)) and dict(externs) == capture["externs"]
    assert seen == {"metadata": 1, "extra-filename": 1,
                    "feature": int(name == "codex_utils_time" and mode == "native"),
                    "bridge": int(name == "codex_utils_time" and mode == "native"),
                    "time": int(name == "codex_protocol")}, (name, mode, seen)
    return normalized

def admit_dependency_graph(versions):
    """Keep shared dependencies exact and prove the one native Timestamp edge."""
    assert set(versions) == {"default", "native"}
    for mode, version in versions.items():
        names = DIRECT_DEPENDENCIES | ({"codex_utils_hia_native"} if mode == "native" else set())
        assert set(version["dependencies"]) == set(version["dependency_units"]) == names
        for name in names:
            files = version["dependency_units"][name]["filenames"]
            assert version["compiler_externs"][name] in files
            assert version["dependencies"][name]["path"] in files
        assert set(version["workspace_compilations"]) == set(WORKSPACE_CRATES)
        for name, relative in WORKSPACE_CRATES.items():
            item = version["workspace_compilations"][name]
            capture, unit = item["capture"], item["unit"]
            pairs = [capture["argv"][i + 1].split("=", 1) for i, arg in enumerate(capture["argv"])
                     if arg == "--extern"]
            assert len(pairs) == len(dict(pairs)) and dict(pairs) == capture["externs"]
            assert capture["cwd"] == str(ROOT / "codex-rs")
            sources = [arg for arg in capture["argv"] if not arg.startswith("-") and arg.endswith(".rs")]
            assert len(sources) == 1 and (Path(capture["cwd"]) / sources[0]).resolve() == ROOT / "codex-rs" / relative
            assert unit["target"]["src_path"] == str(ROOT / "codex-rs" / relative)
            expected = ["hia-native"] if mode == "native" and name != "codex_protocol" else []
            assert unit["features"] == expected, (name, mode, unit["features"])
            assert ('feature="hia-native"' in capture["argv"]) == bool(expected)
            metadata = captured_metadata(capture, name)
            assert metadata in unit["filenames"]
            if name != "codex_models_manager":
                assert metadata == version["compiler_externs"][name]
                assert unit == version["dependency_units"][name]
        manager = version["workspace_compilations"]["codex_models_manager"]["capture"]
        assert manager["externs"] == version["compiler_externs"]
    default, native = versions["default"], versions["native"]
    for name in DIRECT_DEPENDENCIES - {"codex_protocol", "codex_utils_time"}:
        assert default["dependencies"][name] == native["dependencies"][name], name
        for field in ("package_id", "target", "features", "profile"):
            assert default["dependency_units"][name][field] == native["dependency_units"][name][field], (name, field)
    for name in WORKSPACE_CRATES:
        left, right = (versions[mode]["workspace_compilations"][name] for mode in ("default", "native"))
        assert left["source"] == right["source"]
        assert left["capture"]["compiler"] == right["capture"]["compiler"]
        for field in ("package_id", "target", "profile"):
            assert left["unit"][field] == right["unit"][field], (name, field)
    assert native["dependency_units"]["codex_utils_hia_native"]["features"] == sorted(NATIVE_CARGO_FEATURES)
    searches = set(native["native_library_searches"])
    assert searches and default["native_library_searches"] == []
    for name in ("codex_utils_time", "codex_protocol"):
        flags = [comparable_workspace_flags(versions[mode]["workspace_compilations"][name]["capture"],
                                           name, mode, versions[mode], searches)
                 for mode in ("default", "native")]
        assert flags[0] == flags[1], (name, "unexplained compiler or dependency change")
    return {"shared_dependencies_identical": sorted(DIRECT_DEPENDENCIES - {"codex_protocol", "codex_utils_time"}),
            "native_feature_edge": "codex_utils_time/hia-native",
            "propagated_dependency": "codex_protocol -> codex_utils_time",
            "complete_compiler_flags_compared": ["codex_utils_time", "codex_protocol"]}

def capture_dependencies(work, library, rustc, cargo, report, base):
    wrapper = work / "capture-cache-rustc.py"
    wrapper.write_text(
        "#!" + os.path.realpath(os.sys.executable) + "\n"
        "import json,os,sys\nfrom pathlib import Path\n"
        "args=sys.argv[2:]\n"
        "name=args[args.index('--crate-name')+1] if '--crate-name' in args else None\n"
        "if name in ('codex_models_manager','codex_protocol','codex_utils_time'):\n"
        " rows=[args[i+1].split('=',1) for i,v in enumerate(args) if v=='--extern']\n"
        " externs=dict(rows);assert len(rows)==len(externs)\n"
        " path=Path(os.environ['HIA_MODEL_CACHE_CAPTURE'])\n"
        " if name!='codex_models_manager':path=path.with_name(path.stem+'-'+name+'.json')\n"
        " with path.open('x') as stream:\n"
        "  json.dump({'compiler':sys.argv[1],'cwd':os.getcwd(),'argv':args,'externs':externs},stream,indent=2)\n"
        "os.execv(sys.argv[1],sys.argv[1:])\n"
    )
    wrapper.chmod(0o755)
    track(report, wrapper)
    target = work / "cargo-target"
    assert not target.exists()
    versions = {}
    for mode in ("default", "native"):
        env = base.copy()
        for key in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
            env.pop(key, None)
        capture_path = work / ("compiler-" + mode + ".json")
        env.update(RUSTC=str(rustc), RUSTC_WORKSPACE_WRAPPER=str(wrapper),
                   HIA_MODEL_CACHE_CAPTURE=str(capture_path), CARGO_TARGET_DIR=str(target))
        argv = [cargo, "build", "--locked", "--offline", "-p", "codex-models-manager",
                "--lib", "--target-dir", target, "--message-format=json"]
        if mode == "native":
            env["CODEX_HIA_NATIVE_LIB_DIR"] = str(library)
            argv += ["--features", "hia-native"]
        else:
            env.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
        output = command(argv, work, "cargo-" + mode, report, env, timeout=1800)
        track(report, output)
        messages = [json.loads(line) for line in output.read_text().splitlines()]
        units = [row for row in messages if row.get("reason") == "compiler-artifact"]
        capture = json.loads(capture_path.read_bytes())
        assert Path(capture["compiler"]).resolve() == rustc.resolve()
        assert ('feature="hia-native"' in capture["argv"]) == (mode == "native")
        names = DIRECT_DEPENDENCIES | ({"codex_utils_hia_native"} if mode == "native" else set())
        assert names <= set(capture["externs"])
        linked, selected = {}, {}
        for name in sorted(names):
            metadata = capture["externs"][name]
            selected[name] = resolved_unit(units, name, metadata)
            libraries = [Path(p) for p in selected[name]["filenames"] if p.endswith(".rlib")]
            linked[name] = track(report, libraries[0])
            track(report, Path(metadata))
        workspace = {}
        for name, relative in WORKSPACE_CRATES.items():
            path = capture_path if name == "codex_models_manager" else capture_path.with_name(capture_path.stem + "-" + name + ".json")
            actual = json.loads(path.read_bytes())
            assert Path(actual["compiler"]).resolve() == rustc.resolve()
            unit = resolved_unit(units, name, captured_metadata(actual, name))
            workspace[name] = {"capture": actual, "capture_file": track(report, path), "unit": unit,
                               "source": track(report, ROOT / "codex-rs" / relative)}
        native_searches, native_link = [], None
        if mode == "native":
            candidates = [row for row in messages if row.get("reason") == "build-script-executed"
                          and row["package_id"] == selected["codex_utils_hia_native"]["package_id"]]
            assert len(candidates) == 1
            native_link = candidates[0]
            required = {"static=codex_hia_" + feature.replace("-", "_") for feature in NATIVE_DEPENDENCY_FEATURES}
            assert len(native_link["linked_libs"]) == len(required) and set(native_link["linked_libs"]) == required
            assert native_link["cfgs"] == [] and native_link["env"] == []
            out = Path(native_link["out_dir"]).resolve(strict=True)
            assert out.is_relative_to(target.resolve(strict=True))
            native_searches = sorted(set(native_link["linked_paths"]))
            assert native_searches == ["native=" + str(out)]
            for item in sorted(required):
                filename = "lib" + item.removeprefix("static=") + ".a"
                actual, admitted = track(report, out / filename), track(report, library / filename)
                assert all(actual[key] == admitted[key] for key in ("bytes", "sha256", "git_blob")), filename
        searches = [capture["argv"][i + 1] for i, value in enumerate(capture["argv"]) if value == "-L"]
        versions[mode] = dict(dependencies=linked, library_searches=searches,
                              dependency_units=selected, compiler_externs=capture["externs"],
                              workspace_compilations=workspace, native_library_searches=native_searches,
                              native_build_script=native_link,
                              compiler_capture=track(report, capture_path),
                              actual_dependency_profiles=[
                                  dict(package_id=u["package_id"], name=u["target"]["name"],
                                       features=u["features"], profile=u["profile"])
                                  for u in units if u["target"]["name"] in names])
    report["actual_cargo_dependencies"] = versions
    report["actual_cargo_dependency_graph"] = admit_dependency_graph(versions)
    return versions

def materialize(kind, work, original, report):
    directory = work / ("source-" + kind)
    directory.mkdir()
    cache_path = "codex-rs/models-manager/src/cache.rs"
    raw = original[cache_path] if kind == "original" else (ROOT / cache_path).read_bytes()
    suffix = (b"\npub(crate) fn oracle_is_fresh(entry: &ModelsCacheEntry, ttl: Duration) -> bool {\n"
              b"    entry.is_fresh(ttl)\n}\n")
    cache = directory / "cache.rs"
    cache.write_bytes(raw + suffix)
    assert cache.read_bytes().removesuffix(suffix) == raw
    files = [track(report, cache)]
    for name in ("clock.rs", "file_observer.rs", "numeric_reference.rs", "driver.rs"):
        source = FIXTURE / name
        destination = directory / ("main.rs" if name == "driver.rs" else name)
        destination.write_bytes(source.read_bytes())
        assert destination.read_bytes() == source.read_bytes()
        files.append(track(report, destination))
    if kind == "current":
        source = ROOT / "codex-rs/models-manager/src/hia_native_model_cache_freshness.rs"
        destination = directory / source.name
        destination.write_bytes(source.read_bytes())
        assert destination.read_bytes() == source.read_bytes()
        files.append(track(report, destination))
    report.setdefault("materialized_sources", {})[kind] = {
        "files": files, "complete_cache_source_prefix_unchanged": True,
        "only_private_method_access_function_appended": True,
        "clock_interposition_only_in_oracle_executable": True,
    }
    return directory / "main.rs"

def compile_and_execute(work, library, rustc, versions, original, inputs, report, environment):
    sources = {kind: materialize(kind, work, original, report) for kind in ("original", "current")}
    outputs = {}
    # Preserve the six original configurations. The two additional historical
    # cache executions use the exact native dependency units with no cache bridge.
    for kind in ("original", "current-default", "original-native-dependencies", "current-native"):
        mode = "native" if kind in ("original-native-dependencies", "current-native") else "default"
        native_cache = kind == "current-native"
        dependencies = versions[mode]["dependencies"]
        for profile, options in PROFILES.items():
            name = kind + "-" + profile
            binary = work / name
            argv = [rustc, "--edition=2024", "--crate-type=bin",
                    "--crate-name", "model_cache_" + name.replace("-", "_"), *options]
            for dependency, item in sorted(dependencies.items()):
                argv += ["--extern", dependency + "=" + item["path"]]
            directories = sorted({str(Path(item["path"]).parent) for item in dependencies.values()})
            for directory in directories:
                argv += ["-L", "dependency=" + directory]
            for search in sorted(set(versions[mode]["library_searches"])):
                argv += ["-L", search]
            if native_cache:
                argv += ["--cfg", 'feature="hia-native"', "-L", "native=" + str(library)]
                track(report, library / "libcodex_hia_model_cache_freshness.a")
            argv += [sources["original" if kind in ("original", "original-native-dependencies") else "current"], "-o", binary]
            command(argv, work, "compile-" + name, report, environment, timeout=300)
            track(report, binary)
            symbols = command(["nm", "--defined-only", "--extern-only", binary], work,
                              "symbols-" + name, report, environment, timeout=30).read_text()
            present = re.search(r"\bT codex_hia_model_cache_freshness$", symbols, re.MULTILINE) is not None
            assert present == native_cache, name
            assert re.search(r"\bT clock_gettime$", symbols, re.MULTILINE), "real clock interposition not linked"
            answer = work / (name + ".jsonl")
            stdout = command([binary, inputs, answer, work / "case-files"], work,
                             "execute-" + name, report, environment, timeout=60)
            completion = [json.loads(line.split("=", 1)[1]) for line in stdout.read_text().splitlines()
                          if line.startswith("model_cache_whole_object=")]
            assert len(completion) == 1 and completion[0]["passed"] is True
            assert (completion[0]["cases"], completion[0]["whole_object_cases"],
                    completion[0]["numeric_reference_cases"]) == (1837, 744, 1093)
            assert completion[0]["actual_realtime_interposition_probed"]
            assert completion[0]["complete_real_object_outputs_written"]
            assert sum(1 for _ in answer.open("rb")) == 1837
            outputs[name] = track(report, answer)
            report.setdefault("complete_cache_profiles", {})[name] = {
                "binary": identity(binary), "output": outputs[name],
                "completion": completion[0], "source_kind": kind, "rust_options": options,
                "actual_dependency_profile": mode,
                "native_cache_bridge_enabled": native_cache,
            }
    reference = Path(outputs["original-checked"]["path"])
    comparisons = {}
    for name, row in outputs.items():
        with reference.open("rb") as left, Path(row["path"]).open("rb") as right:
            for index in range(1837):
                a, b = left.readline(), right.readline()
                assert a and b and a == b, (name, index, "complete object/file/clock output differs")
            assert not left.read(1) and not right.read(1)
        comparisons[name] = {"equal_bytes": True, "records": 1837, "sha256": row["sha256"]}
    report["complete_byte_comparisons"] = comparisons
    report["original_rust_cache_executed"] = True
    report["current_default_and_native_cache_executed"] = True
    report["original_cache_with_native_dependencies_executed"] = True
    return reference
