"""Publish only pinned public maze sources, generated fixtures and measured results."""
import ast
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = Path("/tmp/wsp-looped-maze-publication-v1-7b12")
FILES = [
    "LOOPED_MAZE_REPRODUCTION.zh.md", "protocol.json", "maze_core.py", "run_frozen.py",
    "inspect_reset_circuit.py", "build_publication.py", "AUTHOR_SOURCE_IDENTITIES.json",
    "WEIGHT_INSPECTION.json", "SYNTHETIC_QUALIFICATION.json", "IMPLEMENTATION_FREEZE.json",
    "RESET_CIRCUIT_INSPECTION.json", "PROTOCOL_WORDING_ERRATUM.json",
    "PERSISTED_AUDIT_ATTEMPT1_FAILED.json", "PERSISTED_RESULT_AUDIT.json", "RESOURCE_FALLBACK_SUMMARY.json",
    "original/LICENSE", "original/weights/README.md", "original/weights/run.py",
    "original/weights/run_grid.py", "original/weights/networks/maze.json", "original/weights/networks/maze.npz",
    "results/RESULT.json", "results/INPUTS_AND_INDEPENDENT_ORACLES.json",
    "results/ENVIRONMENT_BOUND_BEFORE_INFERENCE.json",
] + [f"results/case_{i:03d}.json" for i in range(1, 141)]


def main():
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    entries = []
    for name in FILES:
        source = ROOT / name
        raw = source.read_bytes()
        if source.suffix == ".py":
            ast.parse(raw)
        if source.suffix == ".json":
            json.loads(raw)
        destination = OUTPUT / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        assert destination.read_bytes() == raw
        entries.append({"path": name, "source_sha256": hashlib.sha256(raw).hexdigest(),
                        "published_sha256": hashlib.sha256(raw).hexdigest(),
                        "source_bytes": len(raw), "published_bytes": len(raw),
                        "kind": "public_author_MIT_weight" if name.endswith("maze.npz") else "source_or_generated_experiment"})
    private_names = ["RESOURCE_FALLBACK_FREEZE.json", "COLAB_QIQIAN_READINESS.private.json",
                     "COLAB_QIQIAN_READINESS_TERMINAL.json", "KAGGLE_READINESS.private.json",
                     "KAGGLE_READINESS_TERMINAL.json"]
    manifest = {
        "schema": "heptatrader.wsp.looped_maze.publication_manifest.v1",
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "suggested_repository_path": "research/wsp_looped_maze_20261225_7b12",
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "entries": entries,
        "private_resource_receipts_omitted_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in private_names},
        "private_Pocket4_inputs_or_parameters_included": False,
        "included_model_parameters": "Only MIT-licensed public maze.npz at the pinned author commit",
        "science_complete": True, "model_solver_calls": 140, "optimizer_updates": 0}
    target = OUTPUT / "PUBLICATION_MANIFEST.json"
    target.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"directory": str(OUTPUT), "files": len(FILES) + 1,
                      "bytes": sum(x.stat().st_size for x in OUTPUT.rglob("*") if x.is_file()),
                      "manifest_sha256": hashlib.sha256(target.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
