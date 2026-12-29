"""One local metadata/AST preparation, never imports proxy_constants."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
SOURCES = (
    "THEORY_ZH.md",
    "POSITIVE_DRIFT_BRIDGE_ZH.md",
    "FINITE_HORIZON_INTERFACE_ZH.md",
    "proxy_constants.py",
)
READ_SOURCES = (
    ("repo_audit_entropic_proxy_bias_v1/THEORY_ZH.md",
     "Full current-task read; target remainder and first-order-bias scope."),
    ("ndu_gaussian_psd_boundary_v1/ISAACS_POSITIVE_ROUTE_ZH.md",
     "Full current-task read; original fixed-domain positive-kernel route."),
    ("repo_audit_gaussian_psd_corrigendum_v1/CORRIGENDUM_ZH.md",
     "Full current-task read; signed variation, coverage and dimensions."),
    ("ndu_positive_kernel_finite_horizon_v1/error_bounds.py",
     "Full current-task read; exact action_error keyword and layer contract."),
    ("ndu_positive_kernel_finite_horizon_v1/INTERFACE_AND_FEES_ZH.md",
     "Full current-task read; post-inverse fee and actual profile boundary."),
)


def identity(path, name=None):
    payload = path.read_bytes()
    return {"path": name if name is not None else str(path),
            "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def write_json(name, value):
    payload = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
               + "\n").encode("utf-8")
    with (ROOT / name).open("xb") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    return identity(ROOT / name, name)


before = [identity(ROOT / name, name) for name in SOURCES]
request = {
    "schema": "ndu.gaussian-proxy.static-request.v1",
    "command": "python3 " + str(ROOT / "prepare_static.py"),
    "cwd": "/",
    "purpose": "source identity plus AST/compile only",
    "candidate_module_import_allowed": False,
    "candidate_function_calls_allowed": 0,
    "new_numeric_qualification_allowed": False,
    "model_integral_root_sample_target_remote_git_allowed": False,
}
write_json("STATIC_PREPARATION_REQUEST.json", request)
manifest = {
    "schema": "ndu.gaussian-proxy.source-manifest.v1",
    "members": before,
    "member_count": len(before),
}
mf = write_json("SOURCE_MANIFEST.json", manifest)
pins = {
    "schema": "ndu.gaussian-proxy.read-source-pins.v1",
    "source_reads": [
        dict(identity(BASE / name), read_scope=scope)
        for name, scope in READ_SOURCES
    ],
    "existing_artifacts_modified": False,
    "external_web_or_model_data_retrieved": False,
}
write_json("SOURCE_PINS.json", pins)
protocol = {
    "schema": "ndu.gaussian-proxy.source-only-protocol.v1",
    "source_manifest": mf,
    "status": "THEORY_AND_SOURCE_ONLY",
    "fixed_scope": {
        "law": "complete fixed Gaussian expectation",
        "dimension": "fixed d and m per comparison",
        "factor": "same d-by-m Sigma and same noise-coordinate control domains",
        "derivatives": "external global C_b^4 envelopes; bridge alone C_b^2",
        "tau": "fixed positive tau with explicit positive lower bound",
        "domain": "fixed alpha ball covers all actual Z_h; beta ball radius L",
        "nonlinear_outer": "same F_h, rho and kappa nonnegative",
        "fees": "after F inverse; error coefficient exactly one",
    },
    "allowed_preparation": {
        "ast_parse": ["proxy_constants.py"],
        "compile_without_exec": ["proxy_constants.py"],
        "metadata_sha_and_json": True,
    },
    "not_performed": {
        "proxy_module_import": True,
        "proxy_function_call": True,
        "new_numeric_qualification": True,
        "Gaussian_integral_or_MC": True,
        "root_solver": True,
        "new_target_or_media_read": True,
        "model_or_encoder": True,
        "remote_start": True,
        "git_write": True,
    },
    "future_boundary": {
        "actual_derivative_or_law_certificates_required": True,
        "no_implicit_affine_recursive_closure": True,
        "no_automatic_direct_score_monotonicity": True,
        "no_generic_fixed_sample_Stein_identity": True,
        "inverse_applied_only_by_frozen_action_error": True,
        "any_future_numeric_run_requires_its_own_fixed_protocol": True,
    },
}
write_json("SOURCE_ONLY_PROTOCOL.json", protocol)
code = (ROOT / "proxy_constants.py").read_text("utf-8")
tree = ast.parse(code, filename="proxy_constants.py")
compile(tree, "proxy_constants.py", "exec", dont_inherit=True)
after = [identity(ROOT / name, name) for name in SOURCES]
if before != after:
    raise RuntimeError("Source changed during metadata/AST preparation")
read_after = [identity(BASE / name) for name, _ in READ_SOURCES]
if read_after != [{k: x[k] for k in ("path", "bytes", "sha256")}
                  for x in pins["source_reads"]]:
    raise RuntimeError("Pinned original changed during read-only preparation")
receipt = {
    "schema": "ndu.gaussian-proxy.static-receipt.v1",
    "status": "AST_COMPILE_ONLY_PASSED",
    "ast_parse_count": 1,
    "compile_without_exec_count": 1,
    "compiled_target": "proxy_constants.py",
    "candidate_imports": 0,
    "candidate_function_calls": 0,
    "new_numeric_qualifications": 0,
    "source_before": before,
    "source_after": after,
    "source_bytes_unchanged": True,
    "read_source_bytes_unchanged": True,
    "python_executable": sys.executable,
    "preparation_script": identity(Path(__file__).resolve()),
    "source_manifest": mf,
}
rp = write_json("AST_COMPILE_RECEIPT.json", receipt)
print(json.dumps({"status": receipt["status"], "source_manifest": mf,
                  "static_receipt": rp, "numeric_runs": 0},
                 ensure_ascii=False, sort_keys=True))

