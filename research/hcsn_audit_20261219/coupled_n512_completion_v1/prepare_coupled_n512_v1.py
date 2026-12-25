"""Static qualification of the separate single-thread N512 completion.

Only imports, hashes, source parsing and native thread getters execute here.
"""
import ast
import hashlib
import json
import os
import runpy
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/tmp/hcsn-b963-coupled-git-v2")
HERE = ROOT/"research/hcsn_audit_20261219"
FREEZE = HERE/"coupled_n512_completion_v1"
WRAPPER_SHA = "37e547c6f9b04e0923a5237230ce039f2cf63c92af297c9df3c51d4c76018785"
CONTRACT_SHA = "6721ba1d41cdb894c88366459bfa6c28908fb4b9b96cdbc5d0cabdd32aaf4557"
CONTRACT_TEXT = "{\n  \"schema\": \"hcsn.coupled.missing-grid.singlethread-completion.v1\",\n  \"new_grid\": 512,\n  \"prior_completed_grids\": [\n    128,\n    256\n  ],\n  \"prior_grids_reexecuted\": 0,\n  \"prior_output_directory\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git\",\n  \"prior_publication_commit\": \"d64462258a4241bf48872c5a7503cbe71c1b01a8\",\n  \"prior_manifest_sha256\": \"08e3c5a5cc4a0040fe2a141b67a2741f06b7ca3f4a0851319b61c15799213053\",\n  \"prior_run_status\": \"timed_out\",\n  \"prior_controller_span_seconds\": 605.399,\n  \"fixed_prior_files\": [\n    {\n      \"path\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git/execution_start.json\",\n      \"bytes\": 718,\n      \"sha256\": \"cde38797dbacf72873b52711e51170dfb005a2563ed2f73d89e82fc03b432674\"\n    },\n    {\n      \"path\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git/negative_flux_feedback_128.json\",\n      \"bytes\": 28795,\n      \"sha256\": \"9279722ece26a61beb67e89c2401a951fb842a9135c04dde0d006a8ef473963e\"\n    },\n    {\n      \"path\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git/negative_flux_feedback_128.npz\",\n      \"bytes\": 41420,\n      \"sha256\": \"ef394f4c8ef423a2d1f7bd8fc1738426f7c78fd65e57265253c8e290f91671a9\"\n    },\n    {\n      \"path\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git/negative_flux_feedback_256.json\",\n      \"bytes\": 56126,\n      \"sha256\": \"c2583e9efa99fb0600a4594115f9d8c0dfc3c6de64170c7e5bcb1d80269906de\"\n    },\n    {\n      \"path\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git/negative_flux_feedback_256.npz\",\n      \"bytes\": 75713,\n      \"sha256\": \"c305833e69946f80e93ebf15f1714b02b85e2afd6d08cbeaf61762285fea2fcf\"\n    },\n    {\n      \"path\": \"research/hcsn_audit_20261219/coupled_remote_results/run_v2_git/reproduction_check.json\",\n      \"bytes\": 2117,\n      \"sha256\": \"3a5e9b06379a46ab7fadcd5c0e480067dda1d38b3523c75ce7406facfb2301e0\"\n    }\n  ],\n  \"required_runtime\": {\n    \"python\": \"3.14.4\",\n    \"numpy\": \"2.3.5\",\n    \"scipy\": \"1.16.3\",\n    \"machine\": \"x86_64\",\n    \"python_executable_sha256\": \"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41\",\n    \"openblas_library_identities\": [\n      {\n        \"name\": \"libopenblasp-r0.3.32.so\",\n        \"sha256\": \"be2e7d119279836105e0361be92c78dbcd8a6e7357e74339bdbb32a5195ee35e\"\n      }\n    ]\n  },\n  \"execution_env\": {\n    \"PYTHONDONTWRITEBYTECODE\": \"1\",\n    \"OPENBLAS_NUM_THREADS\": \"1\",\n    \"OMP_NUM_THREADS\": \"1\",\n    \"MKL_NUM_THREADS\": \"1\",\n    \"BLIS_NUM_THREADS\": \"1\",\n    \"NUMEXPR_NUM_THREADS\": \"1\",\n    \"VECLIB_MAXIMUM_THREADS\": \"1\"\n  },\n  \"execution_limits\": {\n    \"wall_seconds\": 600,\n    \"memory_max_bytes\": 1073741824,\n    \"cpu_quota_percent\": 100\n  },\n  \"native_getter_admission\": \"Every loaded observed OpenBLAS native get_num_threads getter must equal one after full imports; otherwise execute zero grids.\",\n  \"scientific_protocol\": \"Exact original published protocol, mathematical modules, parameters, 24/48 rules, queries and thresholds remain unchanged. Only the missing N512 is computed.\",\n  \"limits\": [\n    \"The earlier remote run remains timed_out and has no synthesized summary.\",\n    \"N128/N256 are prior original rows and arrays with fixed hashes; they are not recomputed.\",\n    \"The final table combines explicitly identified runs under different thread environments.\",\n    \"Original local V1 gate=false is preserved.\",\n    \"This is the same manufactured negative-feedback qualification, not a task benchmark or general-feedback closure.\",\n    \"The old timeout cost remains in the cost ledger; no training-time advantage is claimed.\",\n    \"Any new failure or negative density is retained; no extra grids are added after results.\"\n  ]\n}\n"
PRIOR_MANIFEST_SHA = "08e3c5a5cc4a0040fe2a141b67a2741f06b7ca3f4a0851319b61c15799213053"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(path):
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data), "sha256": digest(data)}


