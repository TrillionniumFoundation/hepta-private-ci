"""Reproduce closed SQLite fixtures using the frozen original C controls.

The executable uses admitted pre-localization objects so the original fault
wrappers still intercept SQLite. Rust consumers separately use the localized
static archive. Transport replay verifies current source/package/fixture roles;
the sealed original command report and compiler evidence are never rewritten.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlite_owned_resource_v7_package as K
import sqlite_owned_resource_v7_producer as P

SCHEMA = "codex.hia.sqlite-owned-resource-fixtures.v7"
MIGRATIONS = Path("codex-rs/hepta-memory/migrations")
TESTS = Path("hia/tests/sqlite_owned_resource_v7")
ORIGINAL_CONTROL = {"bytes": 19222, "sha256": "db8e8b99e1020f331141457ac3ff9cd43e2c52e10753b15391a02f7881b6737e"}
ORIGINAL_SCHEMA = {"bytes": 74006, "sha256": "1fd50e5b335ee6e1deb4e811b7ed9fc67a821161543170902c0ce0dae40b7897"}
CASES = ("success_delivery", "detached_storage_classes")


def schema_bytes(repository, run):
    metadata_path = repository / TESTS / "schema-inputs.json"
    metadata = P.preparation.decode(P.bound_read(metadata_path, run.remember(metadata_path)))
    P.require(set(metadata) == {"base", "files", "combined_bytes", "combined_sha256"}
              and metadata["base"] == "8809da48c05a83a99238110357da5b81f131a5dd",
              "original schema input record differs")
    rows = metadata["files"]
    P.require(type(rows) is list and len(rows) == 16, "original migration count differs")
    names = []
    pieces = []
    for row in rows:
        P.require(type(row) is dict and set(row) == {"path", "bytes", "sha256", "git_blob"},
                  "original migration identity fields differ")
        name = P.relative(row["path"])
        P.require(name.parent == MIGRATIONS and name.suffix == ".sql", "migration escaped its exact source root")
        names.append(name.name)
        path = repository / name
        identity = run.remember(path)
        P.require(all(identity[key] == row[key] for key in ("bytes", "sha256")), "original migration bytes differ")
        raw = P.bound_read(path, identity)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        P.require(blob == row["git_blob"], "original migration Git object differs")
        pieces.extend([("-- original " + row["path"] + "\n").encode(), raw, b"\n"])
    P.require(names == sorted(set(names)), "duplicate or unordered migration record")
    actual = P.inventory(repository / MIGRATIONS)
    P.require(set(actual) == set(names), "current migration inventory differs from the original sixteen")
    combined = b"".join(pieces)
    expected = {"bytes": metadata["combined_bytes"], "sha256": metadata["combined_sha256"]}
    P.require(expected == ORIGINAL_SCHEMA and len(combined) == expected["bytes"]
              and hashlib.sha256(combined).hexdigest() == expected["sha256"],
              "combined original schema differs")
    return combined


def generate(package, repository, output):
    P.require(repository == Path(__file__).resolve().parent.parent, "fixture repository differs from its executing source")
    P.require(output.is_absolute() and output.resolve() == output and not output.exists()
              and not output.is_relative_to(repository) and not output.is_relative_to(package),
              "fixture output must be fresh, canonical and outside the inputs")
    output.mkdir(mode=0o700)
    run = P.Build(output)
    run.report = {"schema": SCHEMA, "status": "running", "commands": [],
                  "whole_product_writer_qualified": False, "old_v6_identity_supplied": False,
                  "rust_static_archive_tests_executed": False,
                  "fixture_linkage": "admitted-pre-localization-objects"}
    try:
        admitted, _ = K.admit(package, repository, output, "x86_64-unknown-linux-gnu")
        binding_path = admitted / "cargo-binding.json"
        binding = P.preparation.decode(P.bound_read(binding_path, run.remember(binding_path)))
        for name, expected in binding["input_identities"].items():
            P.require(run.remember(Path(name)) == expected, "admitted package input changed before fixture creation")
        run.report["package_admission"] = P.regular(binding_path)
        build = P.preparation.decode(P.bound_read(package / "build.json", run.remember(package / "build.json")))
        origin = Path(build["library"]["path"]).parent.parent
        custody = K.Admission(package)
        seal = custody.seal(build["pretest_seal"], origin)
        sealed = {row["member"]: row for row in seal["members"]}
        manifest = P.preparation.decode(P.bound_read(package / "source-manifest.json", run.remember(package / "source-manifest.json")))
        names = ["native/settlement-entry.o"] + ["native/" + str(index) + "-" + Path(name).stem + ".o"
                 for index, name in enumerate(manifest["c_sources"])] + ["native/sqlite3.o"]
        objects = []
        for name in names:
            P.require(name in sealed, "fixture object was not sealed by the source producer")
            row = {key: value for key, value in sealed[name].items() if key != "member"}
            path = custody.relocated(row, origin)
            run.remember(path)
            objects.append(path)
        run.report["actual_native_objects"] = [P.regular(path) for path in objects]
        schema = output / "current-memory-schema.sql"
        P.put(schema, schema_bytes(repository, run))
        run.remember(schema)
        control = repository / TESTS / "resource_controls-v3.c"
        row = run.remember(control)
        P.require(all(row[key] == ORIGINAL_CONTROL[key] for key in ORIGINAL_CONTROL), "frozen original C controls differ")
        retained = output / "resource_controls-v3.c"
        P.retain(control, retained, row)
        run.remember(retained)
        compiler = Path(build["host_tools"]["gcc"]["path"])
        compiler_row = run.remember(compiler)
        P.require(compiler_row == build["host_tools"]["gcc"], "fixture compiler differs from the source producer")
        compiler_copy = output / "retained-fixture-compiler"
        P.retain(compiler, compiler_copy, compiler_row)
        run.report["compiler_custody"] = {"original": compiler_row, "retained": run.remember(compiler_copy),
                                         "replay_executes_compiler": False}
        contract = P.preparation.decode(P.bound_read(package / "package-contract.json", run.remember(package / "package-contract.json")))
        binary = output / "original-resource-controls"
        run.command("compile-original-resource-controls", [compiler, *contract["c_flags"],
                    "-I" + str(package / "source/native"), "-I" + str(package / "sqlite/sqlite3"),
                    retained, *objects, "-Wl,--wrap=sqlite3_exec", "-Wl,--wrap=sqlite3_close",
                    "-Wl,-z,noexecstack", "-Wl,--build-id=none", "-pthread", "-ldl", "-lm", "-o", binary], timeout=60)
        run.remember(binary)
        P.retain(binary, output / "retained-original-resource-controls", run.inputs[str(binary)])
        run.report["pretest_seal"] = run.seal("fixtures-pretest.zip", [p for p in output.rglob("*") if p.is_file()])
        fixtures = output / "databases"
        fixtures.mkdir(mode=0o700)
        results = []
        for name in CASES:
            database = fixtures / (name + ".sqlite")
            command = run.command("generate-" + name, [binary, name, schema, database], timeout=30)
            result = P.preparation.decode(P.bound_read(Path(command["stdout"]["path"]), command["stdout"]))
            P.require(set(result) == {"case", "calls", "passed", "unknown_session_retained_until_process_exit"}
                      and result["case"] == name and result["passed"] is True
                      and type(result["calls"]) is int and result["calls"] > 0
                      and result["unknown_session_retained_until_process_exit"] is False,
                      "original fixture control did not confirm actual successful resource release")
            P.require(command["stderr"]["bytes"] == 0, "original fixture control emitted unexpected diagnostics")
            results.append(result)
            run.remember(database)
        P.require(set(P.inventory(fixtures)) == {name + ".sqlite" for name in CASES},
                  "closed fixture inventory contains missing databases or live sidecars")
        custody.unchanged()
        run.check_inputs()
        run.report.update(status="passed", repository=str(repository), package=str(package), output=str(output),
                          original_control_results=results, input_identities=run.inputs, all_inputs_unchanged=True,
                          environment={"HSO7_BOUNDARY_FIXTURES": str(fixtures)})
    except BaseException as error:
        run.report.update(status="failed", error=type(error).__name__ + ": " + str(error),
                          traceback=traceback.format_exc(), all_inputs_unchanged=False)
        raise
    finally:
        P.save(output / "fixture-observation.json", run.report)
        completed = run.seal("fixtures-completion.zip", [p for p in output.rglob("*") if p.is_file()])
        P.save(output / "fixtures.json", {**run.report, "completion_seal": completed})
    return replay(output, package, repository)


def original_path(value):
    P.require(type(value) is str, "original role path must be text")
    path = Path(value)
    P.require(path.is_absolute() and str(path) == value and ".." not in path.parts,
              "invalid original absolute role path")
    return path


class Transport:
    """Map sealed roles without reading or rewriting original runner paths."""
    def __init__(self, reader, report, repository, package, output):
        self.reader = reader
        self.report = report
        self.original = {name: original_path(report[name]) for name in ("repository", "package", "output")}
        self.current = {"repository": repository, "package": package, "output": output}
        self.roles = sorted(self.original, key=lambda name: len(self.original[name].parts), reverse=True)
        P.require(len(set(self.original.values())) == 3 and len(set(self.current.values())) == 3,
                  "fixture roles must have distinct roots")
        for roles in (self.original, self.current):
            P.require(not roles["output"].is_relative_to(roles["repository"])
                      and not roles["output"].is_relative_to(roles["package"]),
                      "fixture output overlaps an input role")

    def locate(self, row):
        P.require(type(row) is dict and set(row) == {"path", "bytes", "sha256", "mode"},
                  "invalid fixture input identity")
        original = original_path(row["path"])
        for role in self.roles:
            if original.is_relative_to(self.original[role]):
                member = original.relative_to(self.original[role]).as_posix()
                return self.current[role] / P.relative(member)
        custody = self.report["compiler_custody"]
        P.require(row == custody["original"], "fixture input has no declared transport role")
        retained = custody["retained"]
        P.require(retained["path"] == str(self.original["output"] / "retained-fixture-compiler"),
                  "compiler custody escapes fixture output")
        P.require(all(row[key] == retained[key] for key in ("bytes", "sha256", "mode")),
                  "retained compiler differs from its original executed bytes")
        return self.current["output"] / "retained-fixture-compiler"

    def read_identity(self, row):
        path = self.locate(row)
        actual = P.regular(path)
        P.require(all(actual[key] == row[key] for key in ("bytes", "sha256", "mode")),
                  "current fixture input differs from its sealed role: " + str(path))
        self.reader.read(path, actual)
        return actual


def replay_package(transport, report, package, repository):
    reader = transport.reader
    recorded_path = Path(transport.read_identity(report["package_admission"])["path"])
    recorded = reader.decode(recorded_path)
    P.require(recorded.get("schema") == K.SCHEMA
              and recorded.get("target") == "x86_64-unknown-linux-gnu"
              and recorded.get("package") == str(transport.original["package"])
              and recorded.get("whole_product_writer_qualified") is False,
              "fixture package admission has invalid original roles")
    expected = {}
    for name, row in recorded["input_identities"].items():
        P.require(name == row["path"] and report["input_identities"].get(name) == row,
                  "fixture omitted an original admitted package input")
        current = transport.read_identity(row)
        P.require(current["path"] not in expected, "package transport aliases input roles")
        expected[current["path"]] = current
    P.require(recorded["input_count"] == len(expected), "original package admission count differs")
    # Re-execute the real current package admission without altering the sealed
    # fixture tree. The temporary archive copy is not historical build evidence.
    with tempfile.TemporaryDirectory(prefix="sqlite-v7-fixture-replay-") as directory:
        admitted, _ = K.admit(package, repository, Path(directory).resolve(), "x86_64-unknown-linux-gnu")
        path = admitted / "cargo-binding.json"
        current = P.preparation.decode(P.bound_read(path, P.regular(path)))
        P.require(current["input_identities"] == expected
                  and current["input_count"] == len(expected),
                  "current package/source closure differs from original fixture inputs")
        source = transport.read_identity(recorded["source_manifest"])
        archive = transport.read_identity(recorded["archive"])
        P.require(source == current["source_manifest"]
                  and all(archive[key] == current["archive"][key] for key in ("bytes", "sha256", "mode")),
                  "current package archive or source manifest differs")


def replay(output, package, repository):
    P.require(repository == Path(__file__).resolve().parent.parent, "fixture replay source differs")
    for path in (repository, package, output):
        P.require(path.is_absolute() and path.is_dir() and path.resolve(strict=True) == path,
                  "current fixture replay roles must be canonical directories")
    reader = K.Admission(output)
    report = reader.decode(output / "fixtures.json")
    P.require(report.get("schema") == SCHEMA and report.get("status") == "passed"
              and report.get("all_inputs_unchanged") is True
              and report.get("whole_product_writer_qualified") is False
              and report.get("old_v6_identity_supplied") is False
              and report.get("rust_static_archive_tests_executed") is False
              and report.get("fixture_linkage") == "admitted-pre-localization-objects",
              "fixture replay has no successful original execution")
    transport = Transport(reader, report, repository, package, output)
    original = transport.original["output"]
    completed = reader.decode(output / "fixture-observation.json")
    P.require({key: value for key, value in report.items() if key != "completion_seal"} == completed,
              "fixture report differs from its original completion observation")
    P.require(report["environment"] == {"HSO7_BOUNDARY_FIXTURES": str(original / "databases")},
              "original fixture environment is not bound to its output role")
    completion = reader.seal(report["completion_seal"], original)
    reader.seal(report["pretest_seal"], original)
    expected_files = {row["member"] for row in completion["members"]}
    expected_files.update({Path(report["completion_seal"]["path"]).relative_to(original).as_posix(),
                           Path(completion["archive"]["path"]).relative_to(original).as_posix(), "fixtures.json"})
    P.require(set(P.inventory(output)) == expected_files, "fixture transport file inventory differs")
    custody = report["compiler_custody"]
    P.require(set(custody) == {"original", "retained", "replay_executes_compiler"}
              and custody["replay_executes_compiler"] is False,
              "compiler evidence is not separated from current replay")
    transport.read_identity(custody["original"])
    transport.read_identity(custody["retained"])
    for name, row in report["input_identities"].items():
        P.require(name == row["path"], "fixture input key differs from its identity")
        transport.read_identity(row)
    replay_package(transport, report, package, repository)

    class RecordedInputs:
        def remember(self, path):
            row = P.regular(path)
            P.require(reader.inputs.get(str(path)) == row, "current source was not an original fixture input")
            return row

    schema = schema_bytes(repository, RecordedInputs())
    P.require(reader.read(output / "current-memory-schema.sql") == schema,
              "retained schema differs from current original migrations")
    control = reader.read(repository / TESTS / "resource_controls-v3.c")
    P.require(len(control) == ORIGINAL_CONTROL["bytes"]
              and hashlib.sha256(control).hexdigest() == ORIGINAL_CONTROL["sha256"]
              and reader.read(output / "resource_controls-v3.c") == control,
              "original C fixture control differs")
    results = report["original_control_results"]
    P.require(type(results) is list and len(results) == len(CASES), "original fixture case count differs")
    for name, result in zip(CASES, results, strict=True):
        P.require(set(result) == {"case", "calls", "passed", "unknown_session_retained_until_process_exit"}
                  and result["case"] == name and result["passed"] is True
                  and type(result["calls"]) is int and result["calls"] > 0
                  and result["unknown_session_retained_until_process_exit"] is False,
                  "original fixture case did not confirm actual release")
    commands = report["commands"]
    P.require([row["name"] for row in commands] ==
              ["compile-original-resource-controls", *["generate-" + name for name in CASES]],
              "fixture command inventory differs")
    contract = reader.decode(package / "package-contract.json")
    manifest = reader.decode(package / "source-manifest.json")
    build = reader.decode(package / "build.json")
    P.require(custody["original"] == build["host_tools"]["gcc"], "original compiler differs from package execution")
    object_names = ["native/settlement-entry.o"] + ["native/" + str(index) + "-" + Path(name).stem + ".o"
                    for index, name in enumerate(manifest["c_sources"])] + ["native/sqlite3.o"]
    original_package = transport.original["package"]
    P.require([row["path"] for row in report["actual_native_objects"]] ==
              [str(original_package / name) for name in object_names], "original native object roles differ")
    for row in report["actual_native_objects"]:
        transport.read_identity(row)
    compile_argv = [custody["original"]["path"], *contract["c_flags"],
                   "-I" + str(original_package / "source/native"), "-I" + str(original_package / "sqlite/sqlite3"),
                   str(original / "resource_controls-v3.c"), *[str(original_package / name) for name in object_names],
                   "-Wl,--wrap=sqlite3_exec", "-Wl,--wrap=sqlite3_close",
                   "-Wl,-z,noexecstack", "-Wl,--build-id=none", "-pthread", "-ldl", "-lm",
                   "-o", str(original / "original-resource-controls")]
    P.require(commands[0]["argv"] == compile_argv and commands[0]["timeout_seconds"] == 60,
              "original fixture compile command differs")
    for row in commands:
        P.require(row["returncode"] == 0 and row["timed_out"] is False and row["cwd"] == str(original),
                  "fixture command did not complete in its original output")
        for stream in ("stdout", "stderr"):
            P.require(row[stream]["path"] == str(original / (row["name"] + "." + stream)),
                      "fixture command log escaped its original role")
            reader.relocated(row[stream], original)
    for name, result, command in zip(CASES, results, commands[1:], strict=True):
        P.require(command["argv"] == [str(original / "original-resource-controls"), name,
                  str(original / "current-memory-schema.sql"), str(original / "databases" / (name + ".sqlite"))]
                  and command["timeout_seconds"] == 30 and command["stderr"]["bytes"] == 0,
                  "original C fixture command or budget differs")
        observed = reader.decode(output / ("generate-" + name + ".stdout"))
        P.require(observed == result, "fixture control result differs from the original stdout")
    P.require(set(P.inventory(output / "databases")) == {name + ".sqlite" for name in CASES},
              "transported fixture contains live sidecars or missing databases")
    P.require(reader.read(output / "original-resource-controls") == reader.read(output / "retained-original-resource-controls"),
              "retained original fixture executable differs")
    reader.unchanged()
    return {"receipt": P.regular(output / "fixtures.json"),
            "environment": {"HSO7_BOUNDARY_FIXTURES": str(output / "databases")},
            "original_control_results": results, "whole_product_writer_qualified": False,
            "rust_static_archive_tests_executed": False, "replay_executes_compiler": False,
            "transport": {"original": {key: str(value) for key, value in transport.original.items()},
                          "current": {key: str(value) for key, value in transport.current.items()}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "repository", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    for name in ("LD_PRELOAD", "LD_LIBRARY_PATH", "CFLAGS", "CPPFLAGS", "LDFLAGS", "CPATH",
                 "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "COMPILER_PATH", "GCC_EXEC_PREFIX"):
        os.environ.pop(name, None)
    os.umask(0o077)
    result = replay(args.output, args.package, args.repository) if args.replay else generate(args.package, args.repository, args.output)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
