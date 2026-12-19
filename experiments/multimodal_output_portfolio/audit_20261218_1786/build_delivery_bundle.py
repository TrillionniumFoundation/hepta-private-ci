"""Package retained evidence only; never fit, sample or execute project code."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root, files = args.root.resolve(), {}

    def add(path, destination=None):
        assert path.is_file() and not path.is_symlink(), path
        name = destination or str(path.relative_to(root))
        assert name not in files, name
        files[name] = path.read_bytes()

    add(root / "Hepta_NDU_Multimodal_Portfolio_Audit_20261218_ZH.md")
    add(root / "ndu-audit-evidence" / "development_verify.log")
    for directory in ["ndu-audit-evidence", "ce_anchor_v2", "ce_moment_anchor_v3", "ce_dual_edit_v1", "deliverables"]:
        for path in sorted((root / directory).rglob("*")):
            if (path.is_file() and path.suffix in {".py", ".json", ".md", ".patch", ".png", ".svg"}
                    and "__pycache__" not in path.parts and ".private." not in path.name
                    and path.name != "review_ce_anchor_boundary_checks.json"):
                add(path)
    for source, target in {
        "encoder_control_sufficiency_zh.md": "ENCODER_CONTROL_SUFFICIENCY_ZH.md",
        "masked_ndu_targets_zh.md": "MASKED_NDU_TARGETS_ZH.md",
        "general_ndu_sensitivity_zh.md": "GENERAL_NDU_SENSITIVITY_ZH.md",
        "common_clock_adapted_control_zh.md": "COMMON_CLOCK_ADAPTED_CONTROL_ZH.md",
        "joint_law_error_budget_zh.md": "JOINT_LAW_ERROR_BUDGET_ZH.md",
        "hia_ndu_arithmetic_zh.md": "HIA_NDU_ARITHMETIC_ZH.md",
        "ce_population_policy_gap_zh.md": "CE_POPULATION_POLICY_GAP_ZH.md",
        "terminal_label_ridge_error_zh.md": "TERMINAL_LABEL_RIDGE_ERROR_ZH.md",
        "single_row_ridge_closed_form_zh.md": "SINGLE_ROW_RIDGE_CLOSED_FORM_ZH.md",
        "single_row_ridge_implementation_g_zh.md": "SINGLE_ROW_RIDGE_IMPLEMENTATION_G_ZH.md",
        "ndu_scope_counterexamples_zh.md": "NDU_SCOPE_COUNTEREXAMPLES_ZH.md",
        "nonzero_ce_cohort_contract_zh.md": "NONZERO_CE_COHORT_CONTRACT_ZH.md",
        "ce_fixed_feature_dual_edit_zh.md": "CE_FIXED_FEATURE_DUAL_EDIT_ZH.md",
        "ce_finite_sample_regularized_critic_zh.md": "CE_FINITE_SAMPLE_REGULARIZED_CRITIC_ZH.md",
        "adaptive_ce_critic_martingale_zh.md": "ADAPTIVE_CE_CRITIC_MARTINGALE_ZH.md",
        "mean_ridge_streaming_edit_zh.md": "MEAN_RIDGE_STREAMING_EDIT_ZH.md",
        "cell_critic_control_and_heldout_integration_review_20261218.md": "CELL_CRITIC_CONTROL_AND_HELDOUT_REVIEW_ZH.md",
    }.items():
        add(root / "ndu-audit-evidence" / source, target)
    runtime = root / "runtime_evidence"
    for path in sorted(runtime.iterdir()):
        public = path.stem.isupper() and path.suffix == ".json" and path.name != "RUNTIME_AGENT_CHECKPOINT.json"
        original = path.name.endswith("_DELIVERY.zip") or path.name in {
            "NATIVE_AD3F_SHORT_TMP_PRETEST_FAILURE.zip",
            "colab_convex_DELIVERY.json", "rust_741459_receipt_v2.json",
            "NEURON_00DA7B_receipt.json",
        }
        native = path.suffix in {".stderr", ".stdout", ".patch"} and path.name.startswith(("NATIVE_", "NEURON_", "rust_741459"))
        network_progress = path.name.startswith("RECOVERY_CARGO_NETWORK_PROGRESS_") and path.suffix in {".csv", ".stderr"}
        verifier = path.name.startswith("verify_") and path.suffix == ".py"
        if path.is_file() and (public or original or native or verifier or network_progress):
            add(path)
    for path in sorted(runtime.rglob("NATIVE_*DELIVERY.json")):
        if path.parent != runtime:
            add(path)
    for directory in ["common_clock_attempt1", "common_clock_attempt2", "ce_mean_anchor_attempt1", "ce_moment_anchor_attempt1", "native_ad3f_cli_build_env_failure"]:
        add(runtime / directory / "DELIVERY.json")
    for name in ["ndu_common_noise_calibration.py", "PROTOCOL.md", "results.json"]:
        add(runtime / "common_clock_attempt2" / name)
    files["README.md"] = README.encode()
    manifest = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                for name, raw in sorted(files.items())}
    files["MANIFEST.json"] = (json.dumps({"schema": "hepta.ndu.delivery-manifest.v1", "files": manifest,
                                         "training_or_sampling_performed": False}, indent=2) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            entry = zipfile.ZipInfo(name, date_time=(2026, 12, 18, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            entry.compress_type = zipfile.ZIP_STORED if name.endswith(".zip") else zipfile.ZIP_DEFLATED
            archive.writestr(entry, raw)
    with zipfile.ZipFile(args.output) as archive:
        assert archive.testzip() is None and set(archive.namelist()) == set(files)
        for name, raw in files.items():
            assert archive.read(name) == raw
    raw = args.output.read_bytes()
    print(json.dumps({"path": str(args.output), "members": len(files), "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(), "all_members_verified": True}))


README = """# Hepta NDU multimodal portfolio evidence

The main Chinese report and mathematical appendices are at the archive root.
`ndu-audit-evidence/PUBLICATION_INDEX.json` separates published source, completed
native gates and remaining work. Source review is not a native test result.
Separate baseline counts must not be added as a single final integrated gate.

Original scientific delivery ZIPs are preserved under `runtime_evidence/`, including the
first common-clock serialization failure. Their delivery sidecars are separate
because an archive cannot contain its own final byte digest. Restore the v3
original and read it without fitting or sampling, from this extracted bundle:

```sh
python -m zipfile -e runtime_evidence/CE_MOMENT_ANCHOR_DELIVERY.zip runtime_evidence/ce_moment_anchor_attempt1
python ndu-audit-evidence/ce_moment_grid_readback.py runtime_evidence/ce_moment_anchor_attempt1 ce_moment_anchor_v3 ndu-audit-evidence/ce_moment_actual_interval_review.json --output new_v3_readback.json
python ndu-audit-evidence/review_ce_anchor_results.py runtime_evidence/ce_moment_anchor_attempt1/science/results_v3/*_FIT.json --output new_v3_intervals.json
```

The portable readers use the standard library and create new output files. Other
NumPy verifiers retain their original environment requirements. Original run
times, limits and exact source bindings remain in unmodified execution records.
Small fit gradients or zero coarse-grid regret do not establish zero continuous
policy loss. These terminal-law studies do not train a natural-media backbone.

MANIFEST.json hashes every other member. Fixed outer ZIP metadata dates describe
packaging only. Controller-private routing and transfer envelopes, credentials,
caches and whole repository clones are omitted. The original scientific
BUNDLE/DISPATCH records and native execution receipts retain their commands and
paths as execution provenance. Git commits named in the index retain the
published source; included patches supplement those commits.
"""


if __name__ == "__main__":
    main()
