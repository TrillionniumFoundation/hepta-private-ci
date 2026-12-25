"""Create/verify the R5 source closure without reading any scientific archive."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

R4_MANIFEST = "results/metro_r4_source_freeze.json"
R4_MANIFEST_SHA = "9b72e4c96c80fab031ad8e7942843df774cf402450f8675931a542ad6308af1c"
ADDITIONS = ("PRED_DEVELOPMENT_R5_ZH.md", "metro_r5_state.py", "test_metro_r5_state.py",
             "metro_r5_streaming.py", "metro_r5_recovery.py", "metro_r5_analysis.py",
             "metro_r5_science.py", "experiment_metro_r5.py", "freeze_metro_r5.py", "smoke_metro_r5.py",
             "pinned_image.py", "simplex_adapter.py")


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def source_identity(root):
    previous_bytes = (root / R4_MANIFEST).read_bytes()
    if sha256(previous_bytes).hexdigest() != R4_MANIFEST_SHA:
        raise ValueError("the preserved R4 source manifest changed")
    previous = json.loads(previous_bytes)
    if len(previous["files"]) != 18:
        raise ValueError("unexpected R4 source closure")
    for name, expected in previous["files"].items():
        if digest(root / name) != expected:
            raise ValueError(f"R5 cannot modify a frozen R4 source: {name}")
    names = set(previous["files"]) | set(ADDITIONS) | {R4_MANIFEST}
    return {"schema": "hepta.metro-r5.post-exposure-development-source.v1",
            "r4_source_manifest_sha256": R4_MANIFEST_SHA,
            "post_R4_exposure_development": True, "real_R5_run_performed": False,
            "files": {name: digest(root / name) for name in sorted(names)}}


def verify_manifest(root, path, expected_sha256):
    manifest_bytes = Path(path).read_bytes()
    if sha256(manifest_bytes).hexdigest() != expected_sha256:
        raise ValueError("R5 manifest differs from the host selection")
    manifest = json.loads(manifest_bytes)
    if manifest != source_identity(root):
        raise ValueError("R5 source closure differs from its frozen manifest")
    return manifest


def write_manifest(root, path):
    payload = json.dumps(source_identity(root), indent=2, sort_keys=True) + "\n"
    with Path(path).open("x") as output:
        output.write(payload)
    return digest(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(write_manifest(Path(__file__).resolve().parent, args.output))
