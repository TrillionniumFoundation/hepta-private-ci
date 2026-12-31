"""Read fixed Git blobs and existing receipts; never execute the scientific qualifiers."""
import datetime
import hashlib
import json
import pathlib
import subprocess

REPO = pathlib.Path("/workspace/scratch/c072924da547/hepta-private-ci")
OUT = pathlib.Path(__file__).resolve().parent
CURRENT = "e5c00fbf829a86a7be54cd954436f9d502ad2875"
BOUND = "d41e7663870ad0cdebbdacc98a1d11986b31911c"
PREFIX = "research/wsp_continuation_20261226_e044/root_theory/"

def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, timeout=30)

def blob(revision, path):
    data = git("show", revision + ":" + path)
    return data, {
        "revision": revision,
        "path": path,
        "git_blob": git("rev-parse", revision + ":" + path).decode().strip(),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }

names = [
    "RECURSIVE_NDU_SAFE_EDITING.zh.md",
    "PAIRED_NDU_FINITE_SAMPLE.zh.md",
    "RECURSIVE_NDU_PROTOCOL.json",
    "RECURSIVE_NDU_QUALIFICATION.json",
    "PAIRED_NDU_BOUNDS_PROTOCOL.json",
    "PAIRED_NDU_BOUNDS_QUALIFICATION.json",
    "qualify_recursive_ndu_safe.py",
    "paired_ndu_bounds.py",
    "qualify_paired_ndu_bounds.py",
]
read = {name: blob(CURRENT, PREFIX + name) for name in names}
data = {name: json.loads(content) for name, (content, _) in read.items() if name.endswith(".json")}
rp = data["RECURSIVE_NDU_PROTOCOL.json"]
rq = data["RECURSIVE_NDU_QUALIFICATION.json"]
pp = data["PAIRED_NDU_BOUNDS_PROTOCOL.json"]
pq = data["PAIRED_NDU_BOUNDS_QUALIFICATION.json"]

checks = []
name = "qualify_recursive_ndu_safe.py"
checks.append({
    "path": PREFIX + name,
    "actual_sha256": read[name][1]["sha256"],
    "protocol_sha256": rp["source_sha256"],
    "qualification_sha256": rq["source_sha256"],
    "all_match": read[name][1]["sha256"] == rp["source_sha256"] == rq["source_sha256"],
})
for name in ["paired_ndu_bounds.py", "qualify_paired_ndu_bounds.py"]:
    checks.append({
        "path": PREFIX + name,
        "actual_sha256": read[name][1]["sha256"],
        "protocol_sha256": pp["source_sha256"][name],
        "qualification_sha256": pq["source_sha256"][name],
        "all_match": read[name][1]["sha256"] == pp["source_sha256"][name] == pq["source_sha256"][name],
    })
bound_checks = []
for expected in rp["source_bindings"]:
    old_bytes, old_pin = blob(expected["commit"], expected["path"])
    now_bytes, now_pin = blob(CURRENT, expected["path"])
    bound_checks.append({
        "declared": expected,
        "original": old_pin,
        "current": now_pin,
        "original_blob_matches_declared": old_pin["git_blob"] == expected["git_blob"],
        "current_bytes_identical_to_original": old_bytes == now_bytes,
    })
if not all(item["all_match"] for item in checks):
    raise RuntimeError("Scientific source/record hash mismatch")
if not all(item["original_blob_matches_declared"] for item in bound_checks):
    raise RuntimeError("Original source binding mismatch")
if rp["source_bindings"] != rq["source_bindings"]:
    raise RuntimeError("Protocol/result source binding mismatch")
spec_diff = git("diff", BOUND, CURRENT, "--", "docs/learning/NDU_FBSDE_SPEC.md")
with (OUT / "NDU_FBSDE_SPEC_source_only.diff").open("xb") as stream:
    stream.write(spec_diff)

