"""Replay v2 build/command bindings from retained bytes, without executing tools.

The producing caller owns source admission and Cargo fingerprint verification.
This replay binds its summaries to the complete retained metadata, artifact logs,
staged libraries and command ledger. External registry/fingerprint files that the
v2 caller did not retain are not claimed to have been re-read during replay.
"""
import hashlib
import json
from pathlib import Path
import re
import sys
import tomllib

import qualification_custody as custody

TESTS = Path(__file__).resolve().parent / "tests"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))
import patch_application_dependencies_v2 as dependencies
from file_update_oracle import cargo, historical_prerequisite, identity
from patch_effects_oracle import admission

REGRESSION = "error_output_tests::write_failure_stderr_preserves_the_actual_io_cause"
REFERENCE_TESTS = sorted({"tests::" + name for name in admission.ORIGINAL_TESTS} | {REGRESSION})
ROLES = ("rustc-version", "cargo-version", "cargo-metadata", "cargo-default", "cargo-native",
         "cargo-native-policy-admission", "compile-whole-v2-reference",
         "compile-whole-v2-reference-tests", "list-whole-v2-reference-tests",
         *("reference-test-" + str(index) for index in range(len(REFERENCE_TESTS))),
         "compile-public-reference", "symbols-reference", "compile-public-default",
         "symbols-default", "compile-public-native", "symbols-native")
JSONL_ROLES = {"cargo-metadata", "cargo-default", "cargo-native"}
MEMBERS = {"commands/commands.json", "default-dependency-manifest.json", "native-dependency-manifest.json"}
MEMBERS.update("commands/" + name + (".jsonl" if name in JSONL_ROLES else ".stdout")
               for name in ROLES if not name.startswith("compile-"))
SOURCE_INPUTS = {"hia/unified_policy_ci.py", *("hia/tests/" + name for name in (
    "test_native_patch_application_v2_caller.py", "patch_application_reference_v2.py", "patch_application_dependencies_v2.py"))}
SOURCE_INPUTS.update("hia/tests/" + package + "/" + path.name
                    for package in ("patch_application_oracle", "patch_effects_oracle", "file_update_oracle")
                    for path in (TESTS / package).iterdir() if path.suffix in {".py", ".rs"})


def same(left, right):
    """JSON equality that does not equate booleans and integers."""
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def canonical(value):
    custody.require(type(value) is str and bool(value), "execution path is not text")
    path = Path(value)
    custody.require(path.is_absolute() and ".." not in path.parts and str(path) == value,
                    "execution path is not canonical")
    return path


def digest(value):
    custody.require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None,
                    "execution digest is not SHA-256")
    return value


def parse(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            custody.require(key not in value, "duplicate execution JSON field")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique)


class Retained:
    def __init__(self, value, work, entries, files):
        self.work = canonical(str(work))
        self.entries, self.files, self.inputs = entries, files, value["inputs"]

    def file(self, path, row=None, *, bound=False, executable=False):
        path = canonical(str(path))
        custody.require(path.is_relative_to(self.work), "execution artifact escaped work evidence")
        name = path.relative_to(self.work).as_posix()
        actual = self.entries[name]
        custody.require(actual["kind"] == "file" and type(actual["bytes"]) is int and actual["bytes"] >= 0,
                        "execution artifact is not a retained regular file")
        digest(actual["sha256"])
        for claimed in ([row] if row is not None else []) + ([self.inputs[str(path)]] if bound else []):
            custody.require(same({key: actual[key] for key in ("bytes", "sha256")},
                                 {key: claimed[key] for key in ("bytes", "sha256")}),
                            "execution artifact identity differs")
        if executable:
            custody.require(type(actual["mode"]) is int and actual["mode"] & 0o111,
                            "executed application artifact is not executable")
        return actual

    def read(self, name):
        raw = self.files[name]
        self.file(self.work / name, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, bound=True)
        return raw


