"""Fit all raw critics using train/cal only; export the fixed ten-weight online gate."""
import argparse
from pathlib import Path

from freeze_decisions import sha, write
from .contracts import export_gate, read_labels, read_plan, source_identities
from .data import labeled_examples, load_cohort
from .fitting import fit_suite


def save_fit(suite, admission, identities, plan, out):
    suite["input_artifacts"] = {**admission["input_artifacts"], **identities}
    suite["actual_batch"] = admission["actual_batch"]
    suite["source_sha256"] = source_identities()
    write(out / "ADMISSION.json", admission)
    write(out / "CRITICS.json", suite)
    critic_sha = sha((out / "CRITICS.json").read_bytes())
    gate = export_gate(suite, critic_sha, plan)
    write(out / "ONLINE_GATE.json", gate)
    write(out / "CRITICS_FIXED_BEFORE_TEST_SCORING.json", {"critic_sha256": critic_sha,
        "critic_plan_sha256": gate["critic_plan_sha256"], "sealed_targets_read": False,
        "candidate_count": len(suite["candidates"]), "selected_family_count": len(suite["selected"]),
        "online_gate_sha256": sha((out / "ONLINE_GATE.json").read_bytes()),
        "admission_sha256": sha((out / "ADMISSION.json").read_bytes())})


def main():
    parser = argparse.ArgumentParser()
    for name in ("artifacts", "bundle", "selection-manifest", "train-targets", "calibration-targets", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    identities, labels_read = {}, []
    try:
        source_identities()
        plan, identities["controller_plan"] = read_plan()
        packets, indexed, selection, admission = load_cohort(args.artifacts, args.bundle, args.selection_manifest)
        examples = {}
        for split, path in (("train", args.train_targets), ("calibration", args.calibration_targets)):
            targets, identities[split + "_targets"] = read_labels(path, split, selection)
            labels_read.append(split)
            examples[split] = labeled_examples(packets, indexed, targets, split, selection["participants"][split])
        suite = fit_suite(examples["train"], examples["calibration"], plan)
        save_fit(suite, admission, identities, plan, args.out)
    except Exception as error:
        write(args.out / "FITTING_FAILURE.json", {"type": type(error).__name__, "error": str(error),
            "input_artifacts": identities, "label_splits_read": labels_read, "sealed_targets_read": False,
            "scientific_test_result_produced": False})
        raise


if __name__ == "__main__":
    main()
