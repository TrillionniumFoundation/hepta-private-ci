"""Compile whole real crates with one thin child of the original parser."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from example_validation_common import ROOT, command, identity, json_file, track

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/example_validation"
ORIGINAL_MANIFEST = FIXTURE / "originals.json"
ORIGINAL_MANIFEST_SHA256 = "29a977e2b40c40e1c3cf4535b80709de8693b89126561a68e1a902f8ae6c7c06"
ORIGINAL_REVISION = "420e98c3489953b872611d8cf148cf1f9fa24676"
ORIGINAL_TREE = "89453a2832f25f75beb2ab4226c0b22d6c186411"
NATIVE_MODULES = (
    "prefix_match", "prefix_admission", "policy_summary", "network_domains",
    "allowed_prefixes", "command_dispatch", "network_host", "example_validation",
)
RUST_PROFILES = {
    "checked": ["-C", "opt-level=0", "-C", "overflow-checks=yes", "-C", "debug-assertions=yes"],
    "optimized": ["-C", "opt-level=3", "-C", "overflow-checks=no", "-C", "debug-assertions=no"],
}


def originals(report):
    assert track(report, ORIGINAL_MANIFEST)["sha256"] == ORIGINAL_MANIFEST_SHA256
    manifest = json_file(ORIGINAL_MANIFEST)
    assert manifest["schema"] == "codex.hia.execpolicy-example-validation-originals.v1"
    assert (manifest["source_revision"], manifest["source_tree"]) == (ORIGINAL_REVISION, ORIGINAL_TREE)
    rows = manifest["files"]
    assert len(rows) == manifest["file_count"] == len({row["source_path"] for row in rows})
    result = {}
    for row in rows:
        path = ROOT / row["fixture_path"]
        actual = track(report, path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), row
        result[row["source_path"]] = path.read_bytes()
    assert manifest["complete_execpolicy_package"] and manifest["complete_absolute_path_package"]
    assert manifest["workspace_lock_and_manifest_pinned"] and not manifest["original_source_modified"]
    raw_commit = track(report, FIXTURE / "original-commit.raw")
    commit = (FIXTURE / "original-commit.raw").read_bytes()
    import hashlib
    assert hashlib.sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest() == ORIGINAL_REVISION
    assert commit.startswith(("tree " + ORIGINAL_TREE + "\n").encode())
    report["original_manifest"] = identity(ORIGINAL_MANIFEST)
    report["original_commit"] = raw_commit
    return result


def default_projection(report, original):
    parser = (ROOT / "codex-rs/execpolicy/src/parser.rs").read_text()
    for name in ("validate_match_examples", "validate_not_match_examples"):
        added = f'#[cfg(not(feature = "hia-native"))]\nuse crate::rule::{name};'
        assert parser.count(added) == 1
        parser = parser.replace(added, f"use crate::rule::{name};")
    added = ('#[cfg(feature = "hia-native")]\n#[path = "hia_native_example_validation.rs"]\n'
             'mod hia_native_example_validation;\n\n#[cfg(test)]\n'
             '#[path = "example_validation_tests.rs"]\nmod example_validation_tests;\n\n')
    assert parser.count(added) == 1
    parser = parser.replace(added, "")
    added = ('    #[cfg(feature = "hia-native")]\n'
             '    fn validate_pending_examples_from(&self, start: usize) -> Result<()> {\n'
             '        hia_native_example_validation::validate_pending_examples_from(self, start)\n'
             '    }\n\n    #[cfg(not(feature = "hia-native"))]\n')
    assert parser.count(added) == 1
    parser = parser.replace(added, "")
    rule = (ROOT / "codex-rs/execpolicy/src/rule.rs").read_text()
    for statement in ("use crate::policy::MatchOptions;", "use crate::policy::Policy;", "use shlex::try_join;"):
        added = '#[cfg(not(feature = "hia-native"))]\n' + statement
        assert rule.count(added) == 1
        rule = rule.replace(added, statement)
    for name in ("validate_match_examples", "validate_not_match_examples"):
        added = f'#[cfg(not(feature = "hia-native"))]\npub(crate) fn {name}('
        assert rule.count(added) == 1
        rule = rule.replace(added, f"pub(crate) fn {name}(")
    build = (ROOT / "codex-rs/execpolicy/build.rs").read_text()
    assert build.count('    link_native("example_validation");\n') == 1
    build = build.replace('    link_native("example_validation");\n', "")
    projections = {
        "codex-rs/execpolicy/src/parser.rs": parser.encode(),
        "codex-rs/execpolicy/src/rule.rs": rule.encode(),
        "codex-rs/execpolicy/build.rs": build.encode(),
    }
    owner_paths = sorted(projections)
    projection_path = FIXTURE / "default_projection.json"
    projection_record = track(report, projection_path)
    workspace = json_file(projection_path)
    assert set(workspace) == {"schema", "reference_manifest_sha256", "files"}
    assert workspace["schema"] == "codex.hia.example-validation-workspace-projection.v1"
    assert workspace["reference_manifest_sha256"] == ORIGINAL_MANIFEST_SHA256
    assert set(workspace["files"]) == {"codex-rs/Cargo.lock", "codex-rs/Cargo.toml"}
    for path, row in workspace["files"].items():
        assert set(row) == {"original_sha256", "current_sha256", "changes"}
        actual = track(report, ROOT / path)
        assert row["current_sha256"] == actual["sha256"], path
        assert row["original_sha256"] == hashlib.sha256(original[path]).hexdigest(), path
        lines = (ROOT / path).read_text().splitlines(keepends=True)
        changes = row["changes"]
        assert isinstance(changes, list) and changes, path
        previous_end = 0
        for change in changes:
            assert set(change) == {"current_start", "current_end", "current_lines", "original_lines"}
            start, end = change["current_start"], change["current_end"]
            assert type(start) is int and type(end) is int, path
            assert previous_end <= start <= end <= len(lines), path
            for key in ("current_lines", "original_lines"):
                assert isinstance(change[key], list) and all(type(line) is str for line in change[key]), path
            assert lines[start:end] == change["current_lines"], path
            assert change["current_lines"] != change["original_lines"], path
            previous_end = end
        for change in reversed(changes):
            lines[change["current_start"]:change["current_end"]] = change["original_lines"]
        projections[path] = "".join(lines).encode()
    workspace_paths = {"codex-rs/Cargo.toml", "codex-rs/Cargo.lock"}
    workspace_metadata = {}
    source_files = 0
    for path, frozen in original.items():
        actual_bytes = (ROOT / path).read_bytes()
        current = projections.get(path, actual_bytes)
        assert current == frozen, f"complete original default source changed: {path}"
        tracked = track(report, ROOT / path)
        if path in workspace_paths:
            workspace_metadata[path] = dict(
                current=tracked, frozen_bytes=len(frozen),
                frozen_sha256=hashlib.sha256(frozen).hexdigest(),
                current_equals_frozen=actual_bytes == frozen,
                projected_equals_frozen=current == frozen)
        else:
            source_files += 1
    assert set(workspace_metadata) == workspace_paths and source_files == 29 and len(original) == 31
    report["default_full_file_projection"] = {
        "all_original_files_equal": True, "files": len(original),
        "all_original_source_files_equal": True,
        "source_files": source_files, "workspace_metadata": workspace_metadata,
        "workspace_dependency_comparison_pending": True,
        "only_added_module_cfg_and_link_removed": owner_paths,
        "owner_module_cfg_and_link_removed": owner_paths,
        "workspace_manifest_and_lock_inverse": projection_record,
        "historical_dependency_graph_equivalence_claimed": False,
        "current_cargo_dependency_capture_required": True,
        "old_tests_unchanged": True,
    }


def capture_dependencies(work, library, rustc, cargo, report, base, *, original_root):
    original_root = Path(original_root).resolve(strict=True)
    custody = report["original_workspace"]
    assert custody["admitted"] is True and custody["complete_source_tree_verified"] is True
    assert original_root == Path(custody["source_root"]) and original_root != ROOT.resolve()
    wrapper = work / "capture-rustc.py"
    wrapper.write_text(
        "#!" + os.path.realpath(os.sys.executable) + "\n"
        "import json, os, sys\nfrom pathlib import Path\n"
        "args=sys.argv[2:]\n"
        "if '--crate-name' in args and args[args.index('--crate-name')+1]=='codex_execpolicy':\n"
        " kind=args[args.index('--crate-type')+1] if '--crate-type' in args else 'bin'\n"
        " suffix='lib' if kind in ('lib','rlib') else 'bin'\n"
        " externs=dict(args[i+1].split('=',1) for i,v in enumerate(args) if v=='--extern')\n"
        " with Path(os.environ['HIA_EXAMPLE_COMPILER_CAPTURE']+'.'+suffix+'.json').open('x') as out:\n"
        "  json.dump({'compiler':sys.argv[1],'argv':args,'externs':externs,'manifest_dir':os.environ['CARGO_MANIFEST_DIR']},out,indent=2)\n"
        "os.execv(sys.argv[1],sys.argv[1:])\n"
    )
    wrapper.chmod(0o755)
    track(report, wrapper)
    targets = {"original": work / "cargo-target-original", "current": work / "cargo-target-current"}
    assert not any(target.exists() for target in targets.values())
    versions = {}
    for kind, mode, source_root in (("original", "default", original_root),
                                    ("current-default", "default", ROOT),
                                    ("current-native", "native", ROOT)):
        target = targets["original" if kind == "original" else "current"]
        env = base.copy()
        for key in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
            env.pop(key, None)
        removed_profiles = []
        if kind == "original":
            removed_profiles = sorted(key for key in env if key.startswith("CARGO_PROFILE_"))
            for key in removed_profiles:
                env.pop(key)
        env.update(RUSTC=str(rustc), RUSTC_WORKSPACE_WRAPPER=str(wrapper),
                   HIA_EXAMPLE_COMPILER_CAPTURE=str(work / ("compiler-" + kind)),
                   CARGO_TARGET_DIR=str(target))
        argv = [cargo, "build", "--locked", "--offline", "-p", "codex-execpolicy",
                "--bin", "codex-execpolicy", "--target-dir", target, "--message-format=json"]
        if mode == "native":
            env["CODEX_HIA_NATIVE_LIB_DIR"] = str(library)
            argv += ["--features", "hia-native"]
        else:
            env.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
        output = command(argv, work, "cargo-" + kind, report, env, timeout=1800,
                         cwd=source_root / "codex-rs")
        messages = [json.loads(line) for line in output.read_text().splitlines()]
        finished = [row for row in messages if row.get("reason") == "build-finished"]
        assert len(finished) == 1 and finished[0]["success"] is True
        units = [row for row in messages if row.get("reason") == "compiler-artifact"]
        owner_manifest = (source_root / "codex-rs/execpolicy/Cargo.toml").resolve(strict=True)
        owner_units = [row for row in units if Path(row["manifest_path"]).resolve() == owner_manifest]
        assert {"codex_execpolicy", "codex-execpolicy"} <= {row["target"]["name"] for row in owner_units}
        lib_capture = work / ("compiler-" + kind + ".lib.json")
        bin_capture = work / ("compiler-" + kind + ".bin.json")
        capture = json_file(lib_capture)
        binary_capture = json_file(bin_capture)
        for captured in (capture, binary_capture):
            assert Path(captured["compiler"]).resolve() == rustc.resolve()
            assert Path(captured["manifest_dir"]).resolve() == owner_manifest.parent
            assert ('feature="hia-native"' in captured["argv"]) == (mode == "native")
        linked = {}
        for name, metadata in capture["externs"].items():
            matches = [unit for unit in units if unit["target"]["name"] == name and metadata in unit["filenames"]]
            assert len(matches) == 1, (name, metadata)
            paths = [Path(p) for p in matches[0]["filenames"] if p.endswith(".rlib")]
            assert len(paths) == 1, (name, matches[0])
            assert target.resolve() in Path(metadata).resolve().parents
            assert target.resolve() in paths[0].resolve().parents
            if name in binary_capture["externs"]:
                assert binary_capture["externs"][name] == str(paths[0]), name
            linked[name] = track(report, paths[0])
            track(report, Path(metadata))
        assert {"serde", "serde_json", "starlark", "multimap", "codex_utils_absolute_path"} <= set(linked)
        dependency_units = [unit for unit in units if Path(unit["manifest_path"]).resolve() != owner_manifest]
        artifacts = work / ("cargo-" + kind + ".artifacts.json")
        with artifacts.open("x") as destination:
            json.dump(units, destination, indent=2)
        for unit in dependency_units:
            for filename in unit["filenames"]:
                path = Path(filename)
                assert target.resolve() in path.resolve().parents
                track(report, path)
        profiles = [dict(package_id=unit["package_id"], target=unit["target"]["name"],
                         features=unit["features"], profile=unit["profile"])
                    for unit in dependency_units]
        profiles.sort(key=lambda row: json.dumps(row, sort_keys=True))
        versions[kind] = dict(source_root=str(source_root),
                              workspace_manifest=track(report, source_root / "codex-rs/Cargo.toml"),
                              workspace_lock=track(report, source_root / "codex-rs/Cargo.lock"),
                              dependencies=linked, lib_capture=track(report, lib_capture),
                              bin_capture=track(report, bin_capture),
                              complete_cargo_artifact_inventory=track(report, artifacts),
                              dependency_profiles=profiles,
                              removed_current_profile_override_keys=removed_profiles)
    assert versions["current-default"]["dependencies"] == versions["current-native"]["dependencies"], "dependency artifact drift between current modes"
    assert versions["current-default"]["dependency_profiles"] == versions["current-native"]["dependency_profiles"], "dependency profile drift between current modes"
    report["actual_cargo_dependencies"] = versions
    report["default_full_file_projection"]["workspace_dependency_comparison_pending"] = False
    report["default_full_file_projection"]["independent_original_and_current_dependencies_captured"] = True
    return versions


def materialize(kind, work, original, report):
    source = work / ("source-" + kind)
    source.mkdir()
    original_prefix = "codex-rs/execpolicy/"
    if kind == "original":
        values = {path[len(original_prefix):]: raw for path, raw in original.items()
                  if path.startswith(original_prefix)}
    else:
        package = ROOT / original_prefix
        values = {p.relative_to(package).as_posix(): p.read_bytes()
                  for p in package.rglob("*") if p.is_file()}
    rows = []
    for relative, raw in sorted(values.items()):
        destination = source / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(raw)
        rows.append(track(report, destination))
    lib = (source / "src/lib.rs").read_text()
    old = "pub(crate) mod parser;"
    assert lib.count(old) == 1
    inserted = ("pub(crate) mod parser {\n    include!(" +
                json.dumps(str(source / "src/parser.rs"), ensure_ascii=False) + ");\n"
                "    #[path = " + json.dumps(str(FIXTURE / "driver.rs"), ensure_ascii=False) + "]\n"
                "    pub(crate) mod example_validation_oracle;\n}\n")
    body = lib.replace(old, inserted) + "\nfn main() { parser::example_validation_oracle::run(); }\n"
    assert body.removesuffix("\nfn main() { parser::example_validation_oracle::run(); }\n").replace(inserted, old) == lib
    driver = source / "src/example_validation_oracle_main.rs"
    driver.write_text(body)
    report.setdefault("materialized_sources", {})[kind] = dict(
        original_files=rows, wrapper=track(report, driver),
        whole_lib_inverse_projection_equal=True, private_child_added=True,
        original_parser_body_modified=False,
    )
    return driver


def compile_and_execute(work, library, rustc, versions, original, inputs, report, environment):
    sources = {kind: materialize(kind, work, original, report) for kind in ("original", "current")}
    outputs = {}
    for kind in ("original", "current-default", "current-native"):
        mode = "native" if kind == "current-native" else "default"
        dependencies = versions[kind]["dependencies"]
        for profile, options in RUST_PROFILES.items():
            name = kind + "-" + profile
            binary = work / name
            argv = [rustc, "--edition=2024", "--crate-type=bin",
                    "--crate-name", "example_validation_" + name.replace("-", "_"), *options]
            for dependency, item in sorted(dependencies.items()):
                argv += ["--extern", dependency + "=" + item["path"]]
            directories = sorted({str(Path(item["path"]).parent) for item in dependencies.values()})
            for directory in directories:
                argv += ["-L", "dependency=" + directory]
            if mode == "native":
                argv += ["--cfg", 'feature="hia-native"', "-L", "native=" + str(library)]
                for module in NATIVE_MODULES:
                    argv += ["-l", "static=codex_hia_" + module]
                    track(report, library / ("libcodex_hia_" + module + ".a"))
            argv += [sources["original" if kind == "original" else "current"], "-o", binary]
            command(argv, work, "compile-" + name, report, environment, timeout=300)
            track(report, binary)
            symbols = command(["nm", "--defined-only", "--extern-only", binary], work,
                              "symbols-" + name, report, environment, timeout=30).read_text()
            present = re.search(r"\bT codex_hia_example_validation$", symbols, re.MULTILINE) is not None
            assert present == (mode == "native"), name
            answer = work / (name + ".jsonl")
            completion = command([binary, inputs, answer], work, "execute-" + name,
                                 report, environment, timeout=60)
            records = [json.loads(line.split("=", 1)[1]) for line in completion.read_text().splitlines()
                       if line.startswith("example_validation_whole_object=")]
            assert len(records) == 1 and records[0]["passed"] is True
            assert records[0]["cases"] == 1231 and records[0]["complete_real_object_outputs_written"]
            assert sum(1 for _ in answer.open("rb")) == 1231
            outputs[name] = track(report, answer)
            report.setdefault("complete_owner_profiles", {})[name] = dict(
                binary=identity(binary), output=outputs[name], completion=records[0],
                source_kind=kind, rust_options=options,
                actual_dependency_profile=kind + " captured real Cargo dev units",
            )
    reference = Path(outputs["original-checked"]["path"])
    comparisons = {}
    for name, row in outputs.items():
        other = Path(row["path"])
        with reference.open("rb") as left, other.open("rb") as right:
            for index in range(1231):
                a, b = left.readline(), right.readline()
                assert a and b and a == b, (name, index, "whole object/effect output differs")
            assert not left.read(1) and not right.read(1)
        comparisons[name] = dict(equal_bytes=True, records=1231, sha256=row["sha256"])
    report["complete_byte_comparisons"] = comparisons
    report["original_rust_oracle_executed"] = True
    report["actual_current_default_and_native_owner_executed"] = True
