"""Compile whole original and current Time crates with actual Cargo dependencies."""
import json
import os
from pathlib import Path
import re
import tomllib

from timestamp_format_common import ROOT, command, identity, track

FIXTURE = Path(__file__).resolve().parent / "fixtures/timestamp_format"
REFERENCE_REVISION = "faeaaa0a547b3cbaa9962f65a6d2649db497f6ae"
REFERENCE_TREE = "064aa956e6d18f1e0ba6021ede8daf084396daaa"
PROFILES = {
    "checked": ["-C", "opt-level=0", "-C", "overflow-checks=yes", "-C", "debug-assertions=yes"],
    "optimized": ["-C", "opt-level=3", "-C", "overflow-checks=no", "-C", "debug-assertions=no"],
}
PACKAGE_PREFIX = "codex-rs/utils/time/"
NEW_PACKAGE_FILES = {
    PACKAGE_PREFIX + "src/hia_native_timestamp_calendar.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_calendar_tests.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_arithmetic.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_arithmetic_tests.rs",
    PACKAGE_PREFIX + "src/timestamp_arithmetic_tests.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_epoch.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_epoch_tests.rs",
    PACKAGE_PREFIX + "src/timestamp_epoch_tests.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_format.rs",
    PACKAGE_PREFIX + "src/hia_native_timestamp_format_tests.rs",
}
CASES = 562086

