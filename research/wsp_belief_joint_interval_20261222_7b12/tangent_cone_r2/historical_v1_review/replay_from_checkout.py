"""Replay the independent exact check from either repository or collected layout.

Copies pinned inputs to a new output directory. Never changes an existing
result, executes an LP, runs a model, or reads confirmation data.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

REVIEW_SHA256 = "b1e92c30915b3e170a3e0de4394037b3aeef455812e3b39d1c9d70c625b301e6"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path,
                        help="new output directory; existing paths are refused")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    source = here / "review_verifier.py"
    script = source.read_bytes()
    assert hashlib.sha256(script).hexdigest() == REVIEW_SHA256
    spec = importlib.util.spec_from_file_location("pinned_brier_review", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pending = []
    for relative, expected in module.PINS.items():
        origin = here.parent / relative
        if not origin.exists() and relative.startswith("union_r2_collected/"):
            origin = here.parent / relative.replace("union_r2_collected/", "union_r2/", 1)
        data = origin.read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected, relative
        pending.append((relative, expected, data))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    evidence = output / "evidence"
    for relative, expected, data in pending:
        target = evidence / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    script_target = evidence / "tangent_cone/review_verifier.py"
    script_target.write_bytes(script)
    manifest = {"schema": "hepta.wsp.exact-review-checkout-replay.v1",
                "review_source_sha256": REVIEW_SHA256,
                "inputs": {r: s for r, s, _ in pending},
                "LP_calls": 0, "model_forwards": 0, "confirmation_reads": 0,
                "original_results_overwritten": False}
    (output / "SOURCE_COPY_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    subprocess.run([sys.executable, str(script_target), "--root", str(evidence),
                    "--output-dir", str(output)], check=True, timeout=60)

if __name__ == "__main__":
    main()