def metadata(repo, source, value, retained):
    raw = retained.read("commands/cargo-metadata.jsonl")
    captured = parse(raw)
    packages = {row["id"]: row for row in captured["packages"]}
    custody.require(len(packages) == len(captured["packages"]), "duplicate actual metadata package")
    summary = value["cargo_metadata"]
    custody.require(set(summary) == {"metadata_sha256", "packages"}
                    and summary["metadata_sha256"] == hashlib.sha256(raw).hexdigest()
                    and set(summary["packages"]) == set(packages), "complete Cargo metadata differs")
    for name, package in packages.items():
        row = summary["packages"][name]
        path = canonical(package["manifest_path"])
        expected = {key: package[key] for key in ("manifest_path", "source", "name", "version")}
        custody.require(set(row) == {*expected, "manifest_sha256"}
                        and same({key: row[key] for key in expected}, expected), "Cargo package metadata differs")
        digest(row["manifest_sha256"])
        if package["source"] is None:
            custody.require(path.is_relative_to(source), "Cargo path package escaped producing source")
        if path.is_relative_to(source):
            custody.require(custody.sha(repo / path.relative_to(source)) == row["manifest_sha256"],
                            "Cargo source manifest changed")
    owners = [row for row in packages.values() if row["manifest_path"] == str(source / identity.CRATE / "Cargo.toml")]
    custody.require(len(owners) == 1 and owners[0]["name"] == "codex-apply-patch", "actual Cargo owner differs")
    owner = owners[0]
    nodes = [row for row in captured["resolve"]["nodes"] if row["id"] == owner["id"]]
    custody.require(len(nodes) == 1, "actual Cargo owner resolution differs")
    resolved = {row["name"].replace("-", "_"): row["pkg"] for row in nodes[0]["deps"]}
    custody.require(len(resolved) == len(nodes[0]["deps"]) and set(resolved) == identity.REQUIRED,
                    "complete actual owner dependency set differs")
    return packages, owner, resolved


def serde_source(repo, source, value, packages):
    row = value["v2_serde_source"]
    expected_keys = {"package_id", "lock_path", "lock_sha256", "lock_entry", "archive_path", "archive_sha256",
                     "archive_bytes", "source_root", "source_files", "source_tree_sha256", "metadata_target",
                     "historical_dependency_equivalence_claimed"}
    custody.require(set(row) == expected_keys and row["historical_dependency_equivalence_claimed"] is False,
                    "v2 serializer source scope differs")
    lock = (repo / "codex-rs/Cargo.lock").read_bytes()
    locked = [item for item in tomllib.loads(lock.decode())["package"] if item["name"] == "serde_json"]
    custody.require(row["package_id"] == dependencies.PACKAGE
                    and row["lock_path"] == str(source / "codex-rs/Cargo.lock")
                    and row["lock_sha256"] == hashlib.sha256(lock).hexdigest()
                    and same(locked, [dependencies.LOCK_ENTRY]) and same(row["lock_entry"], dependencies.LOCK_ENTRY),
                    "v2 serializer lock binding differs")
    root = canonical(row["source_root"])
    archive = root.parent.parent.parent / "cache" / root.parent.name / (root.name + ".crate")
    package = packages[dependencies.PACKAGE]
    targets = [target for target in package["targets"] if target["kind"] == ["lib"]]
    custody.require(root.name == "serde_json-1.0.157" and root.parent.parent.name == "src"
                    and root.parent.parent.parent.name == "registry" and row["archive_path"] == str(archive)
                    and row["archive_sha256"] == dependencies.LOCK_ENTRY["checksum"]
                    and type(row["archive_bytes"]) is int and row["archive_bytes"] == 160492
                    and all(package[key] == dependencies.LOCK_ENTRY[key] for key in ("name", "version", "source"))
                    and package["manifest_path"] == str(root / "Cargo.toml")
                    and len(targets) == 1 and same(row["metadata_target"], targets[0])
                    and targets[0]["src_path"] == str(root / "src/lib.rs"), "v2 serializer package binding differs")
    records = row["source_files"]
    for name, item in records.items():
        path = Path(name)
        custody.require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == name
                        and set(item) == {"bytes", "sha256"} and type(item["bytes"]) is int and item["bytes"] >= 0,
                        "v2 serializer source inventory differs")
        digest(item["sha256"])
    tree = hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    custody.require(len(records) == 91 and tree == row["source_tree_sha256"] == dependencies.SOURCE_TREE_SHA256
                    and value["cargo_metadata"]["packages"][dependencies.PACKAGE]["manifest_sha256"]
                    == records["Cargo.toml"]["sha256"], "v2 serializer complete source tree differs")


