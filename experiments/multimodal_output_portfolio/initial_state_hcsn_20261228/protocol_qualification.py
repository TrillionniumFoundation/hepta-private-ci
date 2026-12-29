"""Synthetic I/O and split qualification; this reports no natural-task efficacy."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
from data import load_bank


def qualify(output):
    started = time.perf_counter()
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="hepta-e2-protocol-") as temporary:
        root = Path(temporary)
        raw = np.random.default_rng(92801).normal(size=(12, 4, 7)).astype("<f4")
        bank = root / "synthetic.f32le"
        bank.write_bytes(raw.tobytes())
        digest = hashlib.sha256(bank.read_bytes()).hexdigest()
        spec = {"schema": "hepta.private-feature-bank.v1", "dimension": 7,
                "modality_order": ["video", "text", "image", "audio"],
                "records": [{"context_id": f"synthetic-{i}", "file": bank.name,
                             "sha256": digest, "offset_bytes": i*4*7*4,
                             "split": "train" if i < 8 else "eval"} for i in range(12)]}
        manifest = root / "manifest.json"
        manifest.write_text(json.dumps(spec))
        normalized, fit, valid, test, info = load_bank(manifest)
        assert list(fit) == list(range(6)) and list(valid) == [6, 7]
        assert list(test) == [8, 9, 10, 11]
        assert info["modality_order"] == ["text", "audio", "image", "video"]
        assert np.max(np.abs(normalized[fit].mean(0))) < 1e-12
        assert np.allclose((normalized[fit]**2).mean((0, 2)), 1.)
        changed = raw.copy()
        changed[8:] += 1000
        bank.write_bytes(changed.tobytes())
        new_digest = hashlib.sha256(bank.read_bytes()).hexdigest()
        for record in spec["records"]:
            record["sha256"] = new_digest
        manifest.write_text(json.dumps(spec))
        altered, *_ = load_bank(manifest)
        assert np.array_equal(normalized[:8], altered[:8])
        spec["records"][-1]["offset_bytes"] = 0
        manifest.write_text(json.dumps(spec))
        try:
            load_bank(manifest)
        except ValueError as error:
            assert "overlapping" in str(error)
        else:
            raise AssertionError("overlapping contexts accepted")
        spec["records"][-1]["offset_bytes"] = 11*4*7*4
        duplicated = raw.copy()
        duplicated[-1] = duplicated[0]
        bank.write_bytes(duplicated.tobytes())
        for record in spec["records"]:
            record["sha256"] = hashlib.sha256(bank.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(spec))
        try:
            load_bank(manifest)
        except ValueError as error:
            assert "duplicate context" in str(error)
        else:
            raise AssertionError("duplicate features across splits accepted")
        bank.write_bytes(raw.tobytes())
        for record in spec["records"]:
            record["sha256"] = digest
        manifest.write_text(json.dumps(spec))
        run = subprocess.run([sys.executable, str(source/"train.py"),
            "--manifest", str(manifest), "--output", str(root/"private-results"),
            "--epochs", "1", "--width", "3", "--seeds", "2801"],
            capture_output=True, text=True, timeout=120, check=False)
        if run.returncode:
            raise RuntimeError(run.stderr[-4000:])
        aggregate = json.loads((root/"private-results/AGGREGATE.json").read_text())
        assert len(aggregate["results"]) == 4
        assert aggregate["data"]["source_provenance_verified_by_loader"] is False
        for result in aggregate["results"]:
            assert result["causal"]["measured_requests"] == 16
            assert sum(result["causal"]["refinement_counts"]) == 16
            if result["arm"].startswith("renewal"):
                assert result["sampled_causal"]["policy"] == "sample"
                assert result["sampled_causal"]["measured_requests"] == 16
        result = {"schema": "hepta.e2-protocol-qualification.v1", "passed": True,
            "scope": "synthetic ingress and one-epoch four-arm execution, no efficacy claim",
            "fit_validation_test_contexts": [6, 2, 4], "source_modality_reorder": True,
            "normalization_uses_fit_only": True, "heldout_change_preserves_training": True,
            "overlapping_contexts_rejected": True, "four_arms_executed": True,
            "duplicate_features_across_splits_rejected": True,
            "greedy_and_sampled_rollouts_executed": True,
            "source_sha256": {name: hashlib.sha256((source/name).read_bytes()).hexdigest()
                for name in ["model.py", "data.py", "train.py", "protocol_qualification.py"]},
            "elapsed_seconds": time.perf_counter()-started}
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    qualify(parser.parse_args().output)
