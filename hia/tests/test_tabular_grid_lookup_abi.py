"""Current-build complete tabular lookup ABI and original Rust differential."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "hia/tests/fixtures/tabular_grid_lookup"
ORIGINAL_PROOF_SHA256 = '6e3637d4142c8e727efb28a7b41e23ae305f6aa78e9a8cb03a592fd4ac79fd39'
RAW_GATE_SHA256 = "07d9759049299ffa62c70bd3caac597286d4ba0d3a3f3fabb1010f2c30f86c94"
SCALAR_GATE_SHA256 = "ae3b35b5661a8b2f37ace5f93ceec4c472e8d26d9b85ea8b3b5f92913cb1463b"


def require(value, message):
    if not value:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bind_input(bindings, path, expected=None):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    actual = digest(raw)
    require(expected is None or actual == expected, "fixed input differs: " + str(path))
    require(str(path) not in bindings or bindings[str(path)] == actual,
            "admitted input changed before reuse: " + str(path))
    bindings[str(path)] = actual
    return raw


def identity(path):
    raw = Path(path).read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def rust_function(raw, marker):
    require(raw.count(marker) == 1, "one bound Rust function required")
    start = raw.index(marker)
    first = raw.index(b"{", start)
    depth, end = 1, first + 1
    while depth:
        require(end < len(raw), "complete bound Rust function required")
        depth += (raw[end] == ord("{")) - (raw[end] == ord("}"))
        end += 1
    return raw[start:end]


def derive_original_fragments(sources):
    """Select unchanged original source bytes; wrap only names/impl context."""
    require(set(sources) == {"bounded.rs", "identity.rs", "fixed.rs",
                             "digest.rs", "learned.rs", "loaded.rs"},
            "exact frozen original source inventory required")

    def original_struct(source, name):
        marker = ("pub struct " + name + " {").encode()
        require(source.count(marker) == 1, "one original structure required")
        start = source.index(marker)
        prefix = b"#[derive(Clone, Debug, Eq, PartialEq)]\n"
        require(source[start - len(prefix):start] == prefix,
                "original structure derives differ")
        return prefix + rust_function(source, marker)

    loaded, learned, digest_source = (sources["loaded.rs"], sources["learned.rs"],
                                      sources["digest.rs"])
    predict = rust_function(loaded, b"pub fn predict(")
    fragments = {
        "original_fragments/predict_impl.rs": b"impl LoadedTabularOperatorV1 {\n"
            + predict.replace(b"predict(", b"predict_original(", 1) + b"\n}\n",
        "original_fragments/validator.rs":
            rust_function(learned, b"pub(crate) fn validate_tabular_artifact(") + b"\n",
        "original_fragments/round_ratio.rs":
            rust_function(learned, b"fn round_ratio(") + b"\n",
        "original_fragments/encoder.rs":
            rust_function(loaded, b"pub fn encode_tabular_payload_v1(") + b"\n",
        "original_fragments/put_id.rs":
            rust_function(loaded, b"fn put_id(") + b"\n",
        "original_fragments/tabular_types.rs": b"\n".join([
            original_struct(learned, name) for name in
            ("TabularOperatorCellV1", "TabularOperatorArtifactV1",
             "TabularOperatorPredictionV1")
        ] + [original_struct(loaded, "LoadedTabularOperatorV1")]) + b"\n",
    }
    representation = (
        b"#[derive(Clone, Copy, Eq, Hash, Ord, PartialEq, PartialOrd)]\n"
        b"pub struct Digest32([u8; 32]);")
    zero = b"pub const ZERO: Self = Self([0; 32]);"
    require(digest_source.count(representation) == digest_source.count(zero) == 1,
            "original digest representation/constant differ")
    methods = (b"pub const fn from_array(", b"pub const fn as_array(",
               b"pub const fn into_array(", b"pub fn is_zero(")
    fragments["original_fragments/digest_values.rs"] = (
        b"use std::fmt;\n" + representation + b"\nimpl Digest32 {\n" + zero + b"\n"
        + b"\n".join(rust_function(digest_source, marker) for marker in methods)
        + b"\n}\n" + rust_function(digest_source, b"impl fmt::Debug for Digest32 {")
        + b"\n" + rust_function(digest_source, b"impl fmt::Display for Digest32 {")
        + b"\n")
    return fragments


def admit_original_reference(bindings):
    require(isinstance(ORIGINAL_PROOF_SHA256, str) and len(ORIGINAL_PROOF_SHA256) == 64,
            "original Rust reference proof has not been frozen")
    proof = json.loads(bind_input(bindings, FIXTURES / "original-reference.json",
                                  ORIGINAL_PROOF_SHA256))
    require(proof["schema"] == "codex.hia.tabular-grid.original-rust-reference.v3"
            and proof["historical_qualification_transferred"] is False,
            "original reference proof schema differs")
    gates = {"scalar_gate.py", "raw_gate.py", "tail_gate.py"}
    drivers = {"original_lookup.rs", "original_types.rs", "lookup_common.rs", "fixture.rs"}
    for key, names in (("files", gates), ("driver_sources", drivers)):
        require({row["path"] for row in proof[key]} == names
                and len(proof[key]) == len(names), "exact current fixture set")
        for row in proof[key]:
            require(set(row) == {"path", "bytes", "sha256"}, "current fixture fields differ")
            raw = bind_input(bindings, FIXTURES / row["path"], row["sha256"])
            require(len(raw) == row["bytes"], "current fixture length differs")
    sources = {}
    rows = proof["retained_original_source_files"]
    require(len(rows) == 6, "exact original frozen file count")
    for row in rows:
        require(row["source_revision"] == "1f68ac4ac23b8b7a0b292f3a8f0a730066bd3bea",
                "receiving original revision differs")
        path = Path(row["fixture"])
        require(not path.is_absolute() and ".." not in path.parts
                and path.name.endswith(".rs.txt"), "frozen Rust source data required")
        raw = bind_input(bindings, ROOT / path, row["sha256"])
        require(len(raw) == row["bytes"], "original source length differs")
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == row["git_blob"], "original source Git blob differs")
        name = Path(row["source_path"]).name
        require(name not in sources, "duplicate original source basename")
        sources[name] = raw
    fragments = derive_original_fragments(sources)
    expected = proof["generated_original_fragments"]
    require(len(expected) == len(fragments)
            and {row["path"] for row in expected} == set(fragments),
            "exact original fragment inventory required")
    for row in expected:
        require(set(row) == {"path", "bytes", "sha256"}, "original fragment fields differ")
        raw = fragments[row["path"]]
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"],
                "exact original fragment identity differs")
    original = rust_function(sources["loaded.rs"], b"pub fn predict(")
    require(len(original) == proof["original_predict"]["bytes"]
            and digest(original) == proof["original_predict"]["sha256"],
            "original complete prediction changed")
    current = rust_function(bind_input(bindings,
        ROOT / "codex-rs/hepta-bellman-operator/src/loaded.rs"), b"pub fn predict(")
    first = original.index(b"{") + 1
    require(current[:first] == original[:first], "prediction signature changed")
    marker = b"        let index = self\n"
    require(original.count(marker) == 1, "one original Rust lookup required")
    tail = original[original.index(marker):]
    require(current.endswith(tail) and current.count(tail) == 1
            and b'#[cfg(not(feature = "hia-native"))]\n' + tail in current,
            "retained default search and complete prediction differ")
    return proof


def materialize_original_reference(directory, proof, report, bindings):
    """Create a private, exact source tree; never mutate repository fixtures."""
    root = directory / "source"
    root.mkdir(mode=0o700)
    restored, drivers, derived = [], [], []
    sources = {}

    def write(relative, data, expected):
        relative = Path(relative)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "relative materialized source path required")
        target = root / relative
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        actual = bind_input(bindings, target, expected)
        require(actual == data, "materialized source differs")
        return identity(target)

    for row in proof["retained_original_source_files"]:
        data = bind_input(bindings, ROOT / row["fixture"], row["sha256"])
        require(len(data) == row["bytes"], "original source extent differs")
        name = Path(row["source_path"]).name
        require(name not in sources, "duplicate restored original source")
        sources[name] = data
        actual = write("original_sources/" + name, data, row["sha256"])
        restored.append({"source_fixture": row["fixture"],
                         "original_git_blob": row["git_blob"], **actual})
    for row in proof["driver_sources"]:
        data = bind_input(bindings, FIXTURES / row["path"], row["sha256"])
        require(len(data) == row["bytes"], "current driver extent differs")
        drivers.append({"source_fixture": row["path"],
                        **write(row["path"], data, row["sha256"])})
    fragments = derive_original_fragments(sources)
    require(set(fragments) == {row["path"] for row in proof["generated_original_fragments"]},
            "exact generated original fragment inventory required")
    for row in proof["generated_original_fragments"]:
        data = fragments[row["path"]]
        require(len(data) == row["bytes"] and digest(data) == row["sha256"],
                "derived original fragment differs")
        derived.append(write(row["path"], data, row["sha256"]))
    report["original_reference_materialization"] = {
        "source_root": str(root), "restored_original_sources": restored,
        "current_drivers": drivers, "derived_original_fragments": derived,
        "repository_fixture_bytes_changed": False,
    }
    return root


def command(report, bindings, directory, name, argv, env, timeout):
    stdout = directory / (name + ".stdout")
    stderr = directory / (name + ".stderr")
    row = {"name": name, "argv": argv, "timeout_seconds": timeout,
           "attempts": 1, "exit_code": None}
    report.setdefault("original_reference_build", []).append(row)
    try:
        with stdout.open("xb") as so, stderr.open("xb") as se:
            try:
                result = subprocess.run(argv, env=env, stdout=so, stderr=se, timeout=timeout)
                row["exit_code"] = result.returncode
            finally:
                so.flush()
                se.flush()
                os.fsync(so.fileno())
                os.fsync(se.fileno())
    finally:
        for label, path in (("stdout", stdout), ("stderr", stderr)):
            raw = bind_input(bindings, path)
            row[label] = {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}
    require(type(row["exit_code"]) is int and row["exit_code"] == 0,
            "original reference command failed: " + row["name"])
    return stdout.read_bytes()


def compile_original_references(args, report, bindings):
    proof = admit_original_reference(bindings)
    directory = args.report.parent / (args.report.stem + "-original-rust")
    require(not directory.exists(), "new original-reference output required")
    directory.mkdir(mode=0o700)
    original_source_root = materialize_original_reference(directory, proof, report, bindings)
    env = dict(os.environ, RUSTUP_TOOLCHAIN="1.96.0", CARGO_NET_OFFLINE="true")
    requested = os.environ.get("HIA_ORACLE_RUSTC", "rustc")
    launcher = shutil.which(requested) or requested
    require(launcher is not None, "installed original Rust 1.96.0 is required")
    bind_input(bindings, Path(launcher))
    sysroot = command(report, bindings, directory, "rust-sysroot",
        [launcher, "--print", "sysroot"], env, 30).decode().splitlines()
    require(len(sysroot) == 1 and Path(sysroot[0]).is_absolute(), "one actual Rust sysroot")
    compiler = (Path(sysroot[0]) / "bin/rustc").resolve(strict=True)
    bind_input(bindings, compiler)
    version = command(report, bindings, directory, "rust-version",
                      [str(compiler), "--version"], env, 30)
    require(version.startswith(b"rustc 1.96.0 "), "original pinned Rust differs")
    report["original_reference_compiler"] = {"path": str(compiler),
        "sha256": bindings[str(compiler)], "version": version.decode().strip()}
    outputs = []
    for level in (0, 3):
        flags = [str(compiler), "--edition=2024", "-C", "opt-level=" + str(level),
                 "-C", "overflow-checks=on"]
        types = directory / ("libcodex_hepta_types_O" + str(level) + ".rlib")
        command(report, bindings, directory, "types-O" + str(level),
            flags + ["--crate-type=rlib", "--crate-name=codex_hepta_types",
                     str(original_source_root / "original_types.rs"), "-o", str(types)], env, 120)
        bind_input(bindings, types)
        output = directory / ("original_lookup_O" + str(level))
        command(report, bindings, directory, "lookup-O" + str(level),
            flags + ["--extern", "codex_hepta_types=" + str(types),
                     str(original_source_root / "original_lookup.rs"), "-o", str(output)], env, 120)
        bind_input(bindings, output)
        outputs.append(output)
        report.setdefault("built_original_reference_binaries", []).append(
            {"opt_level": level, **identity(output)})
    report["original_reference_projection"] = proof
    return outputs


def select_native_inputs(args, report, bindings):
    bind_input(bindings, Path(__file__).resolve())
    if args.library_dir is None:
        args.library = args.library.resolve(strict=True)
        bind_input(bindings, args.library)
        report["development_scope"] = "Isolated library; no complete build admission."
        return False
    require(args.symbol == "f0", "current-locked fixes the namespaced public symbol")
    directory = args.library_dir.resolve(strict=True)
    source = ROOT / "hia/tabular_grid_lookup.hepta"
    for path in (
        source, ROOT / "hia/tabular_grid_lookup.buffer_contract.json",
        ROOT / "codex-rs/utils/hia-native/src/tabular_grid_lookup.rs",
        ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
        ROOT / "codex-rs/hepta-bellman-operator/src/loaded_grid_lookup_native.rs",
        ROOT / "hia/tests/test_network_host_abi.py", ROOT / "hia/tests/toolchain_identity.py",
    ):
        bind_input(bindings, path)
    from test_network_host_abi import native_inputs
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    build_path = directory / "build.json"
    build = json.loads(bind_input(bindings, build_path, report["inputs"][str(build_path)]))
    component = build["modules"]["tabular_grid_lookup"]
    args.library = directory / "libcodex_hia_tabular_grid_lookup.so"
    bind_input(bindings, source, component["source_sha256"])
    bind_input(bindings, args.library, component["codex_link_abi"]["library_sha256"])
    args.symbol = "codex_hia_tabular_grid_lookup"
    report["public_native_symbol"] = args.symbol
    return True


def load_fixture(path, name, bindings, expected):
    bind_input(bindings, path, expected)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


QUALIFICATION_PATHS = (
    'codex-rs/hepta-bellman-operator/src/loaded.rs',
    'codex-rs/hepta-bellman-operator/src/learned.rs',
    'codex-rs/hepta-bellman-operator/src/loaded_tests.rs',
    'codex-rs/hepta-bellman-operator/src/learned_tests.rs',
    'codex-rs/hepta-bellman-operator/src/loaded_grid_lookup_native.rs',
    'codex-rs/hepta-bellman-operator/src/loaded_grid_lookup_native_tests.rs',
    'codex-rs/hepta-agentd/src/cognitive_ranker.rs',
    'codex-rs/hepta-agentd/src/cognitive_ranker_tests.rs',
    'codex-rs/hepta-agentd/src/cognitive_context_core.rs',
    'codex-rs/utils/hia-native/src/tabular_grid_lookup.rs',
    'hia/tests/test_tabular_grid_lookup_abi.py',
    'hia/tests/fixtures/tabular_grid_lookup/original-reference.json',
    'hia/tests/fixtures/tabular_grid_lookup/scalar_gate.py',
    'hia/tests/fixtures/tabular_grid_lookup/raw_gate.py',
    'hia/tests/fixtures/tabular_grid_lookup/tail_gate.py',
    'hia/tests/fixtures/tabular_grid_lookup/original_lookup.rs',
    'hia/tests/fixtures/tabular_grid_lookup/original_types.rs',
    'hia/tests/fixtures/tabular_grid_lookup/lookup_common.rs',
    'hia/tests/fixtures/tabular_grid_lookup/fixture.rs',
    'hia/tests/fixtures/tabular_grid_lookup/original_sources/bounded.rs.txt',
    'hia/tests/fixtures/tabular_grid_lookup/original_sources/identity.rs.txt',
    'hia/tests/fixtures/tabular_grid_lookup/original_sources/fixed.rs.txt',
    'hia/tests/fixtures/tabular_grid_lookup/original_sources/digest.rs.txt',
    'hia/tests/fixtures/tabular_grid_lookup/original_sources/learned.rs.txt',
    'hia/tests/fixtures/tabular_grid_lookup/original_sources/loaded.rs.txt',
)


def admit_current_sources(report, bindings):
    contract = json.loads(bind_input(bindings, ROOT / "hia/tabular_grid_lookup.buffer_contract.json"))
    source = bind_input(bindings, ROOT / "hia/tabular_grid_lookup.hepta", contract["source_sha256"])
    require(len(source) == contract["source_bytes"], "receiving grid source length differs")
    rows = contract.get("qualification_sources")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "receiving grid qualification source inventory differs")
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        data = bind_input(bindings, path, row["sha256"])
        require(len(data) == row["bytes"], "receiving grid source length differs: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
    require(json.loads((ROOT / "hia/toolchain.json").read_bytes())["revision"]
            == contract["compiler_pin"] == "dc7c2d68440cc030426054e19665b6f20a85290a"
            and json.loads((ROOT / "hia/toolchain.json").read_bytes())["bootstrap_sha256"]
            == "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a", "receiving grid parent/compiler differs")
    report["current_qualification_sources"] = rows


def run(args):
    require(not args.report.exists(), "new complete report required")
    args = argparse.Namespace(**vars(args))
    args.report = args.report.resolve()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "hepta.tabular-grid.current-native-abi.v1",
              "passed": False, "product_qualified": False,
              "full_crate_executed": False, "full_objective_path_executed": False,
              "original_rust_reference_executed": False, "retries": 0, "skips": 0}
    bindings = {}
    complete = False
    try:
        admit_current_sources(report, bindings)
        complete = select_native_inputs(args, report, bindings)
        references = compile_original_references(args, report, bindings)
        scalar = FIXTURES / "scalar_gate.py"
        bind_input(bindings, scalar, SCALAR_GATE_SHA256)
        raw_gate = load_fixture(FIXTURES / "raw_gate.py", "grid_original_raw_gate",
                                bindings, RAW_GATE_SHA256)
        raw_path = args.report.with_name(args.report.stem + "-original-grid.json")
        raw_args = argparse.Namespace(
            library=args.library, scalar_gate=scalar, symbol=args.symbol,
            reference=references, report=raw_path, preliminary=False)
        require(raw_gate.run(raw_args) == 0, "complete original native/Rust gate failed")
        raw = json.loads(bind_input(bindings, raw_path))
        require(raw["passed"] is True and raw["inputs_unchanged"] is True
                and raw["original_rust_reference_executed"] is True
                and raw["retries"] == raw["skips"] == 0
                and {k: raw[k] for k in (
                    "models", "complete_predictions", "valid_frames",
                    "malformed_global_frames", "malformed_ordinal_frames",
                    "unsigned_key_frames", "first_error_frames", "maximum_bound_frames",
                    "native_calls")} == {
                    "models": 13, "complete_predictions": 1976, "valid_frames": 134,
                    "malformed_global_frames": 55, "malformed_ordinal_frames": 42,
                    "unsigned_key_frames": 1024, "first_error_frames": 8,
                    "maximum_bound_frames": 20, "native_calls": 2561},
                "original complete raw population changed")
        report["original_grid_gate"] = {"file": identity(raw_path), "report": raw}
        proof = report["original_reference_projection"]
        tail_sha = next(row["sha256"] for row in proof["files"] if row["path"] == "tail_gate.py")
        tail_gate = load_fixture(FIXTURES / "tail_gate.py", "grid_physical_tail_gate",
                                 bindings, tail_sha)
        tail_path = args.report.with_name(args.report.stem + "-physical-tails.json")
        require(tail_gate.run(argparse.Namespace(
            library=args.library, symbol=args.symbol, scalar_gate=scalar,
            grid_gate=FIXTURES / "raw_gate.py", report=tail_path)) == 0,
            "complete physical-slot tail gate failed")
        tail = json.loads(bind_input(bindings, tail_path))
        require(tail["passed"] is True and tail["inputs_unchanged"] is True
                and tail["retries"] == tail["skips"] == 0
                and {k: tail[k] for k in (
                    "tail_length_and_alignment_pairs", "sensor_frames", "action_frames",
                    "unsigned_tail_frames", "logical_queries", "native_calls")} == {
                    "tail_length_and_alignment_pairs": 112, "sensor_frames": 2910,
                    "action_frames": 224, "unsigned_tail_frames": 1536,
                    "logical_queries": 8124, "native_calls": 4670},
                "original physical-slot population changed")
        report["physical_slot_gate"] = {"file": identity(tail_path), "report": tail}
        report.update(passed=True, native_calls=7231, original_rust_reference_executed=True,
                      complete_original_buffers_and_error_order_checked=True,
                      both_optimization_levels_compiled_and_executed=True)
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        errors = []
        try:
            require(all(digest(Path(path).read_bytes()) == expected
                        for path, expected in bindings.items()), "retained inputs changed")
        except BaseException:
            errors.append(traceback.format_exc())
        if "inputs" in report:
            try:
                from test_network_host_abi import recheck_inputs
                require(recheck_inputs(report), "complete current build inputs changed")
            except BaseException:
                errors.append(traceback.format_exc())
        else:
            report["inputs"] = bindings.copy()
        report["retained_inputs"] = bindings
        report["postflight_errors"] = errors
        report["inputs_unchanged"] = bool(bindings) and not errors
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        report["current_locked_admitted"] = complete
        report["production_admission"] = (
            report["passed"] and complete and report["original_rust_reference_executed"])
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"passed": report["passed"], "report": identity(args.report),
                          "production_admission": report["production_admission"],
                          "error": report.get("error")}), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    libraries = parser.add_mutually_exclusive_group(required=True)
    libraries.add_argument("--library", type=Path)
    libraries.add_argument("--library-dir", type=Path)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--symbol", default="f0")
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
