"""Inspect the frozen 54-test archive; never import or run project/dependency code."""

import argparse
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import struct
import tarfile
import traceback
import zipfile


BASE = "813f003360a43273308903438e70c10a6926978b"
LEGACY = "3ade4c445f1994baae54ef4988320e32a5e3a98a"
SOURCE_SHA = "41ab80979b7b5ae189d30328ff3e40a94ee9c5651b4105273dcbf61d04e9acd7"
MANIFEST_SHA = "af1efb716229745c6cdedd770f669e739faaef5f04382aaf48c6d66c1cda83fb"
TREE = "b8842d97ed5cfc4e509c6d110445a76b46189a22"
LEGACY_FIXTURE_SHA = "0873a938bb89bf00c805da7aa3eee908bbaa97e11d422251ca815c2ba61ad20e"
MODULES = ["hepta_pred1.test_models", "hepta_cells.test_dependency_integration",
           "test_hepta_cells_population_plan", "test_hepta_cells_population_owner", "hepta_cells.test_head_width"]


def oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verbose_method_records(log):
    """Bind each unittest method to its terminal status, retaining diagnostics.

    Python warnings may interrupt the usual single-line ``... ok`` record.
    This parser never counts a bare ``ok`` without a preceding unique method
    header, and never consumes a following method's status for an earlier one.
    The separate verifier gates still require the exact 54 source method IDs,
    every status to be ok, and the sole final 54/OK summary.
    """
    separators = list(re.finditer(r"(?m)^-{70}\n(?=Ran \d+ tests in [0-9.]+s$)", log))
    if len(separators) != 1:
        raise ValueError("expected one unittest result separator")
    body = log[:separators[0].start()].rstrip()
    headers = list(re.finditer(r"(?m)^(test_\w+) \(([^\n)]+)\) \.\.\. ", body))
    if not headers or body[:headers[0].start()].strip():
        raise ValueError("unbound output before unittest method records")
    records = []
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(body)
        lines = body[header.end():end].strip().splitlines()
        if not lines or not header[2].endswith("." + header[1]):
            raise ValueError("missing or mismatched unittest method status")
        if any(re.fullmatch(r"ok|FAIL|ERROR|skipped(?: .*)?|expected failure|unexpected success", line.strip())
               for line in lines[:-1]):
            raise ValueError("multiple terminal statuses within one unittest method")
        records.append(dict(method=header[2], terminal_status=lines[-1], diagnostics=lines[:-1]))
    return records


def npz_arrays(data):
    """Read NPY storage descriptions and bytes only, without NumPy or pickle."""
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if not name.endswith(".npy") or "/" in name or name[:-4] in arrays:
                raise ValueError("unexpected NPZ member")
            raw = archive.read(name)
            if not raw.startswith(b"\x93NUMPY") or raw[6:8] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
                raise ValueError("unknown NPY encoding")
            width = 2 if raw[6] == 1 else 4
            end = 8 + width + int.from_bytes(raw[8:8 + width], "little")
            header = ast.literal_eval(raw[8 + width:end].decode("utf-8" if raw[6] == 3 else "latin1"))
            if not isinstance(header["descr"], str) or "O" in header["descr"]:
                raise ValueError("object/structured arrays are outside this verifier")
            arrays[name[:-4]] = (header["descr"], header["fortran_order"], header["shape"], raw[end:])
    return arrays


