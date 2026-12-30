"""Source-only identity freeze. Does not import or evaluate candidate code."""
from pathlib import Path
import hashlib
import json
import ast

BASE = Path(__file__).resolve().parent
WORKSPACE = BASE.parents[1]
REFERENCES = [
    "root_persistent/conditional_calibration_source_v2/CONDITIONAL_CALIBRATION_V2_ZH.md",
    "root_persistent/root_conditional_calibration_acceptance_v2/ROOT_SOURCE_ACCEPTANCE_V2.json",
    "general_persistent/finite_tree_parameter_update_source_v1/basis/MODEL_ERROR_AND_SOLVER_V1_ZH.md",
    "root_persistent/continuous_residual_policy_source_v1/CONTINUOUS_RESIDUAL_POLICY_V1_ZH.md",
    "root_persistent/root_residual_policy_acceptance_v1/ROOT_SOURCE_ACCEPTANCE_V1.json",
]
SELF_CHECKS = [
    "bounded negative support moment region and constructive sufficiency",
    "rectangle intersection including empty and singleton regions",
    "exact extrema with beta*M<=1 and continuous piecewise boundaries",
    "finite support distinction and cost coupling relaxation",
    "full filtration predictable visits and fixed conditional moments",
    "bounded-variable conditional exponential supermartingale",
    "two moments, N critics, m contexts and n(n+1) union allocation",
    "arbitrary outcome-dependent missingness without renormalization",
    "full global frozen critic selection and incompatible splicing boundary",
    "unequal-depth positive and negative Bellman residual induction",
    "pointwise approximation propagation and finite-family complexity",
    "model-version conditional data use and summable failure allocation",
    "complete joint-utility counterexample with identical marginal moments",
    "outward numerical uncertainty and empty-set fail-closed behavior",
]
def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "lines": len(data.splitlines())}
def write_new(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
    return identity(path)
ast.parse(Path(__file__).read_text(), filename=str(Path(__file__)))
self_check = write_new(BASE / "AUTHOR_SELF_CHECK_V1.json", {
    "schema": "hepta.continuation-moment-author-self-check.v1",
    "status": "MATHEMATICAL_SOURCE_SELF_REVIEW_NOT_INDEPENDENT",
    "claims_reviewed_in_text": SELF_CHECKS,
    "candidate_imports": 0, "scientific_executions": 0,
    "empirical_conditional_calibration": None,
    "full_host_cost": None, "numerical_execution_authorized": False,
    "publication_authorized": False,
})
paths = [BASE / "CONTINUATION_MOMENT_CALIBRATION_V1_ZH.md",
         BASE / "AUTHOR_SELF_CHECK_V1.json", Path(__file__).resolve()]
paths.extend(WORKSPACE / relative for relative in REFERENCES)
before = [identity(path) for path in paths]
after = [identity(path) for path in paths]
assert before == after
freeze = write_new(BASE / "SOURCE_FREEZE_V1.json", {
    "schema": "hepta.continuation-moment-source-freeze.v1",
    "status": "SOURCE_ONLY_INDEPENDENT_REVIEW_PENDING",
    "files": before, "same_bytes_before_after": True,
    "candidate_imports": 0, "scientific_executions": 0,
    "numerical_execution_authorized": False, "publication_authorized": False,
})
print(json.dumps({"freeze": freeze, "paper": before[0],
                  "author_self_check": self_check, "originals": len(before)},
                 ensure_ascii=False))

