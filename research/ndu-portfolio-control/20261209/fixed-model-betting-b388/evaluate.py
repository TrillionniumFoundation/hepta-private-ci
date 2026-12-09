"""Five actual frozen models and exact native-kernel evidence for one block."""

from fractions import Fraction as F
import gzip
import json
import os
from pathlib import Path
import sys
import time
import traceback

from common import identity, inventory, read, require, sha, write
from plan import hypotheses, original_models


_WORKER = None


class Prefix:
    def __init__(self, operations, prefix):
        self.operations, self.prefix = operations, prefix

    def record(self, operation, event, address=()):
        self.operations.record(operation, event, (self.prefix, *address))


def initialize_worker(config, frozen_directory, worker_root):
    global _WORKER
    import torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    from capital import verify_frozen
    from source_admission import FrozenModels, checkpoint_map, dependencies, detailed_environment
    frozen = verify_frozen(Path(frozen_directory))
    require(dependencies(config) == frozen["source_pins"] and detailed_environment() == frozen["detailed_environment"],
            "A worker changed the frozen software or qualified backend")
    mapping = checkpoint_map(Path(config["checkpoints"]))
    require(mapping == frozen["checkpoint_files"], "A worker changed the five full original checkpoint paths")
    models = FrozenModels(config, mapping)
    require(models.receipts == frozen["models"], "The worker did not restore the complete frozen model/Adam identities")
    folder = Path(worker_root) / f"worker-{os.getpid()}"
    folder.mkdir()
    write(folder / "ADMISSION.json", {"source_pins": frozen["source_pins"], "models": models.receipts,
          "environment": detailed_environment(), "generated_paths_during_admission": 0,
          "optimizer_updates": 0, "all_five_complete_models_restored": True})
    _WORKER = {"models": models, "frozen": frozen, "freeze_sha256": sha(Path(frozen_directory) / "FROZEN.json"),
               "worker_admission_sha256": sha(folder / "ADMISSION.json")}


