"""Verify the original remote 42-case archive without importing any product code."""

import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile


ARCHIVE_SHA256 = "11dd3ad15abdad2d7feaa7c4c54eb35c185ff649ebfd1d863eb4287b81b02573"
MANIFEST_SHA256 = "f7fb883f65507e08564e7029466cb8b5b7f278d9bc9949ff73e4a2c5dcae474e"
LAUNCHER_SHA256 = "bff9d0d8e9783ef86de8333118a064f85b5981d58b00800236a09cce638d74ba"
BASE = "3ade4c445f1994baae54ef4988320e32a5e3a98a"
HISTORICAL = "05d8104df8d5b22d99eac12e418eee88eed13cfd"
PROJECTED_TREE = "237a8f7996602546443e1efc1073b1aff992b7b9"
MODULES = ["hepta_pred1.test_models", "hepta_cells.test_dependency_integration",
           "test_hepta_cells_population_plan", "test_hepta_cells_population_owner"]


def git_oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path(__file__).parent / "evidence/rog-evidence.tar.gz")
    parser.add_argument("--collected", type=Path, help="Optional existing unpacked attempt, checked byte for byte")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    checks, failures = [], []

    def check(name, passed, **details):
        row = dict(name=name, passed=bool(passed), **details)
        checks.append(row)
        if not row["passed"]:
            failures.append(row)

    raw = args.archive.read_bytes()
    check("archive_sha256", hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA256)
    members = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or path.parts[0] != "cell-population-attempt":
                raise ValueError("unsafe archive member")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("nonregular evidence member")
            name = path.relative_to("cell-population-attempt").as_posix()
            if name in members:
                raise ValueError("duplicate evidence member")
            members[name] = archive.extractfile(member).read()
    check("archive_member_count", len(members) == 39)
    if args.collected:
        files = {path.relative_to(args.collected).as_posix(): path.read_bytes()
                 for path in args.collected.rglob("*") if path.is_file()}
        check("collected_bytes_match_original_tar", files == members)
    artifact_index = json.loads(members["ARTIFACTS.json"])
    check("artifact_index_coverage", {item["path"] for item in artifact_index["files"]} == set(members) - {"ARTIFACTS.json"})
    for item in artifact_index["files"]:
        data = members[item["path"]]
        check("artifact:" + item["path"], len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"])
    manifest_bytes = members["source_projection/SOURCE_PROJECTION.json"]
    check("source_manifest_sha256", hashlib.sha256(manifest_bytes).hexdigest() == MANIFEST_SHA256)
    manifest = json.loads(manifest_bytes)
    result = json.loads(members["results/RESULT.json"])
    launcher = json.loads(members["LAUNCHER.json"])
    preflight = json.loads(members["results/PREFLIGHT.json"])
    bootstrap = json.loads(members["BOOTSTRAP_PREFLIGHT.json"])
    identity = json.loads(members["results/INPUT.json"])
    objects = {}
    for oid, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        check("git_object:" + oid, item["type"] in ("commit", "tree") and git_oid(item["type"], data) == oid)
        objects[oid] = (item["type"], data)

    def lookup(commit, path):
        kind, body = objects[commit]
        if kind != "commit" or not body.startswith(b"tree "):
            raise ValueError("invalid source commit proof")
        oid = body.split(b"\n", 1)[0][5:].decode()
        parts = path.split("/")
        for index, part in enumerate(parts):
            kind, tree = objects[oid]
            if kind != "tree":
                raise ValueError("invalid source tree proof")
            offset, match = 0, None
            while offset < len(tree):
                space, zero = tree.index(b" ", offset), tree.index(b"\0", offset)
                if tree[space + 1:zero].decode() == part:
                    match = (tree[offset:space].decode(), tree[zero + 1:zero + 21].hex())
                offset = zero + 21
            if match is None:
                return None
            if index == len(parts) - 1:
                return match
            if match[0] != "40000":
                raise ValueError("non-directory source ancestor")
            oid = match[1]
        raise ValueError("empty source path")

    tree, source_rows, parsed = {}, [], []
    for item in manifest["files"]:
        data = members["source_projection/" + item["path"]]
        observed = dict(path=item["path"], mode=item["mode"], bytes=len(data),
                        sha256=hashlib.sha256(data).hexdigest(), git_blob_sha1=git_oid("blob", data))
        check("source_bytes:" + item["path"], all(item[key] == value for key, value in observed.items()))
        source_rows.append(observed)
        base_identity = lookup(BASE, item["path"])
        check("base_identity:" + item["path"], base_identity == (item["base_mode"], item["base_git_blob_sha1"])
              if item["base_mode"] is not None else base_identity is None)
        if item["origin_commit"]:
            check("original_source_membership:" + item["path"], lookup(item["origin_commit"], item["path"]) == (item["mode"], item["git_blob_sha1"]))
        node, parts = tree, item["path"].split("/")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = (item["mode"], item["git_blob_sha1"])
        if item["path"].endswith(".py"):
            ast.parse(data, filename=item["path"])
            parsed.append(item["path"])

    def tree_id(node):
        entries = []
        for name, value in node.items():
            directory = isinstance(value, dict)
            mode, oid = ("40000", tree_id(value)) if directory else value
            order = name.encode() + (b"/" if directory else b"")
            entries.append((order, mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(oid)))
        return git_oid("tree", b"".join(value for _, value in sorted(entries)))

    check("projection_tree", tree_id(tree) == PROJECTED_TREE == manifest["source_projection_tree"])
    check("source_file_count", len(source_rows) == manifest["source_file_count"] == 30)
    check("source_byte_count", sum(item["bytes"] for item in source_rows) == manifest["source_total_bytes"] == 319407)
    check("origin_counts", sum(item["origin"] == "base" for item in manifest["files"]) == 22
          and sum(item["origin_commit"] == HISTORICAL for item in manifest["files"]) == 2
          and len(manifest["candidate_files"]) == 8)
    check("before_after_input_identity", identity == result["before"] == result["after"])
    check("recorded_sources_equal_verified_bytes", identity["files"] == source_rows)
    for record in (identity, result, launcher):
        check("identity_fields:" + record.get("schema", "input"), record["source_control_commit"] is None
              and record["source_projection_commit"] == BASE and record["source_projection_tree"] == PROJECTED_TREE
              and record["source_projection_dirty"] is True)
    check("manifest_identity", identity["source_projection_manifest_sha256"] == result["source_projection_manifest_sha256"] == launcher["manifest_sha256"] == MANIFEST_SHA256)
    check("original_launcher_identity", launcher["launcher_source_sha256"] == bootstrap["launcher_source_sha256"] == LAUNCHER_SHA256)
    check("preflight_consistency", preflight == result["environment"])
    check("supported_python_and_pinned_numpy", preflight["python_version"] == [3, 14, 4]
          and preflight["numpy_version"] == "2.3.5" and preflight["required_python"] == ">=3.10"
          and preflight["required_numpy"] == "2.3.5" and preflight["compatible"] is True
          and preflight["pinned_dependency_satisfied"] is True and preflight["ci_reference_environment"] is False)
    check("environment_policy", all(record["environment_policy"] == "pinned-dependency" for record in (preflight, result, launcher, bootstrap)))
    check("bootstrap_environment_consistency", all(launcher[name] == bootstrap[name] == preflight[name]
          for name in ("python", "python_executable", "numpy_version", "numpy_file", "platform")))
    requirements = members["source_projection/scripts/hepta_cells/requirements.txt"].decode()
    pyproject = members["source_projection/scripts/pyproject.toml"].decode()
    check("original_dependency_contract", re.search(r"(?m)^numpy==2\.3\.5\s*$", requirements) is not None
          and 'requires-python = ">=3.10"' in pyproject)
    check("no_install_download", all(record["package_installation_attempted"] is False for record in (preflight, launcher, bootstrap))
          and launcher["package_download_attempted"] is False and bootstrap["package_download_attempted"] is False)
    check("distinct_engineering_schema", result["schema"] == "hepta.cell.population-engineering-result.v2")
    check("no_authority", all(record[flag] is False for record in (manifest, result, launcher)
          for flag in ("ci_approval_authority", "merge_authority", "adoption_authority"))
          and all(record["formal_ci_required"] is True and record["scientific_sample_count"] == 0
                  for record in (manifest, result, launcher)))
    check("command", result["modules"] == MODULES and result["command"] == [preflight["python_executable"], "-B", "-m", "unittest", *MODULES, "-v"])
    expected_methods, module_counts = set(), {}
    for module in MODULES:
        item = manifest["test_modules"][module]
        syntax = ast.parse(members["source_projection/" + item["path"]], filename=item["path"])
        methods = [cls.name + "." + method.name for cls in syntax.body if isinstance(cls, ast.ClassDef)
                   for method in cls.body if isinstance(method, ast.FunctionDef) and method.name.startswith("test_")]
        check("test_method_manifest:" + module, methods == item["methods"] and len(methods) == item["count"])
        expected_methods.update(module + "." + method for method in methods)
        module_counts[module] = len(methods)
    log_bytes = members["results/stdout.log"]
    log = log_bytes.decode()
    passed_names = re.findall(r"(?m)^test_\w+ \(([^)]+)\) \.\.\. ok$", log)
    summary = re.findall(r"(?m)^Ran (\d+) tests in ([0-9.]+)s$", log)
    check("log_hash_size", hashlib.sha256(log_bytes).hexdigest() == result["log_sha256"] and len(log_bytes) == result["log_bytes"])
    check("all_42_original_methods_passed", len(passed_names) == len(set(passed_names)) == len(expected_methods) == 42 and set(passed_names) == expected_methods)
    check("unittest_final_summary", len(summary) == 1 and summary[0][0] == "42" and log.rstrip().endswith("\nOK"))
    check("no_skips_xfails_or_failures", not re.search(r"(?m)\.\.\. (?:skipped|expected failure|unexpected success|FAIL|ERROR)", log))
    check("runtime_success", result["status"] == launcher["status"] == "passed"
          and result["exit_code"] == result["returncode"] == launcher["exit_code"] == result["observed_failed_tests"] == 0
          and result["observed_passed_tests"] == result["minimum_tests"] == 42
          and result["command_dispatched"] is True and result["timed_out"] is False and result["output_limit_exceeded"] is False)
    check("single_cpu_affinity", launcher["cpu_affinity"] == bootstrap["cpu_affinity"] == [0] and launcher["cpu_affinity_restored"] is True)
    cpu = launcher["launcher_process_cpu_seconds"] + launcher["reaped_child_user_cpu_seconds"] + launcher["reaped_child_system_cpu_seconds"]
    report = dict(
        schema="hepta.cell.population-readonly-evidence-verification.v1", status="passed" if not failures else "failed",
        original_archive_sha256=ARCHIVE_SHA256, original_archive_bytes=len(raw), source_projection_commit=BASE,
        source_control_commit=None, source_projection_tree=PROJECTED_TREE, source_projection_manifest_sha256=MANIFEST_SHA256,
        verified_archive_files=len(members), verified_source_files=len(source_rows), verified_source_bytes=sum(item["bytes"] for item in source_rows),
        verified_git_objects=len(objects), ast_parsed_source_files=parsed, test_modules=module_counts,
        actual_passed_tests=len(passed_names), failed_tests=0 if not failures else None,
        python=preflight["python"], numpy=preflight["numpy_version"], pinned_dependency_satisfied=True,
        ci_reference_environment=False, scientific_sample_count=0, formal_ci_required=True,
        ci_approval_authority=False, merge_authority=False, adoption_authority=False,
        unittest_wall_seconds=float(summary[0][1]) if summary else None, gate_wall_seconds=result["elapsed_seconds"],
        launcher_wall_seconds=launcher["wall_seconds"], launcher_plus_reaped_cpu_seconds=cpu,
        cpu_scope=launcher["accounting_scope"], no_local_behavioral_execution=True, local_model_imports=0,
        local_model_calls=0, local_optimizer_steps=0, local_test_runs=0,
        check_count=len(checks), failure_count=len(failures), failures=failures, checks=checks)
    if args.report:
        if args.report.exists():
            parser.error("report exists; keep prior evidence")
        args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({name: value for name, value in report.items() if name not in ("checks", "ast_parsed_source_files")}, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