def graph(side, value, retained, packages, owner, resolved):
    raw = retained.read(side + "-dependency-manifest.json")
    result = parse(raw)
    log = retained.read("commands/cargo-" + side + ".jsonl")
    messages = [parse(line) for line in log.splitlines()]
    endings = [row for row in messages if row.get("reason") == "build-finished"]
    custody.require(len(endings) == 1 and endings[0].get("success") is True and messages[-1] == endings[0],
                    "Cargo artifact log lacks one final successful build")
    stage = retained.work / (side + "-deps")
    custody.require(set(result) == {"direct", "files", "units", "native_paths", "artifact_jsonl_sha256",
                                   "stage", "actual_cargo_build_succeeded"}
                    and result["stage"] == str(stage) and result["actual_cargo_build_succeeded"] is True
                    and result["artifact_jsonl_sha256"] == hashlib.sha256(log).hexdigest(),
                    "Cargo dependency manifest scope differs")
    expected_units, expected_files, native_paths = [], {}, set()
    for message in messages:
        if message.get("reason") == "build-script-executed":
            native_paths.update(message.get("linked_paths", []))
        if message.get("reason") != "compiler-artifact":
            continue
        package = packages[message["package_id"]]
        features = message["features"]
        custody.require(any(same(message["target"], target) for target in package["targets"])
                        and features == sorted(set(features)) and set(features) <= set(package["features"]),
                        "actual Cargo target or feature set differs")
        libraries = [canonical(name) for name in message["filenames"] if Path(name).suffix in {".rlib", ".rmeta", ".so"}]
        if not libraries:
            continue
        custody.require(message["profile"]["test"] is False
                        and any(path.suffix in {".rlib", ".so"} for path in libraries),
                        "Cargo test/metadata artifact substituted a real library")
        unit = {key: message[key] for key in ("package_id", "target", "features", "profile")}
        unit["files"] = [path.name for path in libraries]
        expected_units.append(unit)
        for path in libraries:
            custody.require(path.name not in expected_files, "duplicate Cargo library filename")
            item = result["files"][path.name]
            custody.require(set(item) == {"source", "path", "bytes", "sha256", "package_id"}
                            and item["source"] == str(path) and item["path"] == str(stage / path.name)
                            and item["package_id"] == package["id"], "Cargo staged artifact/source binding differs")
            retained.file(stage / path.name, item)
            expected_files[path.name] = item
    custody.require(set(result["files"]) == set(expected_files)
                    and result["native_paths"] == sorted(native_paths)
                    and len(result["units"]) == len(expected_units), "Cargo library graph was narrowed")
    for actual, expected in zip(result["units"], expected_units):
        custody.require(set(actual) == {*expected, "fingerprint_sha256"}
                        and same({key: actual[key] for key in expected}, expected), "Cargo unit differs from actual artifact")
        digest(actual["fingerprint_sha256"])
    prefix = stage.relative_to(retained.work).as_posix() + "/"
    custody.require({name.removeprefix(prefix) for name in retained.entries if name.startswith(prefix)} == set(expected_files),
                    "complete staged Cargo library inventory differs")
    wanted = {**resolved, "codex_apply_patch": owner["id"]}
    chosen = {}
    for name, package_id in wanted.items():
        units = [unit for unit in result["units"] if unit["package_id"] == package_id and unit["target"]["name"] == name]
        custody.require(len(units) == 1 and same(units[0]["profile"], admission.PROFILE),
                        "actual direct library profile or identity differs")
        names = [name for name in units[0]["files"] if name.endswith(".rlib")]
        custody.require(len(names) == 1, "actual direct library is ambiguous")
        chosen[name] = {"path": str(stage / names[0]), "unit": units[0]}
    custody.require(same(result["direct"], chosen)
                    and chosen["codex_apply_patch"]["unit"]["features"] == (["hia-native"] if side == "native" else []),
                    "actual production owner dispatch differs")
    summary = {"manifest": str(retained.work / (side + "-dependency-manifest.json")),
               "artifact_jsonl_sha256": result["artifact_jsonl_sha256"],
               "owner_unit": chosen["codex_apply_patch"]["unit"], "library_units": len(expected_units)}
    custody.require(same(value["actual_cargo_graphs"][side], summary), "actual Cargo graph summary differs")
    return result, messages


