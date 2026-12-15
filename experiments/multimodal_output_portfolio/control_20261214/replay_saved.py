#!/usr/bin/env python3
"""Relocate a hash-checked reviewer snapshot without changing its mathematics.

Only the artifact directory and output filename are substituted. Original review
records and trained parameters remain untouched; new records end in _RECHECK.
"""
import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGINAL_ROOT = "/workspace/scratch/3179aefbacba/hepta-private-ci/experiments/multimodal_output_portfolio/control_20261214"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("expected", "learning", "risk", "constrained"))
    profile = parser.parse_args().profile
    stem = {"expected": "LEARNING", "learning": "LEARNING", "risk": "RISK",
            "constrained": "CONSTRAINED"}[profile]
    original_path = ROOT / f"{stem}_REPLAY.json"
    original_bytes = original_path.read_bytes()
    snapshot = json.loads(original_bytes)
    program = snapshot["replay_program"]
    original_hash = hashlib.sha256(program.encode()).hexdigest()
    if original_hash != snapshot["replay_program_sha256"]:
        raise ValueError("reviewer source hash mismatch")
    source_root = f'root=Path("{ORIGINAL_ROOT}")'
    output = f'(root/"{stem}_REPLAY.json").write_text'
    if program.count(source_root) != 1 or program.count(output) != 1:
        raise ValueError("unexpected reviewer snapshot; relocation requires review")
    program = program.replace(source_root, "root=Path(__replay_root__)")
    program = program.replace(output, f'(root/"{stem}_RECHECK.json").write_text')
    relocated = program.encode()
    namespace = {"__review_code__": relocated, "__replay_root__": str(ROOT)}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(relocated, "<relocated-independent-review>", "exec"), namespace)
    if original_path.read_bytes() != original_bytes:
        raise ValueError("original reviewer record changed")
    target = ROOT / f"{stem}_RECHECK.json"
    result = json.loads(target.read_text())
    result["relocation"] = dict(original_reviewer_sha256=original_hash,
        relocated_reviewer_sha256=hashlib.sha256(relocated).hexdigest(),
        substitutions=["artifact directory", "new output filename"],
        original_record_unchanged=True)
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(dict(profile=profile, status=result["status"], output=target.name,
        maximum_metric_error=result.get("maximum_metric_error_vs_saved",
                                        result.get("maximum_metric_or_flow_error")),
        training_updates=result["execution"]["training_updates"])))


if __name__ == "__main__":
    main()
