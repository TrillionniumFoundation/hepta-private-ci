"""Pin source bytes for the proposed kinetics mechanism; no numerical imports."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

BASE = "edcc499b0408c690723ea22764d45ad739c1b6dd"
PREFIX = "qualification/hcsn_continuation_20261207/clock_sensitivity/"
SOURCES = {
    "feedback_plane/matrix_step.py": "actual half/full H map and matrix eligibility",
    "state_development/recurrent_trace.py": "rate derivative and positive propagation",
    "positive_taylor.py": "whole-drive-domain positivity admission",
    "cayley.py": "global rate bound and ordinary physical time constants",
    "cold_dynamics/engine.py": "complete legacy state and static parameter ownership",
    "structural_migration/stream.py": "actual population state/eligibility/read loop",
    "structural_migration/transform.py": "existing typed coordinate/domain restrictions",
    "event_continuation/event_backend.py": "one-shot full-state carry and exact prefix",
    "event_continuation/state_codec.py": "full arrays and state-history serialization",
    "observability/observation.py": "real native/aligned dimensions and fixed original inputs",
    "observability/prepare_train.py": "original 64 by 4 by 4 targets and physical snapshots",
    "observability/supervised_basis_v1/basis_math.py": "full-head TRAIN normalization and actual lambda",
    "feedback_learning/FINDINGS.zh-CN.md": "prior real R-learning result and cost boundary",
    "feedback_confirmation/FINDINGS.zh-CN.md": "prior fresh R-learning practical failure",
    "state_development/MEMORY_FINDINGS.zh-CN.md": "original retention and local noncontraction evidence",
    "dynamic_development/FINDINGS.zh-CN.md": "strong ordinary tanh and protected memory controls",
    "observability/block_prediction_v1/GN_TRAIN_LABEL_ACCOUNTING.json": "already measured unique target identities",
    "observability/block_prediction_v1/COMMON_STEP_RESULTS.zh-CN.md": "complete original forty finite-step results",
    "observability/block_prediction_v1/COMMON_STEP_COMPLETE_COST.json": "complete original cost and uncertainty ledger",
}


def main():
    started, cpu = time.perf_counter(), time.process_time()
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    here = Path(__file__).resolve().parent
    records = []
    for relative, scope in SOURCES.items():
        path = PREFIX + relative
        raw = subprocess.check_output(["git", "show", BASE + ":" + path], cwd=root)
        blob = subprocess.check_output(["git", "rev-parse", BASE + ":" + path], cwd=root, text=True).strip()
        records.append({"path": path, "git_blob": blob, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "scope": scope})
    documents = {}
    for name in ("ONE_PAGE_PLAN.zh-CN.md", "STATE_AND_PROOF.zh-CN.md", "audit_sources.py"):
        raw = (here / name).read_bytes()
        documents[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    output = {"schema": "hepta.proposed-native-kinetics.source-audit.v1", "base_commit": BASE,
        "source_records": records, "proposal_documents": documents,
        "source_bytes_read": sum(record["bytes"] for record in records),
        "all_source_bytes_from_original_git": True, "model_arrays_read": 0,
        "numpy_imports": 0, "new_fits": 0, "new_forwards": 0, "new_targets": 0,
        "new_future": 0, "new_directions": 0, "execution_authorized_by_document": False,
        "status": "SOURCE_PLAN_ONLY", "authority": "UNANCHORED", "adoption": "NO_ADOPTION",
        "audit_wall_seconds": time.perf_counter() - started,
        "audit_parent_cpu_seconds": time.process_time() - cpu,
        "git_subprocess_cpu": "NOT_SEPARATELY_INSTRUMENTED; included in audit wall"}
    with (here / "SOURCE_AUDIT.json").open("x") as target:
        json.dump(output, target, indent=2, ensure_ascii=False, allow_nan=False)
        target.write("\n")
    print(json.dumps({"sources": len(records), "source_bytes_read": output["source_bytes_read"],
        "wall_seconds": output["audit_wall_seconds"], "status": output["status"]}))


if __name__ == "__main__":
    main()