def verify(args, report):
    checks, failures = report["checks"], report["failures"]

    def check(name, passed, **details):
        row = dict(name=name, passed=bool(passed), **details)
        checks.append(row)
        if not passed:
            failures.append(row)

    raw = args.archive.read_bytes()
    report.update(archive_sha256=hashlib.sha256(raw).hexdigest(), archive_bytes=len(raw))
    check("collected_archive_identity", report["archive_sha256"] == args.archive_sha256)
    members = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or ".git" in path.parts or path.parts[0] != "head-width-attempt":
                raise ValueError("unsafe archive member")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("nonregular archive member")
            name = path.relative_to("head-width-attempt").as_posix()
            if name in members:
                raise ValueError("duplicate archive member")
            members[name] = archive.extractfile(member).read()
    report["archive_files"] = len(members)
    if args.collected:
        files = {path.relative_to(args.collected).as_posix(): path.read_bytes()
                 for path in args.collected.rglob("*") if path.is_file()}
        check("unpacked_matches_original", files == members)
    index = json.loads(members["ARTIFACTS.json"])
    check("index_covers_all_original_files", {item["path"] for item in index["files"]} == set(members) - {"ARTIFACTS.json"})
    for item in index["files"]:
        data = members[item["path"]]
        check("archive_bytes:" + item["path"], len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"])
    check("original_launcher_bytes", hashlib.sha256(members["launcher_source.py"]).hexdigest() == SOURCE_SHA)
    manifest_data = members["source_projection/SOURCE_PROJECTION.json"]
    check("frozen_manifest", hashlib.sha256(manifest_data).hexdigest() == MANIFEST_SHA)
    manifest = json.loads(manifest_data)
    objects = {}
    for object_sha, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        check("git_object:" + object_sha, item["type"] in ("commit", "tree") and oid(item["type"], data) == object_sha)
        objects[object_sha] = (item["type"], data)

    def lookup(commit, path):
        kind, body = objects[commit]
        if kind != "commit" or not body.startswith(b"tree "):
            raise ValueError("invalid commit proof")
        tree_sha = body.split(b"\n", 1)[0][5:].decode()
        parts = path.split("/")
        for index, part in enumerate(parts):
            kind, tree_data = objects[tree_sha]
            if kind != "tree":
                raise ValueError("invalid tree proof")
            offset, entry = 0, None
            while offset < len(tree_data):
                space, zero = tree_data.index(b" ", offset), tree_data.index(b"\0", offset)
                if tree_data[space + 1:zero].decode() == part:
                    entry = (tree_data[offset:space].decode(), tree_data[zero + 1:zero + 21].hex())
                offset = zero + 21
            if entry is None:
                return None
            if index == len(parts) - 1:
                return entry
            if entry[0] != "40000":
                raise ValueError("non-directory ancestor")
            tree_sha = entry[1]
        raise ValueError("empty source path")

    tree, sources = {}, []
    for item in manifest["files"]:
        data = members["source_projection/" + item["path"]]
        row = dict(path=item["path"], mode=item["mode"], bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), git_blob_sha1=oid("blob", data))
        check("source_bytes:" + item["path"], all(item[key] == value for key, value in row.items()))
        sources.append(row)
        base = None if item["base_git_blob_sha1"] is None else (item["base_mode"], item["base_git_blob_sha1"])
        check("base_membership:" + item["path"], lookup(BASE, item["path"]) == base)
        if item["origin_commit"]:
            check("original_membership:" + item["path"], lookup(item["origin_commit"], item["path"]) == (item["mode"], item["git_blob_sha1"]))
        node, parts = tree, item["path"].split("/")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = (item["mode"], item["git_blob_sha1"])
        if item["path"].endswith(".py"):
            ast.parse(data, filename=item["path"])

    def tree_oid(node):
        entries = []
        for name, item in node.items():
            directory = isinstance(item, dict)
            mode, child = ("40000", tree_oid(item)) if directory else item
            entries.append((name.encode() + (b"/" if directory else b""), mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(child)))
        return oid("tree", b"".join(value for _, value in sorted(entries)))

    check("projection_tree", tree_oid(tree) == TREE == manifest["source_projection_tree"])
    check("projection_inventory", len(sources) == manifest["source_file_count"] == 32 and len(objects) == 8
          and len(manifest["candidate_files"]) == 11 and sum(item["bytes"] for item in sources) == manifest["source_total_bytes"] == 406997)
    result, preflight, identity, launcher, bootstrap = [json.loads(members[name]) for name in
        ("results/RESULT.json", "results/PREFLIGHT.json", "results/INPUT.json", "LAUNCHER.json", "DEPENDENCY_BOOTSTRAP.json")]
    check("source_unchanged", result["before"] == result["after"] == identity and identity["files"] == sources)
    check("preflight_bound", preflight == result["environment"])
    check("source_identity", all(item["source_control_commit"] is None and item["source_projection_commit"] == BASE
          and item["source_projection_tree"] == TREE and item["source_projection_dirty"] is True for item in (identity, result, launcher)))
    check("manifest_identity", identity["source_projection_manifest_sha256"] == result["source_projection_manifest_sha256"] == launcher["manifest_sha256"] == MANIFEST_SHA)
    check("launcher_identity", launcher["launcher_source_sha256"] == SOURCE_SHA)
    check("runtime_environment", preflight["python_version"][:2] >= [3, 10] and preflight["numpy_version"] == "2.3.5"
          and preflight["pinned_dependency_satisfied"] is True and preflight["compatible"] is True
          and all(item["environment_policy"] == "pinned-dependency" for item in (result, launcher, preflight)))
    check("required_environment", preflight["required_python"] == ">=3.10" and preflight["required_numpy"] == "2.3.5"
          and re.search(rb"(?m)^numpy==2\.3\.5\s*$", members["source_projection/scripts/hepta_cells/requirements.txt"]) is not None
          and b'requires-python = ">=3.10"' in members["source_projection/scripts/pyproject.toml"])
    check("environment_record_consistency", all(launcher[name] == preflight[name] for name in ("numpy_version", "numpy_file", "python", "python_executable", "platform")))
    if bootstrap["policy"] == "isolated-numpy-pin":
        target = PurePosixPath(bootstrap["dependency_target"])
        check("isolated_dependency_identity", target.is_relative_to(PurePosixPath("/tmp"))
              and str(target) == preflight["dependency_target"]
              and PurePosixPath(preflight["numpy_file"]).is_relative_to(target)
              and preflight["isolated_dependency_verified"] is True)
        command = bootstrap["install_command"]
        check("sole_pinned_install", command == [preflight["python_executable"], "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
              "install", "--no-input", "--no-cache-dir", "--no-compile", "--only-binary=:all:", "--no-deps", "--target", str(target),
              "--report", str(target.parent / "pip-report.json"), "numpy==2.3.5"])
        pip_report = members["pip-report.json"]
        distributions = [item["metadata"] for item in json.loads(pip_report)["install"]]
        check("pip_report", hashlib.sha256(pip_report).hexdigest() == bootstrap["pip_report_sha256"] and len(distributions) == 1
              and distributions[0]["name"].lower() == "numpy" and distributions[0]["version"] == "2.3.5")
        pip_output = members["pip.stdout.log"]
        check("pip_execution", bootstrap["status"] == "installed" and bootstrap["returncode"] == 0
              and bootstrap["timed_out"] is False and bootstrap["output_limit_exceeded"] is False
              and bootstrap["timeout_seconds"] == 45 and len(pip_output) == bootstrap["log_bytes"]
              and hashlib.sha256(pip_output).hexdigest() == bootstrap["log_sha256"])
        check("installation_recorded", all(item["package_installation_attempted"] is True and item["package_download_attempted"] is True for item in (bootstrap, launcher)))
        metadata = members["dependency_target/numpy-2.3.5.dist-info/METADATA"]
        check("installed_distribution_metadata", re.search(rb"(?m)^Name: numpy$", metadata) is not None and re.search(rb"(?m)^Version: 2\.3\.5$", metadata) is not None)
    else:
        check("provisioned_only", bootstrap["policy"] == "provisioned" and bootstrap["status"] == "not_requested"
              and bootstrap["package_installation_attempted"] is False and launcher["package_installation_attempted"] is False)
    check("separate_engineering_schema", result["schema"] == "hepta.cell.head-width-engineering-result.v1")
    check("no_authority", all(item[flag] is False for item in (manifest, result, launcher) for flag in
          ("ci_approval_authority", "merge_authority", "adoption_authority"))
          and all(item["scientific_sample_count"] == 0 and item["formal_ci_required"] is True for item in (manifest, result, launcher)))
    check("test_command", result["modules"] == MODULES and result["command"] == [preflight["python_executable"], "-B", "-m", "unittest", *MODULES, "-v"])
    expected, counts = set(), {}
    for module in MODULES:
        entry = manifest["test_modules"][module]
        syntax = ast.parse(members["source_projection/" + entry["path"]])
        methods = [cls.name + "." + method.name for cls in syntax.body if isinstance(cls, ast.ClassDef)
                   for method in cls.body if isinstance(method, ast.FunctionDef) and method.name.startswith("test_")]
        check("test_methods:" + module, methods == entry["methods"] and len(methods) == entry["count"])
        expected.update(module + "." + method for method in methods)
        counts[module] = len(methods)
    log = members["results/stdout.log"]
    method_records = verbose_method_records(log.decode())
    observed = [item["method"] for item in method_records if item["terminal_status"] == "ok"]
    summary = re.findall(r"(?m)^Ran (\d+) tests in ([0-9.]+)s$", log.decode())
    check("test_log_identity", hashlib.sha256(log).hexdigest() == result["log_sha256"] and len(log) == result["log_bytes"])
    check("all_54_methods", len(method_records) == len(observed) == len(set(observed)) == len(expected) == 54 and set(observed) == expected)
    report["unittest_method_diagnostics"] = [item for item in method_records if item["diagnostics"]]
    report["resource_warning_count"] = len(re.findall(r"(?m)^.*: ResourceWarning: unclosed database in ", log.decode()))
    report["readonly_parser_revision"] = "v2: method blocks with retained diagnostics; v1 failure remains archived"
    check("final_summary", len(summary) == 1 and summary[0][0] == "54" and log.rstrip().endswith(b"\nOK")
          and not re.search(rb"(?m)\.\.\. (?:skipped|expected failure|unexpected success|FAIL|ERROR)", log))
    check("run_succeeded", result["status"] == launcher["status"] == "passed" and result["exit_code"] == result["returncode"] == launcher["exit_code"] == 0
          and result["observed_passed_tests"] == result["minimum_tests"] == 54 and result["observed_failed_tests"] == 0
          and result["command_dispatched"] is True and result["timed_out"] is False and result["output_limit_exceeded"] is False)
    gate = launcher["gate_execution"]
    check("fresh_gate_process", gate["returncode"] == 0 and not gate["timed_out"] and not gate["output_limit_exceeded"]
          and len(members["gate.stdout.log"]) == gate["log_bytes"] and hashlib.sha256(members["gate.stdout.log"]).hexdigest() == gate["log_sha256"])
    check("single_cpu", len(launcher["cpu_affinity"]) == 1 and launcher["cpu_affinity_restored"] is True)
    fixture_data = members["source_projection/scripts/hepta_cells/fixtures/head_width_legacy_3ade.json.gz"]
    check("legacy_fixture_identity", hashlib.sha256(fixture_data).hexdigest() == LEGACY_FIXTURE_SHA)
    fixture = json.loads(gzip.decompress(fixture_data))
    check("legacy_source_commit", fixture["source_commit"] == LEGACY and len(fixture["files"]) == 15)
    prefix = "results/head-width-tests/"
    for name, item in fixture["files"].items():
        data = members[prefix + "legacy-source/" + name]
        check("actual_legacy_source:" + name, data == base64.b64decode(item["base64"], validate=True)
              and hashlib.sha256(data).hexdigest() == item["sha256"] and oid("blob", data) == item["git_blob"])
    legacy_files = json.loads(members[prefix + "legacy-checkpoints/FILES.json"])
    for name, sha in legacy_files.items():
        check("legacy_checkpoint_file:" + name, hashlib.sha256(members[prefix + "legacy-checkpoints/" + name]).hexdigest() == sha)
    records = json.loads(members[prefix + "legacy-checkpoints/records.json"])
    check("original_model_set", set(records["models"]) == {"single_step", "gru", "diag_ssm", "dual_timescale", "cfc"}
          and records["legacy_model_adam_steps"] == 5)
    for kind, item in records["models"].items():
        old = npz_arrays(members[prefix + "legacy-checkpoints/" + item["trained"]])
        current = npz_arrays(members[prefix + "legacy-roundtrip-" + kind + ".npz"])
        check("legacy_array_roundtrip:" + kind, old == current)
        check("legacy_nonzero_optimizer_step:" + kind, old["steps"][:3] == ("<i8", False, ()) and struct.unpack("<q", old["steps"][3]) == (1,))
    for kind in ("gru", "diag_ssm", "cfc"):
        for name in ("unequal-trained-" + kind + ".npz", "new-timed-" + kind + "/kernel.npz"):
            arrays = npz_arrays(members[prefix + name])
            check("candidate_nonzero_optimizer_step:" + name, arrays["steps"][:3] == ("<i8", False, ()) and struct.unpack("<q", arrays["steps"][3]) == (1,))
        child = json.loads(members[prefix + kind + "-cold.stdout.log"])
        check("cold_restore_record:" + kind, child["status"] == "completed" and child["config_type"] == "TemporalHeadConfig"
              and child["config"]["head_hidden_dim"] == 5 and child["config"]["hidden_dim"] == 2
              and not members[prefix + kind + "-cold.stderr.log"])
    report.update(source_projection_commit=BASE, source_projection_tree=TREE, source_manifest_sha256=MANIFEST_SHA,
                  source_file_count=len(sources), source_byte_count=sum(item["bytes"] for item in sources), git_object_count=len(objects),
                  test_modules=counts, actual_passed_tests=len(observed), python=preflight["python"], numpy=preflight["numpy_version"],
                  numpy_file=preflight["numpy_file"], dependency_policy=bootstrap["policy"], ci_reference_environment=preflight["ci_reference_environment"],
                  unittest_wall_seconds=float(summary[0][1]) if summary else None, gate_wall_seconds=result["elapsed_seconds"],
                  launcher_wall_seconds=launcher["wall_seconds"], launcher_plus_reaped_cpu_seconds=launcher["launcher_process_cpu_seconds"]
                  + launcher["reaped_child_user_cpu_seconds"] + launcher["reaped_child_system_cpu_seconds"],
                  accounting_scope="Launcher plus reaped descendants including pip and test/fixture/cold processes; excludes final tar and remote transport; no double counting nested wall/CPU.",
                  twelve_new_methods_optimizer_steps_from_source_and_saved_steps=11, twelve_new_methods_BPTT_calls_from_source=14,
                  twelve_new_methods_finite_difference_forwards_from_source=446,
                  count_limits="New-method source-derived counts only; original42 workload is additional. No whole54 operation counter is claimed.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--collected", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.report.exists() or (args.collected and args.report.resolve().is_relative_to(args.collected.resolve())):
        parser.error("preserve originals and previous reports; choose a new external report path")
    if not re.fullmatch(r"[0-9a-f]{64}", args.archive_sha256):
        parser.error("archive SHA256 must be the collected file's explicit identity")
    report = dict(schema="hepta.head-width-readonly-evidence-verification.v1", status="running", checks=[], failures=[],
                  source_control_commit=None, expected_source_sha256=SOURCE_SHA, local_product_imports=0, local_model_calls=0,
                  local_test_runs=0, local_package_imports=0, local_optimizer_steps=0, scientific_sample_count=0,
                  ci_approval_authority=False, merge_authority=False, adoption_authority=False, formal_ci_required=True)
    try:
        verify(args, report)
    except Exception as error:
        report["failures"].append(dict(name="verification_exception", passed=False, error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc()))
    report.update(status="passed" if not report["failures"] else "failed", check_count=len(report["checks"]), failure_count=len(report["failures"]))
    args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