def evaluate_issued_block(directory):
    require(_WORKER is not None, "The complete worker restoration must precede scientific output")
    import numpy as np
    import torch
    from cv_path import complete_path_with_cv_factors
    from proper_joint_data_v1.contract import array_sha
    from proper_joint_data_v1.kernel_intervals import pair_record
    from proper_kernel import Interval, proper_student_term
    directory = Path(directory)
    issued = read(directory / "ISSUED.json")
    frozen, models = _WORKER["frozen"], _WORKER["models"]
    experiment = models.experiment
    require(issued["freeze_sha256"] == _WORKER["freeze_sha256"], "Block was not issued under this complete frozen family")
    operations = experiment.log_class(directory)
    before_rng = experiment.random_identity()
    started, cpu = time.perf_counter(), time.process_time()
    completed, stage = [], "original_public_input"
    try:
        models.check_unchanged()
        arrays, provenance = experiment.table.public(issued["mask"], issued["input_seed"])
        require(set(arrays) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
                "Only the original seven visible input fields may enter a model")
        public_sha = array_sha(arrays)
        public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
        with (directory / "PUBLIC.npz").open("xb") as handle:
            np.savez_compressed(handle, **arrays)
        write(directory / "INPUT.json", provenance)
        students, paths = {}, {}
        for original in original_models()["models"]:
            name = original["endpoint"]
            folder = directory / name
            folder.mkdir()
            students[name], paths[name] = [], []
            for particle in issued["particles"]:
                stage = {"endpoint": name, "particle": particle["index"], "phase": "actual_complete_native_path"}
                destination = folder / f"particle-{particle['index']:02d}"
                observed, factors, receipt, means, latents = complete_path_with_cv_factors(
                    models.models[name], public, particle, destination, Prefix(operations, name), issued["mask"])
                students[name].append(observed)
                paths[name].append({"particle": particle["index"], "status": receipt["status"],
                    "path_sha256": sha(destination / "PATH.json"), "observation_sha256": receipt["observation_sha256"],
                    "media_sha256": receipt["media_sha256"], "service_credits": receipt["service_account"]["spent_service_credits"]})
                require(receipt["status"] == "delivered" and len(receipt["core_transitions"]) == 3
                        and receipt["service_account"]["spent_service_credits"] == 185
                        and receipt["service_account"]["remaining_service_credits"] == 5,
                        "The unchanged complete path or its hard service ledger differs")
                completed.append({"endpoint": name, "particle": particle["index"], "path_sha256": paths[name][-1]["path_sha256"]})
                del factors, receipt, means, latents
        require(len(completed) == 20 and array_sha(arrays) == public_sha, "All twenty deliveries must precede target decoding")
        stage = "complete_Q_after_all_twenty_deliveries"
        operations.record("target_readback", "attempt", (issued["block_index"],))
        targets, weights, sampled, target_receipt = experiment.table.full_targets(
            arrays, issued["mask"], issued["target_seeds"], paths["ancestor"])
        operations.record("target_readback", "returned", (issued["block_index"],))
        write(directory / "TARGETS.json", target_receipt)
        cache, kernel_records, hashes, names = {}, [], {}, {}
        for name, values in students.items():
            for i, value in enumerate(values):
                hashes[id(value)] = array_sha(value)
                names.setdefault(hashes[id(value)], []).append(f"{name}/particle-{i:02d}")
        for i, value in enumerate(targets):
            hashes[id(value)] = array_sha(value)
            names.setdefault(hashes[id(value)], []).append(f"target-{i:02d}")

        def native(left, right):
            key = tuple(sorted((hashes[id(left)], hashes[id(right)])))
            if key not in cache:
                operations.record("native_kernel_interval", "attempt", key)
                record = pair_record(left, right, ("image", "audio", "video", "text"))
                operations.record("native_kernel_interval", "returned", key)
                cache[key] = Interval(F(*map(int, record["lower"])), F(*map(int, record["upper"])))
                kernel_records.append({"pair_key": list(key), "record": record})
            return cache[key]

        stage = "original_native_proper_risk_interval_arithmetic"
        terms = {}
        for name, observed in students.items():
            interval, calls = proper_student_term(tuple(observed), tuple(targets), tuple(weights), native)
            require(calls == 6 + 4 * len(weights), "The complete original PP/full-Q population changed")
            terms[name] = {"student_term": interval.json(), "logical_native_kernel_calls": calls,
                           "model_sha256": frozen["models"][name]["model_sha256"], "paths": paths[name]}
        paired = {}
        for hypothesis in hypotheses():
            candidate, reference = (terms[hypothesis[key]]["student_term"] for key in ("candidate", "reference"))
            difference = (Interval(**candidate) - Interval(**reference)).intersect(-3, 3)
            paired[hypothesis["hypothesis_id"]] = {"candidate": hypothesis["candidate"], "reference": hypothesis["reference"],
                                                  "difference": difference.json(), "common_QQ_cancels": True}
        with gzip.open(directory / "NATIVE_KERNEL_INTERVALS.json.gz", "xt") as handle:
            json.dump({"records": kernel_records, "observation_origins": names}, handle, sort_keys=True, allow_nan=False)
        write(directory / "MODEL_STUDENT_TERMS.json", terms)
        for operation, count in {"encode": 20, "shared": 60, "stop": 20, "decoder": 20, "emission": 20,
                                 "delivery": 20, "target_readback": 1, "native_kernel_interval": len(kernel_records),
                                 "autograd": 0, "optimizer_step": 0, "gradient_clip": 0}.items():
            require(operations.counts.get(operation + "_attempt", 0)
                    == operations.counts.get(operation + "_returned", 0) == count, "Actual operation population differs: " + operation)
        models.check_unchanged()
        require(experiment.random_identity() == before_rng, "A block changed an unowned RNG")
        observation = {"schema": "hepta.fixed-models.native-risk-block.v1", "status": "complete_twenty_path_native_risk_block",
            "freeze_sha256": _WORKER["freeze_sha256"], "case_id": issued["case_id"], "block_index": issued["block_index"],
            "mask": issued["mask"], "public_sha256": public_sha, "source_pins": frozen["source_pins"],
            "population_sha256": frozen["population_sha256"], "objective_sha256": frozen["objective_sha256"],
            "model_sha256": {name: row["model_sha256"] for name, row in frozen["models"].items()},
            "worker_admission_sha256": _WORKER["worker_admission_sha256"], "hypotheses": paired,
            "student_terms_sha256": sha(directory / "MODEL_STUDENT_TERMS.json"),
            "target_receipt_sha256": sha(directory / "TARGETS.json"),
            "kernel_intervals_sha256": sha(directory / "NATIVE_KERNEL_INTERVALS.json.gz"),
            "native_kernel_unique_evaluations": len(kernel_records), "native_kernel_logical_evaluations": 5 * (6 + 4 * len(weights)),
            "full_conditional_Q_support": len(weights), "complete_student_paths": 20, "media_files": 80,
            "core_transitions": 60, "actual_service_credits": 3700, "independent_statistical_blocks": 1,
            "actual_operations": operations.counts, "operation_log_sha256": sha(directory / "OPERATIONS.jsonl"),
            "all_five_models_buffers_Adam_unchanged": True, "optimizer_updates": 0, "autograd_calls": 0,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - started}
        write(directory / "OBSERVATION.json", observation)
        inventory(directory)
        return {"block_index": issued["block_index"], "case_id": issued["case_id"],
                "observation_sha256": sha(directory / "OBSERVATION.json"), "inventory_sha256": sha(directory / "ALL_FILES.json")}
    except BaseException as error:
        write(directory / "FAILED.json", {"stage": stage, "issued_case": issued, "completed_paths": completed,
              "registered_complete_paths": 20, "actual_operations": operations.counts,
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "automatic_retry_or_replacement": False, "optimizer_updates": 0})
        inventory(directory)
        raise
