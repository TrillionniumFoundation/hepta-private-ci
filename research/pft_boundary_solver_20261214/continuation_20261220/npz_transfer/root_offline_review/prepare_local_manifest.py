"""Prepare only a portable manifest for replaying the archived metrics; no model calls."""
import argparse, hashlib, json
from pathlib import Path

SOURCE_MANIFEST_SHA256 = "97f8d96ded8dc57227b738ff351a5339fc7df5e08d3f601e50f0eb22780f19c2"
INPUTS_SHA256 = "012631f1a37f171431ae43dfaab762442f7b61552b0e3a255baa19e063360ff6"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    continuation = here.parent.parent
    source = here / "MANIFEST.json"
    if digest(source) != SOURCE_MANIFEST_SHA256:
        raise ValueError("registered source manifest differs")
    manifest = json.loads(source.read_text())
    inputs = here / "INPUTS.npz"
    if digest(inputs) != INPUTS_SHA256:
        raise ValueError("registered input archive differs")
    manifest["old_inputs"] = str(inputs)
    for item in manifest["cases"]:
        folder = {"v2": "path_probability_actual_v2",
                  "v3": "path_probability_actual_v3_fresh_features"}[item["version"]]
        case = item["case"]
        if case not in ("case_01", "case_02", "case_03"):
            raise ValueError("unregistered case")
        candidate = continuation / folder / "actual_runs_v1" / (case + "_run_v1") / (case + "_path_probability_candidate.npz")
        if not candidate.is_file():
            raise FileNotFoundError(str(candidate) + "; reconstruct its adjacent .npz.parts archive first")
        if digest(candidate) != item["candidate_sha256"]:
            raise ValueError("candidate bytes differ: " + str(candidate))
        item["local_candidate"] = str(candidate)
    manifest["portable_manifest_source_sha256"] = SOURCE_MANIFEST_SHA256
    manifest["portable_manifest_note"] = "Only local paths and this provenance note differ; original expected metrics and strict gates are retained."
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"complete": True, "manifest": str(args.output),
                      "sha256": digest(args.output), "candidate_count": len(manifest["cases"]),
                      "model_calls": 0, "solver_calls": 0}))

if __name__ == "__main__":
    main()
