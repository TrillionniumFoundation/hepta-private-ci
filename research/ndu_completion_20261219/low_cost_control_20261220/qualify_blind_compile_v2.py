"""V2 cold-cost accounting and deployed-artifact checks on training inputs only."""

import argparse
import json
from pathlib import Path

import numpy as np

from blind_static_artifact import build_artifact, execute_artifact, source_identity
from frozen_generator import FrozenGenerator
from qualify_blind_compile import qualify
from run_train import SOURCE, SEEDS, checkpoint, read_npz, sha, write_json
from single_path import rollout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "training", "output-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    fixed = source_identity()
    old_report = SOURCE / "blind_compile_qualification.json"
    old_sha = sha(old_report)
    report = qualify(args.bundle, args.training)
    for record in report["records"]:
        compiled = record["compiled"]
        saved = compiled["per_execution_saved_macs"]
        if compiled["compile_macs"] != 864 or saved not in (288, 576):
            raise AssertionError("Incorrect cold compilation or per-execution cost")
        threshold = compiled["minimum_reuses_for_positive_net_macs"]
        if ((threshold - 1) * saved - 864 > 0 or threshold * saved - 864 <= 0
                or threshold != (4 if compiled["route"] == "" else 2)):
            raise AssertionError("Incorrect positive-amortization threshold")
        record["net_saved_macs_by_reuses"] = {str(n): n * saved - 864 for n in (1, 2, 3, 4)}
    with np.load(args.bundle / "data/train.npz", allow_pickle=False) as data:
        inputs = data["x"][:2].copy()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    deployments = []
    for seed in SEEDS:
        actor_path = args.training / f"{seed}_blind.npz"
        generator_path = checkpoint(args.bundle, seed)
        artifact = build_artifact(actor_path, generator_path, args.training / "manifest.json", seed)
        path = args.output_dir / f"blind_static_{seed}.json"
        write_json(path, artifact)
        expected_sha = sha(path)
        actor = read_npz(actor_path)
        rows = []
        for row in range(2):
            random_seed = 55291 + row
            actual = execute_artifact(path, expected_sha, generator_path, inputs[row:row + 1],
                                      np.random.default_rng(random_seed))
            reference = rollout(FrozenGenerator(generator_path), inputs[row:row + 1],
                                (actor["weight"], actor["bias"]), "blind",
                                np.random.default_rng(random_seed), greedy=True)
            if (actual["route"] != reference["route"] or actual["token"] != reference["token"]
                    or not np.array_equal(actual["image"], reference["image"])
                    or actual["samples"] != reference["samples"]
                    or actual["spent"] + actual["per_execution_saved_macs"] != reference["spent"]):
                raise AssertionError("Loaded artifact does not preserve the original payload and cost relation")
            actual["image"] = actual["image"].tolist()
            rows.append(dict(training_row=row, original_macs=reference["spent"],
                             payload_and_rng_equal=True, execution=actual))
        deployments.append(dict(seed=seed, artifact=path.name, artifact_sha256=expected_sha,
                                compiled=artifact["compiled"], executions=rows))
    if sha(old_report) != old_sha or fixed != source_identity():
        raise ValueError("Historical v1 evidence or current source changed")
    report.update(schema="hepta.ndu.blind-specialization-qualification.v2",
                  source_sha256=fixed, qualification_v2_source_sha256=sha(__file__),
                  v1_report_sha256=old_sha, v1_source_archive_sha256=sha(SOURCE / "blind_compile_v1_source.tar.gz"),
                  deployments=deployments, actual_artifact_deployment_pairs=6,
                  artifact_generation_compile_macs=3 * 864,
                  qualification_work_cost_separate_from_deployment=True,
                  artifact_recompilation_during_execution=False)
    write_json(args.output_dir / "qualification_v2.json", report)
    print(json.dumps({"passed": report["passed"], "artifacts": len(deployments),
                      "deployed_training_pairs": 6, "artifact_generation_compile_macs": 3 * 864}))


if __name__ == "__main__":
    main()