def capture_dependencies(work, library, rustc, cargo, report, base):
    wrapper = work / "capture-format-rustc.py"
    wrapper.write_text(
        "#!" + os.path.realpath(os.sys.executable) + "\n"
        "import json,os,sys\nfrom pathlib import Path\n"
        "args=sys.argv[2:]\n"
        "if '--crate-name' in args and args[args.index('--crate-name')+1]=='codex_utils_time':\n"
        " externs=dict(args[i+1].split('=',1) for i,v in enumerate(args) if v=='--extern')\n"
        " environment={k:v for k,v in os.environ.items() if k.startswith('CARGO_PKG_') or k in ('CARGO_MANIFEST_DIR','CARGO_MANIFEST_PATH','OUT_DIR')}\n"
        " with Path(os.environ['HIA_TIMESTAMP_FORMAT_CAPTURE']).open('x') as stream:\n"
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
    unix = package["target"]["cfg(unix)"]["dependencies"]
    assert set(unix) == {"iana-time-zone", "tz-rs"} and unix["tz-rs"] == "=0.7.3"
    all_names |= {"iana_time_zone", "tz"}
    assert all_names == {"serde", "time", "iana_time_zone", "tz", "codex_utils_hia_native"}
    target = work / "cargo-target"
    assert not target.exists()
    versions = {}
    for mode in ("default", "native"):
        env = base.copy()
        for key in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
            env.pop(key, None)
        capture_path = work / ("compiler-" + mode + ".json")
        env.update(RUSTC=str(rustc), RUSTC_WORKSPACE_WRAPPER=str(wrapper),
                   HIA_TIMESTAMP_FORMAT_CAPTURE=str(capture_path), CARGO_TARGET_DIR=str(target),
                   CARGO_BUILD_JOBS="2", CODEX_HIA_TOOLCHAIN_JSON=str(ROOT / "hia/toolchain.json"))
        argv = [cargo, "build", "--locked", "--offline", "-p", "codex-utils-time",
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
            if unit["target"]["name"] == "codex_utils_time":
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
    directory = work / ("source-" + kind) / "utils-time"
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
    driver = FIXTURE / "driver.rs.txt"
    track(report, driver)
    rows = []
    for path in sorted(paths):
        raw = original[path] if kind == "original" else (ROOT / path).read_bytes()
        suffix = b"\n" + driver.read_bytes() if path == PACKAGE_PREFIX + "src/lib.rs" else b""
        destination = directory / path.removeprefix(PACKAGE_PREFIX)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw + suffix)
        assert destination.read_bytes() == raw + suffix
        assert destination.read_bytes()[:len(raw)] == raw
        rows.append(dict(source_path=path, source_bytes=len(raw),
                         appended_bytes=len(suffix), materialized=track(report, destination)))
    report.setdefault("materialized_sources", {})[kind] = {
        "files": rows, "complete_time_package": True,
        "complete_production_source_prefixes_unchanged": True,
        "only_fixed_test_driver_appended": True,
        "no_business_implementation_recreated": True,
    }
    return directory


def read_responses(path, cases):
    """Read every framed answer; no calendar or formatting result is synthesized here."""
    import struct
    accepted = refused = 0
    sizes = {}
    with Path(path).open("rb") as stream:
        for index in range(cases):
            head = stream.read(4)
            assert len(head) == 4, (path, index, "missing result length")
            size = struct.unpack("<I", head)[0]
            if size == 0xffffffff:
                refused += 1
                continue
            assert 65 <= size <= 102, (path, index, size)
            reply = stream.read(size)
            assert len(reply) == size
            words = struct.unpack("<8Q", reply[:64])
            assert words[0] == 1 and 1 <= words[1] <= 9
            assert words[6] == len(reply[64:]) and words[7] == size
            assert reply[64:].isascii()
            sizes[size] = sizes.get(size, 0) + 1
            accepted += 1
        assert stream.read(1) == b"", (path, "unexpected trailing answers")
    assert (accepted, refused) == (511164, 50922)
    return dict(records=cases, accepted=accepted, refused=refused, response_lengths=sizes)

def compile_and_execute(work, library, rustc, versions, original, inputs, report, environment):
    sources = {kind: materialize(kind, work, original, report) for kind in ("original", "current")}
    outputs = {}
    expected_seeds = FIXTURE / "year-seeds.tsv"
    track(report, expected_seeds)
    for kind in ("original", "current-default", "current-native"):
        mode = "native" if kind == "current-native" else "default"
        dependencies = versions[mode]["dependencies"]
        directory = sources["original" if kind == "original" else "current"]
        for profile, options in PROFILES.items():
            name = kind + "-" + profile
            binary = work / name
            argv = [rustc, "--edition=2024", "--crate-type=bin", "--crate-name",
                    "codex_utils_time", *options,
                    "--remap-path-prefix=" + str(directory) + "=codex-rs/utils/time"]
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
                         "-C", "link-arg=-Wl,--wrap=codex_hia_timestamp_format"]
                track(report, library / "libcodex_hia_timestamp_format.a")
            argv += [directory / "src/lib.rs", "-o", binary]
            env = environment.copy()
            env.update(versions[mode]["cargo_package_environment"])
            env["CARGO_MANIFEST_DIR"] = str(directory)
            env["CARGO_MANIFEST_PATH"] = str(directory / "Cargo.toml")
            command(argv, work, "compile-" + name, report, env, timeout=300)
            track(report, binary)
            symbols = command(["nm", "--defined-only", "--extern-only", binary], work,
                              "symbols-" + name, report, env, timeout=30).read_text()
            for symbol in ("codex_hia_timestamp_format", "__wrap_codex_hia_timestamp_format"):
                present = re.search(r"\bT " + symbol + r"$", symbols, re.MULTILINE) is not None
                assert present == (mode == "native"), (name, symbol)
            seeds = work / (name + ".year-seeds.tsv")
            seed_stdout = command([binary, "years", seeds], work, "years-" + name,
                                  report, env, timeout=60)
            completions = [json.loads(line.split("=", 1)[1]) for line in seed_stdout.read_text().splitlines()
                           if line.startswith("timestamp_format_years=")]
            assert completions == [dict(passed=True, records=290, formatter_calls=0)]
            assert seeds.read_bytes() == expected_seeds.read_bytes()
            answer = work / (name + ".responses.bin")
            observation = work / (name + ".observations.tsv")
            stdout = command([binary, "format", inputs, answer, observation], work, "execute-" + name,
                             report, env, timeout=60)
            completions = [json.loads(line.split("=", 1)[1]) for line in stdout.read_text().splitlines()
                           if line.startswith("timestamp_format_whole=")]
            assert len(completions) == 1 and completions[0]["passed"] is True
            result = completions[0]
            assert (result["cases"], result["accepted"], result["refused"]) == (CASES, 511164, 50922)
            expected_operations = report["complete_input_manifest"]["operations"]
            assert result["operations"] == [0] + [expected_operations[str(i)] for i in range(1, 10)]
            assert result["auto_compatibility_calls"] > 0
            assert result["debug_calls"] == result["serde_collect_str_calls"] == result["accepted"]
            assert result["actual_formatting_calls"] == (
                result["accepted"] + result["auto_compatibility_calls"]
                + result["debug_calls"] + result["serde_collect_str_calls"])
            semantic_counts = {key: result[key] for key in (
                "accepted", "refused", "auto_compatibility_calls", "debug_calls",
                "serde_collect_str_calls", "actual_formatting_calls")}
            assert report.setdefault("actual_formatting_counts", semantic_counts) == semantic_counts
            assert result["native_calls"] == (result["actual_formatting_calls"] if mode == "native" else 0)
            assert result["native_counter_installed"] == (mode == "native")
            decoded = read_responses(answer, CASES)
            assert sum(1 for _ in observation.open("rb")) == CASES
            outputs[name] = dict(responses=track(report, answer), observations=track(report, observation),
                                 year_seeds=track(report, seeds))
            report.setdefault("complete_timestamp_profiles", {})[name] = {
                "binary": identity(binary), "outputs": outputs[name], "completion": result,
                "source_kind": kind, "rust_options": options, "decoded_responses": decoded,
                "actual_dependency_profile": "Actual captured Cargo dev dependency closure for this default/native feature mode.",
                "native_link_counter": mode == "native",
                "counter_forwards_all_six_arguments_to_unchanged_real_symbol": mode == "native",
            }
    comparisons = {}
    for name, row in outputs.items():
        comparisons[name] = {}
        for kind in ("responses", "observations", "year_seeds"):
            reference = Path(outputs["original-checked"][kind]["path"])
            actual = Path(row[kind]["path"])
            with reference.open("rb") as left, actual.open("rb") as right:
                while True:
                    a, b = left.read(65536), right.read(65536)
                    assert a == b, (name, kind, "complete original Timestamp output differs")
                    if not a:
                        break
            comparisons[name][kind] = {
                "equal_bytes": True, "records": 290 if kind == "year_seeds" else CASES,
                "sha256": row[kind]["sha256"]}
    report["complete_byte_comparisons"] = comparisons
    report["original_rust_format_executed"] = True
    report["current_default_and_native_format_executed"] = True
    report["actual_native_typed_boundary_calls"] = sum(
        row["completion"]["native_calls"] for row in report["complete_timestamp_profiles"].values())
    assert report["actual_native_typed_boundary_calls"] == (
        2 * report["actual_formatting_counts"]["actual_formatting_calls"])
    return Path(outputs["original-checked"]["responses"]["path"])