result = {
    "schema": "hepta.wsp.existing-ndu-read-only-source-audit.v1",
    "observed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "audit_kind": "Read fixed Git blobs and existing protocol/results; no scientific execution",
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "current_audit_pin": CURRENT,
    "original_recursive_source_pin": BOUND,
    "files": [pin for _, pin in read.values()],
    "scientific_source_hash_checks": checks,
    "original_and_current_source_binding_checks": bound_checks,
    "protocol_and_result_recursive_bindings_identical": True,
    "spec_diff": {
        "path": "NDU_FBSDE_SPEC_source_only.diff",
        "bytes": len(spec_diff),
        "sha256": hashlib.sha256(spec_diff).hexdigest(),
        "scope": "Only parameter-field manuscript/source-binding and engineering-transfer subsection changed; recursive Rust source is byte-identical",
    },
    "existing_recursive_qualification": {
        "result": rq["result"],
        "policy_pairs": sum(x["all_policy_pairs"] for x in rq["finite_policy_comparisons"]),
        "safe_policy_pairs": sum(x["safe_pairs"] for x in rq["finite_policy_comparisons"]),
        "strict_root_improvements": sum(x["strict_root_improvements"] for x in rq["finite_policy_comparisons"]),
        "q32_monotone_multiplier_pairs": rq["q32_reference"]["monotone_multiplier_pairs"],
        "q32_projected_monotone_pairs": rq["q32_reference"]["projected_monotone_pairs"],
        "q32_signed_half_ties": rq["q32_reference"]["signed_half_ties_checked"],
        "euler_ordered_binary_value_pairs": sum(x["ordered_binary_value_pairs"] for x in rq["finite_euler"]["two_driver_nonstandard_scale_cases"]),
        "Rust_executions": rq["Rust_executions"],
        "native_calls": rq["native_calls"],
        "new_model_calls": rq["new_model_calls"],
        "new_worlds": rq["new_worlds"],
        "optimizer_calls": rq["optimizer_calls"],
        "CPU_seconds": rq["cpu_seconds"],
        "wall_seconds": rq["wall_seconds"],
        "maxrss_KiB": rq["max_rss_kib"],
        "scope": rq["scope"],
        "q32_scope": rq["q32_reference"]["scope"],
    },
    "existing_paired_qualification": {
        key: pq[key] for key in [
            "artificial_only", "checkpoints_read", "Actor_calls",
            "training_worlds_generated", "test_worlds_generated", "fit_calls",
            "native_calls", "grid_bound_distributions", "separable_matrix_examples",
            "variance_examples", "outward_sqrt_examples", "finite_sampling_fixture",
            "invalid_inputs_rejected", "CPU_seconds", "wall_seconds", "maxrss_KiB"
        ]
    },
    "new_work": {
        "scientific_qualifier_runs": 0,
        "model_calls": 0,
        "training_worlds": 0,
        "test_worlds": 0,
        "optimizer_calls": 0,
        "Rust_executions": 0,
        "HIA_calls": 0,
        "production_changes": False,
        "original_protocol_or_qualification_writes": 0,
    },
    "scope_limits": [
        "Existing recursive qualification is Python exact/reference arithmetic, not Rust or HIA execution.",
        "The recursive Rust file and its implementation note match d41e766 byte-for-byte at fixed e5c00fb; this is not complete binary or dependency-closure equivalence.",
        "NDU_FBSDE_SPEC.md changed only its parameter-field engineering-source subsection; the old qualification remains bound to its old complete document blob.",
        "The finite-DAG policy theorem is conditional on fixed objective/law/terminal, coordinate-monotone operators, actual all-state safe advantages and safe action support including new reached states.",
        "General multidriver Euler continuation can violate monotonicity; the recorded counterexample is mathematical and artificial, not a diagnosed production checkpoint.",
        "The paired bound addresses the declared static tail-risk objective with exact within-world PMFs and IID world samples; it does not certify a general recursive NDU solver.",
        "No current checkpoint efficacy, actual native execution or deployed public MCP route is established by this audit.",
    ],
}
result["existing_paired_qualification"]["rare_switch_examples"] = len(pq["rare_switch_examples"])
with (OUT / "RESULT.json").open("x", encoding="utf-8") as stream:
    json.dump(result, stream, ensure_ascii=False, indent=2)
    stream.write("\n")
print(json.dumps({
    "result": "SOURCE_BINDINGS_VERIFIED_WITH_DOCUMENT_ONLY_DRIFT",
    "current_pin": CURRENT,
    "source_hash_checks": len(checks),
    "all_scientific_hashes_match": True,
    "bound_files": len(bound_checks),
    "unchanged_bound_files": sum(x["current_bytes_identical_to_original"] for x in bound_checks),
    "recursive_rust_identical": bound_checks[2]["current_bytes_identical_to_original"],
    "scientific_qualifier_runs": 0,
    "output": str(OUT / "RESULT.json"),
}, indent=2))
