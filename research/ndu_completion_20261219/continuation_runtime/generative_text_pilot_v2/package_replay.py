"""Snapshot the fixed pilot, historical reference inputs, and offline replayer."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--research-root", type=Path, required=True)
    parser.add_argument("--original-readout", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    source, dest = args.research_root.resolve(), args.destination.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    run = source / "continuation_runtime/generative_text_pilot_v2"
    binding = json.loads((run / "FROZEN_SOURCE_GITHUB.json").read_text())
    for row in binding["files"]:
        assert identity(source / row["path"]) == {k: row[k] for k in ("bytes", "sha256")}
    pilot = source / "generative_text_pilot"
    pins = json.loads((pilot / "SOURCE_MANIFEST.json").read_text())
    for row in pins["files"]:
        assert identity(pilot / row["path"]) == {k: row[k] for k in ("bytes", "sha256")}
    recovered = json.loads((run / "RECOVERY_VERIFIED.json").read_text())
    for row in recovered["files"]:
        assert identity(run / row["name"]) == {k: row[k] for k in ("bytes", "sha256")}
    decisions = json.loads((run / "controller/DECISIONS.json").read_text())
    scores = json.loads((run / "controller/SCORES.json").read_text())
    controller = source / "generative_controller"
    assert identity(controller / "SPEC.json")["sha256"] == decisions["spec_sha256"]
    assert identity(controller / "freeze_decisions.py")["sha256"] == decisions["selector_source_sha256"]
    assert identity(controller / "score_decisions.py")["sha256"] == scores["scorer_source_sha256"]

    def copy(src, relative):
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(src.read_bytes())
        assert identity(target) == identity(src)

    for name in [x["path"] for x in pins["files"]] + ["SOURCE_MANIFEST.json", "TRANSPORT_REVIEW.json", "verify_transport.py"]:
        copy(pilot / name, Path("source/generative_text_pilot") / name)
    for name in ["SPEC.json", "freeze_decisions.py", "score_decisions.py", "prepare_legacy_scoring.py", "README.md",
                 "DATA_ATTRIBUTION.md", "verify_controller.py", "verification_results.json",
                 "exact_stopping_oracle.py", "exact_stopping_oracle_results.json",
                 "colab_v1_admission_diagnostic/ADMISSION_REJECTION.json"]:
        copy(controller / name, Path("source/generative_controller") / name)
    for version in ("v1", "v2"):
        runtime = source / ("continuation_runtime/generative_text_pilot_" + version)
        for path in sorted(runtime.rglob("*")):
            if path.is_file() and path.suffix != ".py" and "__pycache__" not in path.parts:
                if path.name not in ("LIBRARY_RECEIPT.json", "PACKAGE_VERIFICATION.json"):
                    copy(path, Path("original_execution") / version / path.relative_to(runtime))
    for path in sorted((pilot / "transport_v1_source").glob("*")):
        if path.is_file():
            copy(path, Path("source/transport_v1_source") / path.name)
    bank = source / "continuation_runtime/epic_bank_original"
    provenance = json.loads((run / "controller/SOURCE_BINDING.json").read_text())
    assert identity(bank / "BANK_MANIFEST.json")["sha256"] == provenance["bank_manifest_sha256"]
    copy(bank / "BANK_MANIFEST.json", "provenance/historical_bank/BANK_MANIFEST.json")
    for row in provenance["target_identities"]:
        assert identity(bank / row["name"]) == {k: row[k] for k in ("bytes", "sha256")}
        copy(bank / row["name"], Path("provenance/historical_bank") / row["name"])
    for row in provenance["numeric_arm_identities"]:
        path = args.original_readout / "calculation/arms" / row["name"]
        assert identity(path) == {k: row[k] for k in ("bytes", "sha256")}
        copy(path, Path("provenance/numeric_arms") / row["name"])
    copy(source / "continuation_runtime/convex_readout_run_v1/LIBRARY_RECEIPT.json", "provenance/readout_original_library_receipt.json")
    copy(run / "replay_frozen_results.py", "replay_frozen_results.py")
    copy(Path(__file__), "package_replay.py")
    model = json.loads((run / "MODEL_MANIFEST.json").read_text())
    metadata = {"schema": "hepta.ndu.pilot-v2-replay-package.v1",
                "actor_commit": "d2a87ab5df68cfa271a7bb950c6872a990f9fd5d",
                "controller_protocol_commit": "072cd4b216e8097ad7825f71bc70db9ac3464237",
                "controller_implementation_commit": "87fcfd43cc0cea46878246265b3a29b0649d9b2c",
                "package_purpose": "Offline reproduction of retained 32-call pilot decisions and scores",
                "runtime_calls_retained": 32, "model_calls_during_packaging": 0,
                "historical_development_contexts": 16, "new_sealed_cohort_targets_included": False,
                "source_files_bound_to_runtime_hashes": True,
                "model_weights_included": False, "model_dependency": model,
                "historical_bank_subset": "BANK_MANIFEST and 16 text references used by the scoring preparer; numeric input scores are the 15 original arm JSON files. Complete media and 12 trained readouts are retained in the separately linked original archive.",
                "prior_failed_execution_included": True,
                "prepare_legacy_scoring_role": "Current exact-hash reconstruction helper; offline byte equality against original scoring inputs is verified separately."}
    (dest / "PACKAGE_SCOPE.json").write_text(json.dumps(metadata, indent=2) + "\n")
    readme = """# Hepta NDU: retained Colab pilot and frozen controller

