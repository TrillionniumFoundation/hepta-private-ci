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

def capture_dependencies(work, library, rustc, cargo, report, base):
    wrapper = work / "capture-cache-rustc.py"
    wrapper.write_text(
        "#!" + os.path.realpath(os.sys.executable) + "\n"
        "import json,os,sys\nfrom pathlib import Path\n"
        "args=sys.argv[2:]\n"
        "if '--crate-name' in args and args[args.index('--crate-name')+1]=='codex_models_manager':\n"
        " externs=dict(args[i+1].split('=',1) for i,v in enumerate(args) if v=='--extern')\n"
        " with Path(os.environ['HIA_MODEL_CACHE_CAPTURE']).open('x') as stream:\n"
        "  json.dump({'compiler':sys.argv[1],'argv':args,'externs':externs},stream,indent=2)\n"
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
        units = [row for line in output.read_text().splitlines()
                 if (row := json.loads(line)).get("reason") == "compiler-artifact"]
        capture = json.loads(capture_path.read_bytes())
        assert Path(capture["compiler"]).resolve() == rustc.resolve()
        assert ('feature="hia-native"' in capture["argv"]) == (mode == "native")
        names = DIRECT_DEPENDENCIES | ({"codex_utils_hia_native"} if mode == "native" else set())
        assert names <= set(capture["externs"])
        linked = {}
        for name in sorted(names):
            metadata = capture["externs"][name]
            matches = [unit for unit in units
                       if unit["target"]["name"] == name and metadata in unit["filenames"]]
            assert len(matches) == 1, (name, metadata)
            libraries = [Path(p) for p in matches[0]["filenames"] if p.endswith(".rlib")]
            assert len(libraries) == 1, name
            linked[name] = track(report, libraries[0])
            track(report, Path(metadata))
        searches = [capture["argv"][i + 1] for i, value in enumerate(capture["argv"]) if value == "-L"]
        versions[mode] = dict(dependencies=linked, library_searches=searches,
                              compiler_capture=track(report, capture_path),
                              actual_dependency_profiles=[
                                  dict(package_id=u["package_id"], name=u["target"]["name"],
                                       features=u["features"], profile=u["profile"])
                                  for u in units if u["target"]["name"] in names])
    for name in DIRECT_DEPENDENCIES:
        assert versions["default"]["dependencies"][name] == versions["native"]["dependencies"][name], name
    report["actual_cargo_dependencies"] = versions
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
    for kind in ("original", "current-default", "current-native"):
        mode = "native" if kind == "current-native" else "default"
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
            if mode == "native":
                argv += ["--cfg", 'feature="hia-native"', "-L", "native=" + str(library)]
                track(report, library / "libcodex_hia_model_cache_freshness.a")
            argv += [sources["original" if kind == "original" else "current"], "-o", binary]
            command(argv, work, "compile-" + name, report, environment, timeout=300)
            track(report, binary)
            symbols = command(["nm", "--defined-only", "--extern-only", binary], work,
                              "symbols-" + name, report, environment, timeout=30).read_text()
            present = re.search(r"\bT codex_hia_model_cache_freshness$", symbols, re.MULTILINE) is not None
            assert present == (mode == "native"), name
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
                "actual_dependency_profile": "same captured Cargo dev units; native bridge added only to native",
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
    return reference