def command_bindings(source, native_root, value, retained, graphs, messages):
    commands = parse(retained.read("commands/commands.json"))
    custody.require(type(commands) is list and [row["label"] for row in commands] == list(ROLES),
                    "complete ordered application command roles differ")
    indexed = {row["label"]: row for row in commands}
    for row in commands:
        label = row["label"]
        custody.require(set(row) == {"label", "argv", "cwd", "returncode", "stdout", "stderr",
                                     "stdout_bytes", "stdout_sha256", "stderr_bytes", "stderr_sha256"}
                        and type(row["returncode"]) is int and row["returncode"] == 0
                        and type(row["argv"]) is list and row["argv"]
                        and all(type(arg) is str for arg in row["argv"]), "application command record differs")
        cwd = source / "codex-rs" if label.startswith("cargo-") and label != "cargo-version" else source
        custody.require(row["cwd"] == str(cwd), "application command cwd differs")
        for stream in ("stdout", "stderr"):
            suffix = ".jsonl" if stream == "stdout" and label in JSONL_ROLES else "." + stream
            custody.require(row[stream] == str(retained.work / "commands" / (label + suffix)),
                            "application command stream role differs")
            retained.file(row[stream], {"bytes": row[stream + "_bytes"], "sha256": row[stream + "_sha256"]}, bound=True)
    rustc = canonical(value["toolchain"]["rustc"])
    real_cargo = rustc.parent / "cargo"
    for tool, key in ((rustc, "rustc"), (real_cargo, "cargo")):
        custody.require(retained.inputs[str(tool)]["sha256"] == digest(value["toolchain"][key + "_sha256"]),
                        "executed tool input differs")
        custody.require(retained.read("commands/" + key + "-version.stdout").decode() == value["toolchain"][key + "_version"],
                        "executed tool version differs")
    expected = {"rustc-version": [rustc, "-vV"], "cargo-version": [real_cargo, "--version"],
        "cargo-metadata": [real_cargo, "metadata", "--locked", "--format-version=1", "--filter-platform",
                           "x86_64-unknown-linux-gnu", "--no-default-features"]}
    for side in ("default", "native"):
        expected["cargo-" + side] = [real_cargo, "build", "--locked", "--no-default-features", "-p", "codex-apply-patch",
                                   "--tests", "--message-format=json-render-diagnostics"]
    expected["cargo-native"] += ["--features", "hia-native"]
    policy_argv = indexed["cargo-native-policy-admission"]["argv"]
    interpreter = canonical(policy_argv[0])
    custody.require(re.fullmatch(r"python(?:3(?:\.\d+)?)?", interpreter.name) is not None,
                    "native policy command has an unexpected interpreter")
    expected["cargo-native-policy-admission"] = [interpreter, source / "hia/similar_policy.py",
                                                "--verify-cargo-log", retained.work / "commands/cargo-native.jsonl"]
    reference = canonical(value["source_admission"]["reference_root"])
    custody.require(reference == retained.work / "source-admission/reference", "whole reference source root differs")
    reference_source = reference / identity.CRATE / "src/lib.rs"
    retained.file(reference_source, bound=True)
    library = retained.work / "libcodex_apply_patch_reference_v2.rlib"
    tests = retained.work / "whole-v2-reference-tests"
    retained.file(library, bound=True)
    retained.file(tests, bound=True, executable=True)
    flags = cargo.flags(rustc, graphs["default"], original=True)
    expected["compile-whole-v2-reference"] = flags + ["--crate-name", "codex_apply_patch_reference_v2", "--crate-type",
                                                      "rlib", reference_source, "-o", library]
    expected["compile-whole-v2-reference-tests"] = flags + ["--crate-name", "codex_apply_patch_reference_v2_tests",
                                                            "--test", reference_source, "-o", tests]
    expected["list-whole-v2-reference-tests"] = [tests, "--list"]
    custody.require(value["reference_tests"] == {"passed": REFERENCE_TESTS, "skipped": 0}, "whole reference test set differs")
    listing = retained.read("commands/list-whole-v2-reference-tests.stdout").decode().splitlines()
    listed = [line.removesuffix(": test") for line in listing if line.endswith(": test")
              and (line.startswith("tests::") or line == REGRESSION + ": test")]
    custody.require(sorted(listed) == REFERENCE_TESTS, "whole reference test inventory differs")
    for index, name in enumerate(REFERENCE_TESTS):
        label = "reference-test-" + str(index)
        expected[label] = [tests, "--exact", name, "--nocapture", "--test-threads=1"]
        stdout = retained.read("commands/" + label + ".stdout").decode()
        custody.require("test result: ok. 1 passed; 0 failed; 0 ignored;" in stdout and "test " + name + " ... ok" in stdout,
                        "whole reference test did not execute")
    serde_units = {}
    for side in ("reference", "default", "native"):
        selected = "native" if side == "native" else "default"
        graph_value = graphs[selected]
        owner = library if side == "reference" else Path(graph_value["direct"]["codex_apply_patch"]["path"])
        retained.file(owner, bound=True)
        binary = retained.work / ("application-" + side)
        retained.file(binary, bound=True, executable=True)
        argv = indexed["compile-public-" + side]["argv"]
        serializers = [arg.removeprefix("serde_json=") for index, arg in enumerate(argv)
                       if index and argv[index - 1] == "--extern" and arg.startswith("serde_json=")]
        custody.require(len(serializers) == 1, "public caller serializer is ambiguous")
        serializer = canonical(serializers[0])
        units = [unit for unit in graph_value["units"] if serializer.name in unit["files"]]
        custody.require(len(units) == 1 and units[0]["package_id"] == dependencies.PACKAGE
                        and same(units[0]["profile"], admission.PROFILE)
                        and same(units[0]["target"], value["v2_serde_source"]["metadata_target"])
                        and serializer.suffix == ".rlib" and str(serializer) == graph_value["files"][serializer.name]["path"],
                        "public caller serializer is not its admitted actual library")
        serde_units[side] = {key: units[0][key] for key in ("package_id", "target", "features", "profile")}
        driver = source / "hia/tests/patch_application_oracle/driver.rs"
        custody.require(str(driver) in retained.inputs, "public caller source input is missing")
        args = cargo.flags(rustc, graph_value, original=True) + ["--check-cfg", "cfg(native_application)",
            "--extern", "serde_json=" + str(serializer), "--extern", "codex_apply_patch=" + str(owner)]
        if side == "native":
            args += ["--cfg", "native_application", "-C", "link-arg=-Wl,--wrap=codex_hia_patch_application",
                     "-L", "native=" + str(native_root)]
            args += [item for name in admission.MODULES for item in ("-l", "static=codex_hia_" + name)]
        expected["compile-public-" + side] = args + ["--crate-name", "application_v2_" + side, driver, "-o", binary]
        expected["symbols-" + side] = ["nm", "--defined-only", binary]
        symbols = retained.read("commands/symbols-" + side + ".stdout").decode()
        for symbol in ("codex_hia_patch_application", "__wrap_codex_hia_patch_application"):
            custody.require(len(re.findall(r"\b[Tt] " + symbol + r"$", symbols, re.MULTILINE)) == int(side == "native"),
                            "public caller symbol dispatch differs")
        if side != "native":
            historical_prerequisite.no_native_symbols(symbols)
    custody.require(same(serde_units["reference"], serde_units["default"])
                    and same(serde_units["default"], serde_units["native"]), "default/native serializer unit differs")
    for label, argv in expected.items():
        custody.require(indexed[label]["argv"] == list(map(str, argv)), "application command argv differs: " + label)
    receipt = parse(retained.read("commands/cargo-native-policy-admission.stdout"))
    cargo_log = retained.file(retained.work / "commands/cargo-native.jsonl")
    custody.require(receipt["schema"] == "codex.hia.similar-policy-cache-admission.v1" and receipt["passed"] is True
                    and same(receipt["cargo_log"], {"path": str(retained.work / "commands/cargo-native.jsonl"),
                               **{key: cargo_log[key] for key in ("bytes", "sha256")}}), "native policy Cargo log binding differs")
    owner_id = graphs["native"]["direct"]["codex_apply_patch"]["unit"]["package_id"]
    artifacts = {name: row for row in messages if row.get("reason") == "compiler-artifact"
                 and row["package_id"] == owner_id and row["target"]["name"] == "codex_apply_patch" for name in row["filenames"]}
    claims = receipt["consumer_artifacts"]
    custody.require(len(claims) == len(artifacts) and {row["actual_cargo_artifact"]["path"] for row in claims} == set(artifacts),
                    "native policy consumer artifact set differs")
    for row in claims:
        actual = row["actual_cargo_artifact"]
        message = artifacts[actual["path"]]
        custody.require(type(row["policy_mode"]) is int and row["policy_mode"] == 0
                        and row["cargo_package_id"] == owner_id and same(row["cargo_profile"], message["profile"])
                        and type(row["cargo_fresh"]) is bool and row["cargo_fresh"] == message["fresh"],
                        "native policy consumer unit differs")
        selected = row["selected_extern"]
        similar = graphs["native"]["files"][Path(selected["path"]).name]
        custody.require(Path(selected["path"]).name in graphs["native"]["direct"]["similar"]["unit"]["files"]
                        and same(selected, {"path": similar["source"], **{key: similar[key] for key in ("bytes", "sha256")}}),
                        "native policy selected dependency differs")
        if Path(actual["path"]).name in graphs["native"]["files"]:
            staged = graphs["native"]["files"][Path(actual["path"]).name]
            custody.require(same(actual, {"path": staged["source"], **{key: staged[key] for key in ("bytes", "sha256")}}),
                            "native policy actual owner library differs")


