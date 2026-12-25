"""Fixed source and parent gates; no service, compiler or Native imports."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1")
REPAIR = Path("/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3")
TREE = REPAIR / "isolated_checkout_v1"
PYTHON = Path("/usr/bin/python3.14")
PARENT_BINDING_SHA = "c311edb5b5a254c52ac870bcc875dedbbf3654ad243d18dbc4291d7aca1aaac6"


def need(ok, name):
    if not ok:
        raise RuntimeError(name)


def start(expected, deadline):
    raw = (ROOT / "SOURCE_BINDINGS.json").read_bytes()
    need(sha256(raw).hexdigest() == expected, "workflow_binding")
    binding = json.loads(raw)
    need(binding["root"] == str(ROOT), "workflow_root")
    need(Path(sys.executable).resolve(strict=True) == PYTHON, "fixed_python")
    for path, pin in binding["files"].items():
        p = Path(path)
        need(p.resolve(strict=True) == p and p.is_file(), "canonical_source")
        data = p.read_bytes()
        need(len(data) == pin["bytes"] and sha256(data).hexdigest() == pin["sha256"],
             "source_bytes:" + path)
        need(time.monotonic() < deadline, "source_deadline")
    raw_parent = (REPAIR / "preparation_v1/EXECUTION_BINDINGS.json").read_bytes()
    need(sha256(raw_parent).hexdigest() == PARENT_BINDING_SHA, "parent_binding")
    sys.path.insert(0, str(REPAIR / "preparation_v1"))
    from byte_inputs import source_identities
    parent = json.loads(raw_parent)
    source_identities(parent, deadline)
    return binding, parent


def fixed_json(path, pin, deadline):
    from byte_inputs import file_identity, METADATA_LIMIT
    need(file_identity(path, deadline, METADATA_LIMIT) == pin, "pinned_json:" + str(path))
    data = Path(path).read_bytes()
    need(len(data) == pin["bytes"] and sha256(data).hexdigest() == pin["sha256"],
         "json_read_identity")
    return json.loads(data)


def parent_gate(admission, deadline):
    from byte_inputs import tree_identities
    need(admission["schema"] == "ndu.hia.repaired-word-admission.v1", "admission_schema")
    mat_path = REPAIR / "materialization_v1/RESULT.json"
    qual_path = REPAIR / "qualification_run_v2/RESULT.json"
    materialized = fixed_json(mat_path, admission["materialization"], deadline)
    qualification = fixed_json(qual_path, admission["qualification"], deadline)
    control = admission["qualification_control"]
    need(control["exit_code"] == 0 and control["output_complete"] is True
         and control["durable"] is True and control["terminal_confirmed"] is True
         and control["stdout_eof"] is True and control["stderr_eof"] is True,
         "root_bound_actual_qualification_H")
    need(materialized["passed"] is True
         and materialized["parent_commit"] == "17a779bd834e64f50acdef296e2813e9d23daea1"
         and materialized["binding_sha256"] == PARENT_BINDING_SHA
         and materialized["tree_root"] == str(TREE)
         and materialized["source_identities_before"] == materialized["source_identities_after"],
         "actual_parent_materialization")
    child = qualification["child_summary"]
    need(qualification["passed"] is True and qualification["binding_sha256"] == PARENT_BINDING_SHA
         and qualification["actual_materialization_sha256"] == admission["materialization"]["sha256"]
         and child["passed"] is True and child["methods"] == 31
         and child["errors"] == child["failures"] == child["skipped"] == 0
         and qualification["child_actual"]["passed"] is True
         and qualification["whole_tree_before"] == qualification["whole_tree_after"]
         and qualification["source_identities_before"] == qualification["source_identities_after"],
         "real_31_method_qualification")
    manifest = fixed_json(REPAIR / "materialization_v1/PATCHED_TREE_MANIFEST.json",
                          materialized["patched_manifest"], deadline)
    actual = tree_identities(TREE, manifest, deadline)
    need(len(actual) == materialized["patched_files"], "full_parent_inventory")
    return {"manifest": manifest, "before": actual, "materialization": materialized}


def source_after(binding, parent, deadline):
    from byte_inputs import file_identity, source_identities
    for path, pin in binding["files"].items():
        need(file_identity(path, deadline) == pin, "workflow_source_after:" + path)
    source_identities(parent, deadline)


def dependency_files(value, deadline):
    from byte_inputs import file_identity
    need(value["passed"] is True and value["distribution_version"] == "4.15.4.0",
         "pinned_dependency_probe_passed")
    need(value["python"]["path"] == str(PYTHON), "dependency_python")
    for path, pin in value["files"].items():
        need(file_identity(path, deadline, 128 * 1024 ** 2) == pin, "runtime_byte_identity:" + path)
    need(value["z3_site"] == str(Path(value["z3_site"]).resolve(strict=True)),
         "canonical_z3_site")
    observed = set()
    for root in value["inventory_roots"]:
        for directory, dirs, names in os.walk(root, followlinks=False):
            need(time.monotonic() < deadline, "dependency_inventory_deadline")
            need(not any((Path(directory) / name).is_symlink() for name in dirs),
                 "dependency_directory_symlink")
            observed.update(str(Path(directory) / name) for name in names)
    need(observed | {str(PYTHON), value["linker_path"]} == set(value["files"]),
         "complete_runtime_inventory")
    need(value["linker_lookup"] == "/usr/bin/ld", "fixed_ld_lookup")
    need(str(Path(value["linker_lookup"]).resolve(strict=True)) == value["linker_path"],
         "linker_resolution_unchanged")
