"""Reconstruct two readouts from their retained original dual weights.

No optimizer iteration, new encoder inference or evaluation target access.
This tests whether numerical optimization trajectory differences explain the
byte mismatch in an independently repeated frozen study.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import media
from solver import QuadraticReadout

HERE = Path(__file__).resolve().parent
ARMS = ("centered_direct_ndu", "centered_residual_ndu")
MANIFEST_SHA = "28b3825b2df4c9aaf21a0104031ba9abf58508e33f4165ad7121092ce40cdfb1"


def main(bank, originals, output):
    started = time.perf_counter()
    source = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    for name, row in source["files"].items():
        raw = (HERE/name).read_bytes()
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    parent = HERE.parent/"continuation_runtime/convex_readout_run_v1/ARTIFACT_MANIFEST.json"
    assert hashlib.sha256(parent.read_bytes()).hexdigest() == MANIFEST_SHA
    declared = {row["path"]: row for row in json.loads(parent.read_text())["files"]}
    output.mkdir(parents=True, exist_ok=False)
    plan = {"schema": "hepta.ndu.saved-dual-replay-plan.v1", "arms": list(ARMS),
            "fixed_original_metadata": True, "optimizer_iterations": 0,
            "new_encoder_forwards": 0, "evaluation_targets_used": False,
            "parent_artifact_manifest_sha256": MANIFEST_SHA,
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (output/"PLAN.json").write_text(json.dumps(plan, indent=2, sort_keys=True)+"\n")
    packets, embeddings, inputs = media.load_inputs(bank)
    input_arrays = [media.arrays(row) for row in inputs]
    features, _ = media.design(embeddings, "centered")
    reports, equal, different = {}, [], []
    for arm in ARMS:
        name = "arms/"+arm+".fit.json"
        raw = (originals/name).read_bytes()
        assert len(raw) == declared[name]["bytes"]
        assert hashlib.sha256(raw).hexdigest() == declared[name]["sha256"]
        fit = json.loads(raw)
        residual = "_residual_" in arm
        blocks = media.training_blocks(bank, packets, input_arrays, residual)
        problem = QuadraticReadout(features[media.TRAIN], blocks, 0.1, 1.0)
        current = problem.evaluate(np.array(fit["theta"], dtype=np.float64))
        predicted = problem.predict_blocks(current, features)
        for i in range(16):
            outputs = media.emitted(predicted, input_arrays, residual, i)
            for m, ext, content in zip(media.MODES, media.EXTS, outputs):
                relative = f"payloads/{arm}/{i:02}/output.{m}.{ext}"
                path = output/relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                identity = {"path": relative, "bytes": len(content),
                            "sha256": hashlib.sha256(content).hexdigest()}
                (equal if identity == declared[relative] else different).append(identity)
        reports[arm] = {"original_fit_sha256": declared[name]["sha256"],
                        "small_matrix_solves": problem.solve_calls,
                        "floating_primal_dual_gap": current["gap"],
                        "original_floating_gap": fit["fit"]["floating_primal_dual_gap"]}
    result = {"schema": "hepta.ndu.saved-dual-replay-results.v1", "arms": reports,
              "canonical_payload_count": 128, "byte_equal": len(equal),
              "byte_different": len(different), "identical_files": equal,
              "different_files": different, "plan": plan,
              "wall_seconds": time.perf_counter()-started,
              "recovered_original_archive_or_checkpoint_claimed": False}
    (output/"RESULTS.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("identical_files", "different_files")}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.bank, args.originals, args.output)