def check_bindings(repo, value, source_root, work, entries, files, *, native_root):
    """Use the same retained-byte admission for live qualification and replay."""
    try:
        source = canonical(str(source_root))
        native_root = canonical(str(native_root))
        retained = Retained(value, work, entries, files)
        custody.require(value["work_dir"] == str(retained.work)
                        and value["commands_file"] == str(retained.work / "commands/commands.json")
                        and set(value["actual_cargo_graphs"]) == {"default", "native"}, "execution evidence scope differs")
        for name in SOURCE_INPUTS:
            row = value["inputs"][str(source / name)]
            actual = custody.identity(Path(repo) / name)
            custody.require(same({key: row[key] for key in ("bytes", "sha256")},
                                 {key: actual[key] for key in ("bytes", "sha256")}),
                            "executed application source input changed: " + name)
        packages, owner, resolved = metadata(Path(repo), source, value, retained)
        serde_source(Path(repo), source, value, packages)
        graphs, logs = {}, {}
        for side in ("default", "native"):
            graphs[side], logs[side] = graph(side, value, retained, packages, owner, resolved)
        for name in identity.REQUIRED:
            for field in ("package_id", "target", "features", "profile"):
                custody.require(same(graphs["default"]["direct"][name]["unit"][field],
                                     graphs["native"]["direct"][name]["unit"][field]),
                                "default/native direct dependency differs")
        command_bindings(source, native_root, value, retained, graphs, logs["native"])
    except (KeyError, TypeError, IndexError, OSError) as error:
        raise ValueError("missing or invalid application execution binding: " + str(error)) from error
