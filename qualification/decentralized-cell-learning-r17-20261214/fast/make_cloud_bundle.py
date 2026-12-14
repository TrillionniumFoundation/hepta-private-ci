"""Create the offline execution bundle from local staging or repository inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from run import HERE, defaults


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "cloud_bundle.zip")
    args = parser.parse_args()
    data, r16, r15, expected = defaults()
    files = {name: HERE / name for name in ["PROTOCOL.md", "BACKEND_CLARIFICATION.md", "fast_guard.py",
             "fast_blas.py", "test_fast.py", "references.py", "run.py"]}
    files["inputs/cases.npz"] = data
    for name in ["residual_guard.py", "test_residual_guard.py"]:
        files["inherited/" + name] = r16 / name
    replay = r16 / "r16_replay.py"
    files["inherited/r16_replay.py"] = replay if replay.exists() else r16 / "replay.py"
    files["inherited/r15_replay.py"] = r15
    for width in [1, 8, 64, 256]:
        name = f"predictions-{width}-q24_exact.npz"
        files["expected/" + name] = expected / name
    metadata = expected / "r16_results.json"
    files["expected/r16_results.json"] = metadata if metadata.exists() else expected / "results.json"
    manifest = dict(schema="hepta-r17-offline-inputs-v1", entrypoint="python run.py --mode full --output results",
                    files={name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()},
                    dependencies=["Python >= 3.10", "NumPy", "SciPy"], network_required=False)
    payload = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    (HERE / "FROZEN_IMPLEMENTATION.json").write_text(payload)
    with zipfile.ZipFile(args.output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, path in files.items():
            archive.write(path, name)
        archive.writestr("FROZEN_IMPLEMENTATION.json", payload)
    print(json.dumps(dict(path=str(args.output), bytes=args.output.stat().st_size,
                          sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
                          manifest_sha256=hashlib.sha256(payload.encode()).hexdigest(), files=len(files)), sort_keys=True))


if __name__ == "__main__":
    main()
