"""Copy already-reviewed text basis and freeze this conditional manuscript only."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent.parent


def pin(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write(name, value):
    path = ROOT / name
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return {"path": str(path), **pin(path)}


acquisition = json.loads((ROOT / "BASIS_ACQUISITION_V1.json").read_bytes())
readback = json.loads((ROOT / "REMOTE_SOURCE_READBACK_V1.json").read_bytes())
assert readback["all_exact"] and len(readback["files"]) == 7
rows = []
for index, row in enumerate(acquisition["files"], 1):
    assert pin(ROOT / row["relative_path"]) == {k: row[k] for k in ("bytes", "sha256")}
    rows.append({"id": "S" + str(index), **row, "read_method": "complete source h_view, exact local SHA and subsequent remote file_info"})
extra = [
    ("S8", BASE / "natural_persistent/continuous_ndu_control_source_v1/CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md",
     "CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md", "d3fff35c852d3d25643f04592b0874cf92e1cd0986b98c0ca03da7aa65c628b4"),
    ("S9", BASE / "general_persistent/continuous_ndu_control_source_review_v1/INDEPENDENT_MATH_REVIEW_V1.json",
     "CONTINUOUS_NDU_INDEPENDENT_MATH_REVIEW_V1.json", "a1e1a3a7dc95649cc9b6de979ee83e679dea2f52efe8fa8d973da845a7cdf322"),
]
for identifier, original, name, sha in extra:
    before = pin(original)
    assert before["sha256"] == sha
    target = ROOT / "basis" / name
    with target.open("xb") as stream:
        stream.write(original.read_bytes())
    assert pin(target) == before == pin(original)
    rows.append({"id": identifier, "relative_path": "basis/" + name, **before,
                 "original_path": str(original), "read_method": "local exact copy; earlier full mathematical review retained"})
write("SOURCE_PINS_V1.json", {"schema": "natural.hcsn-cost-reset-source-pins.v1", "pins": rows,
      "source_reads_only": True, "old_source_modified": False,
      "new_external_literature_lookup": False, "candidate_imports": 0, "model_calls": 0})
checks = [
    ("S01", "Source events", "S1 is a mean-event integral; S2/S4 count batch times sequence; S3 events is a feature tensor."),
    ("S02", "Clock", "Internal per-channel dt is not host wall time or the old eight-plus-setup task clock."),
    ("S03", "Current mechanism", "Pinned code is deterministic affine scan without a sampled spike or guard-reset engine."),
    ("M01", "Flow duration", "Variable duration contributes terminal vector field times duration derivative; variable start times need their own term."),
    ("M02", "Branch domain", "C1 real-model assertions require valid branches; FP implementation and near expansion do not prove global differentiability."),
    ("M03", "Event time", "Differentiate guard along the moving event; denominator is sigma_t plus sigma_x f_minus."),
    ("M04", "Saltation sign", "Differentiate reset at the moving event then subtract f_plus times event-time derivative."),
    ("M05", "Parameter reset", "R_theta and sigma_theta are both present in Theta; R_t is present in Xi and Theta."),
    ("M06", "Finite bound", "A uniform transverse denominator and finite event bound control products; pointwise non-Zeno is insufficient for a uniform bound."),
    ("M07", "Grazing", "First root of (t-1)^2-theta has unbounded derivative as theta approaches zero; event charges may jump."),
    ("M08", "Cost augmentation", "Add z_dot=ell and z_plus=z_minus+kappa; moving-time cost term is kappa_t+kappa_x f_minus+ell_minus-ell_plus."),
    ("M09", "Physical price", "Known structural integer charges may be locally constant; unmeasured host prices and failed unknown work are not zero."),
    ("M10", "Rare jump fee", "The joint rare-jump net increment includes kappa inside its square under the stated risk contract."),
    ("M11", "Boundary", "A predictable reset is evaluated by its complete law, not a small-probability jump replacement."),
    ("M12", "Probability derivative", "Differentiating mu and second moment gives both alpha*dZ and eta*dp; coefficients sum to one under fixed profile."),
    ("M13", "Implicit duration", "Differentiate h_d(U)=Phi-d*c: include -d*Dc and -(c+rho*U+lambda*logcosh(U))*Dd."),
    ("M14", "Expectations", "Pathwise sensitivity requires dominated exchange; density differentiation additionally requires score and support conditions."),
    ("M15", "Rate sensitivity", "Fixed-feedback finite model has cooperative variational coefficients and forcing dq*psi-dc."),
    ("M16", "Bound", "The same row-sum comparison yields exp(-a0*t) and forcing convolution, for a fixed scalar direction."),
    ("M17", "Policy ties", "No ordinary argmax derivative is claimed at ties or when legal actions change."),
    ("I01", "Failure and recovery", "Restore does not refund prior computation; missing physical work and cost law remain unknown."),
    ("I02", "Version", "New law, task clock, parameters or cost schema needs a new generation binding; old requests retain old state."),
    ("I03", "Scope", "No new evaluator, runtime qualification, observed event law, native integration, calibrated q or natural-population optimum is asserted."),
]
write("SELF_CHECK_V1.json", {"schema": "natural.hcsn-cost-reset-paper-self-check.v1",
      "status": "AUTHOR_PAPER_CHECKS_PENDING_INDEPENDENT_REVIEW",
      "checks": [{"id": i, "topic": t, "paper_check": d} for i, t, d in checks],
      "count": len(checks), "numeric_evaluation_performed": False,
      "new_qualification_budget": {"model": 0, "root": 0, "signal_fixture": 0, "event_sampling": 0, "training": 0}})
write("REVIEW_SCOPE_V1.json", {"schema": "natural.hcsn-cost-reset-review-scope.v1",
      "focus": ["event-time and saltation signs", "moving-boundary fee derivative", "jump versus predictable reset risk",
                "probability and duration derivatives", "real source event/cost distinction", "fixed-feedback rate forcing bound"],
      "source_only": True, "candidate_execution_authorized": False,
      "unchanged_existing_science": ["parameter32 V1/V2", "B07 bridge 113 sources", "old delta=1 eight generation plus setup"],
      "implementation_status": "conditional manuscript and input requirements; no new flow/reset/critic evaluator",
      "unknown": ["real spike law and rate calibration", "physical host price derivative", "cross-event full numerical error", "whole-graph HIA cost"]})
paths = sorted(p for p in ROOT.rglob("*") if p.is_file())
frozen, ast_records = [], []
for path in paths:
    data = path.read_bytes()
    rel = path.relative_to(ROOT).as_posix()
    if path.suffix == ".py":
        ast.parse(data, filename=str(path))
        ast_records.append(rel)
    frozen.append({"relative_path": rel, **pin(path), "lines": len(data.splitlines()),
                   "role": "mechanical_readonly_basis" if rel.startswith("basis/") else "new_source_only_theory_or_metadata"})
paper = next(r for r in frozen if r["relative_path"] == "HCSN_COST_RESET_SENSITIVITY_V1_ZH.md")
assert paper["lines"] < 400
groups = [{"name": "source_group_" + str(i + 1), "paths": [r["relative_path"]], "lines": r["lines"]}
          for i, r in enumerate(frozen)]
assert all(g["lines"] < 500 for g in groups)
freeze = write("SOURCE_FREEZE_V1.json", {"schema": "natural.hcsn-cost-reset-source-freeze.v1",
    "status": "SOURCE_ONLY", "files": frozen, "groups": groups,
    "candidate_imports": 0, "numeric_evaluations": 0, "model_calls": 0, "event_sampling": 0})
candidate = write("SOURCE_CANDIDATE_V1.json", {"schema": "natural.hcsn-cost-reset-source-candidate.v1",
    "status": "SOURCE_ONLY_PENDING_INDEPENDENT_REVIEW", "source_freeze": freeze,
    "paper": {"path": str(ROOT / paper["relative_path"]), "bytes": paper["bytes"], "sha256": paper["sha256"], "lines": paper["lines"]},
    "source_files": len(frozen), "ast_files": len(ast_records), "author_paper_checks": len(checks),
    "runtime_qualification_added": False, "old_source_modified": False})
for row in frozen:
    assert pin(ROOT / row["relative_path"]) == {k: row[k] for k in ("bytes", "sha256")}
readback_pin = write("SOURCE_READBACK_V1.json", {"schema": "natural.hcsn-cost-reset-local-readback.v1",
    "source_freeze": freeze, "candidate": candidate, "all_frozen_bytes_exact": True,
    "ast_only": ast_records, "source_only": True, "old_source_modified": False})
print(json.dumps({"freeze": freeze, "candidate": candidate, "readback": readback_pin,
                  "paper_lines": paper["lines"], "files": len(frozen)}, ensure_ascii=False))
