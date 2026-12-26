"""Freeze imported local identities and source bytes without solving any grid."""
import ast
import json
import resource
import sys
from datetime import datetime, timezone
from pathlib import Path

FREEZE = Path(__file__).resolve().parent
HERE = FREEZE.parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
from complete_coupled_n512_local_v2 import (
    NUMERICAL_KEYS, OLD_FREEZE, OLD_MANIFEST, check_items, dump,
    enforce_local_resources, identity, verify, verify_historical_inputs,
)

cfg = verify_historical_inputs()
contract = json.loads((FREEZE / "protocol_v2.json").read_text())
if contract["numerical_protocol"] != {key: cfg[key] for key in NUMERICAL_KEYS}:
    raise ValueError("Numerical protocol changed")
if (ROOT / contract["output_directory"]).exists():
    raise ValueError("New local scientific output already exists")
old = json.loads((OLD_FREEZE / "manifest.json").read_text())
source_paths = {item["path"] for item in [old["protocol"], *old["files"]]}
source_paths.add(str((OLD_FREEZE / "manifest.json").relative_to(ROOT)))
source_paths.update(str(path.relative_to(ROOT)) for path in (
    HERE / "complete_coupled_n512_local_v2.py", Path(__file__),
    FREEZE / "SCOPE_ZH.md",
))
python_files = sorted(path for path in source_paths if path.endswith(".py"))
for path in python_files:
    ast.parse((ROOT / path).read_text(), filename=path)
runtime = enforce_local_resources(contract)
check_items(contract["fixed_prior_files"])
environment = {
    "schema": "hcsn.coupled.local-completion-environment.v2",
    "observed_at_utc": datetime.now(timezone.utc).isoformat(),
    **runtime,
    "observed_max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    "source_ref": contract["staged_source_ref"],
    "scientific_grid_executions": 0,
    "resource_scope": "One logical CPU by affinity and 1 GiB RLIMIT_AS for the workload; max RSS recorded separately. Not a cgroup memory total.",
}
dump(FREEZE / "ENVIRONMENT_V2.json", environment)
static = {
    "schema": "hcsn.coupled.local-completion-static-checks.v2",
    "ast_passed_files": python_files,
    "full_wrapper_import_passed": True,
    "all_native_blas_getters_equal_one": all(row["num_threads"] == 1 for row in runtime["openblas_libraries"]),
    "exact_runtime_identity_passed": True,
    "resource_preconditions_passed": True,
    "historical_manifest_sha256": OLD_MANIFEST,
    "historical_input_files_checked": len(old["files"]) + 2,
    "fixed_prior_files_checked": len(contract["fixed_prior_files"]),
    "scientific_output_absent": True,
    "scientific_grid_executions": 0,
    "scope": "AST and complete numerical imports only; no grid solve, sampled qualification or new N512 result.",
}
dump(FREEZE / "STATIC_CHECKS_V2.json", static)
source_paths.update(str(path.relative_to(ROOT)) for path in (
    FREEZE / "ENVIRONMENT_V2.json", FREEZE / "STATIC_CHECKS_V2.json",
))
manifest = {
    "schema": "hcsn.coupled.local-n512-source-freeze.v2",
    "historical_manifest_sha256": OLD_MANIFEST,
    "staged_source_ref": contract["staged_source_ref"],
    "protocol": identity(FREEZE / "protocol_v2.json"),
    "files": [identity(ROOT / path) for path in sorted(source_paths)],
    "scientific_grid_executions_before_publication": 0,
    "scope": "Only N512 in independent local runtime V2; N128 and N256 remain exact retained inputs.",
}
dump(FREEZE / "manifest.json", manifest)
manifest_id = identity(FREEZE / "manifest.json")
verify(FREEZE, manifest_id["sha256"])
print(json.dumps({"manifest": manifest_id, "files": len(manifest["files"]),
                  "python_ast_passed": len(python_files), "scientific_grid_executions": 0}, indent=2))