This package preserves the successful 32-call Tesla T4 execution, its fixed actor
source, the earlier failed transport attempt, the fixed controller, all 11 policy
decisions, every reported score, and the exact historical scoring inputs.

## Offline reproduction

Python 3.12 or newer, standard library only:

```bash
python replay_frozen_results.py --out /absolute/new_replay_directory
```

The replayer validates every input digest, recreates the decision identity before
opening reference answers, reconstructs both scoring inputs, and compares the
complete policy and score payloads. It preserves measured costs. File paths and
the decision-file identities derived from their serialization change on relocation;
every policy, score, input digest, and source-binding payload is checked.
The command performs zero model calls and allocates no cloud resources.

`offline_verification/REPLAY_VERIFICATION.json` records the completed package check.
`original_execution/v2/RESULTS_ZH.md` explains all results. Both historical splits
are development evidence. There was no exact recovery among the eight historical
evaluation examples; preserving known characters came from the fixed projection.

## Actor source and external dependencies

Actor freeze: d2a87ab5df68cfa271a7bb950c6872a990f9fd5d.
Controller protocol: 072cd4b216e8097ad7825f71bc70db9ac3464237.
Controller implementation: 87fcfd43cc0cea46878246265b3a29b0649d9b2c.
GitHub blob and SHA256 evidence is under `original_execution/v2/FROZEN_SOURCE_GITHUB.json`.

A fresh GPU execution requires the public Qwen/Qwen3-0.6B model at revision
c1899de289a04d12100db370d81485cdf75e47ca and the recorded dependencies. Model
weights and tokenizer files are external; their exact lengths and digests are in
MODEL_MANIFEST.json. The frozen actor uses bounded RAM for its weight payload and
preserves the admitted runtime resource limits. Runtime hardware, software,
generation parameters, outputs, attempts, costs and release receipts are retained.
The offline replay makes no claim of bit-identical fresh GPU sampling.

## Data and provenance

Historical references and numeric-arm records remain isolated under `provenance`.
The source dataset is EPIC-KITCHENS under CC BY-NC 4.0; attribution is included in
`source/generative_controller/DATA_ATTRIBUTION.md`. Its dataset license is separate
from the model license. This package contains no targets from the new sealed cohort.
The complete historical media and original 12 trained readouts have their own
retained archive, identified in `provenance/readout_original_library_receipt.json`.
"""
    (dest / "README.md").write_text(readme)
    files = [{"path": str(p.relative_to(dest)), **identity(p)} for p in sorted(dest.rglob("*")) if p.is_file()]
    (dest / "INPUT_MANIFEST.json").write_text(json.dumps({"schema": "hepta.ndu.pilot-replay-input-manifest.v1", "files": files}, indent=2) + "\n")
    print(json.dumps({"directory": str(dest), "input_files": len(files), "model_calls": 0}))


if __name__ == "__main__":
    main()