def put(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def dump(path, value):
    data = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n").encode("utf-8")
    put(path, data)
    return data


def main():
    if FREEZE.exists() or FREEZE.is_symlink():
        raise ValueError("New completion freeze directory must be absent")
    wrapper = HERE/"complete_coupled_n512.py"
    if identity(wrapper)["sha256"] != WRAPPER_SHA:
        raise ValueError("New wrapper identity changed")
    contract_data = CONTRACT_TEXT.encode("utf-8")
    if digest(contract_data) != CONTRACT_SHA:
        raise ValueError("Completion contract identity changed")
    contract = json.loads(contract_data)
    for name, value in contract["execution_env"].items():
        if os.environ.get(name) != value:
            raise ValueError("Required thread environment was not set before interpreter import")
    ast.parse(wrapper.read_text(), filename=str(wrapper.relative_to(ROOT)))
    tool = Path(__file__).read_bytes()
    ast.parse(tool.decode("utf-8"), filename="prepare_coupled_n512_v1.py")
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(ROOT))
    module = runpy.run_path(str(wrapper), run_name="__static_completion_check__")
    actual = module["enforce_runtime"](contract)
    module["verify_prior_source"](HERE/"coupled_remote_git_v2", PRIOR_MANIFEST_SHA)
    for item in contract["fixed_prior_files"]:
        if identity(ROOT/item["path"]) != item:
            raise ValueError("Prior original grid input identity changed")
    if shutil.disk_usage(ROOT).free < 16777216:
        raise OSError("Insufficient space")
    FREEZE.mkdir(exist_ok=False)
    put(FREEZE/"completion_contract.json", contract_data)
    protocol_data = (HERE/"coupled_remote_git_v2/protocol.json").read_bytes()
    put(FREEZE/"protocol.json", protocol_data)
    put(FREEZE/"prepare_coupled_n512_v1.py", tool)
    environment = {"schema": "hcsn.coupled.singlethread-static-environment.v1",
                   "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                   **actual, "native_thread_admission_passed": True,
                   "staging_filesystem_free_bytes": shutil.disk_usage(ROOT).free,
                   "scientific_grid_executions": 0}
    environment_data = dump(FREEZE/"ENVIRONMENT.json", environment)
    old_manifest_path = HERE/"coupled_remote_git_v2/manifest.json"
    old_manifest = json.loads(old_manifest_path.read_text())
    source_items = [*old_manifest["files"], old_manifest["protocol"], identity(old_manifest_path)]
    source_items.extend(contract["fixed_prior_files"])
    source_items.extend([identity(wrapper), identity(FREEZE/"completion_contract.json"),
                         identity(FREEZE/"prepare_coupled_n512_v1.py"), identity(FREEZE/"ENVIRONMENT.json")])
    unique = {}
    for item in source_items:
        if item["path"] in unique and unique[item["path"]] != item:
            raise ValueError("Conflicting source identity")
        unique[item["path"]] = item
    manifest = {"schema": "hcsn.coupled.n512-completion-source-freeze.v1",
                "prior_manifest_sha256": PRIOR_MANIFEST_SHA,
                "protocol": identity(FREEZE/"protocol.json"),
                "files": [unique[key] for key in sorted(unique)],
                "static_checks": {"new_wrapper_ast_passed": True, "prepare_ast_passed": True,
                                  "full_wrapper_import_passed": True,
                                  "native_blas_getters_equal_one": True,
                                  "fixed_prior_file_identities_checked": len(contract["fixed_prior_files"]),
                                  "scientific_grid_executions": 0},
                "scope": "Missing N512 only; old N128/N256 retained by fixed hashes; old timed-out run remains separate."}
    manifest_data = dump(FREEZE/"manifest.json", manifest)
    manifest_sha = digest(manifest_data)
    module["verify_completion"](FREEZE, manifest_sha)
    report = {"schema": "hcsn.coupled.n512-completion-static-checks.v1",
              "status": "complete", "manifest_sha256": manifest_sha,
              "wrapper_manifest_verification_passed": True, "native_blas_getters_equal_one": True,
              "new_grid": 512, "prior_grids_reexecuted": 0, "scientific_grid_executions": 0,
              "original_mathematical_modules_unchanged": True,
              "original_scientific_protocol_unchanged": True}
    report_data = dump(FREEZE/"STATIC_CHECKS.json", report)
    print(json.dumps({"status": "static_complete", "manifest_sha256": manifest_sha,
                      "manifest_text": manifest_data.decode("utf-8"),
                      "environment_text": environment_data.decode("utf-8"),
                      "static_report_text": report_data.decode("utf-8"),
                      "scientific_grid_executions": 0}, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
