"""Run the frozen public learned-weight comparison once, with a sealed test phase."""
import argparse
import hashlib
import json
import os
import platform
import resource
import signal
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

for key in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"]:
    os.environ[key] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

from binding import atomic_json, sha, get_author_files, load_methods, raw_dataset, tensors

ROOT = Path(__file__).resolve().parent


def main(output):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    started = time.perf_counter(); cpu = time.process_time(); status = 1
    activity = {"schema": "heptatrader.wsp.diagnosis_repair.progress.v1",
        "started_at_utc": datetime.now(timezone.utc).isoformat(), "science_complete": False,
        "phase": "qualification", "completed_Adam_updates": 0, "source_training_updates": 0,
        "new_LLM_calls": 0, "inflight": None, "selected_cases": 0, "scored_cases": 0,
        "test_data_access_started": False, "download_receipts": [], "failure": None}

    def persist():
        atomic_json(output / "PROGRESS.json", activity)

    try:
        assert sys.flags.optimize == 0, "ASSERTIONS_MUST_BE_ENABLED"
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU, (500, 550))
        resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        def deadline(*_):
            raise TimeoutError("FROZEN_RESOURCE_LIMIT")
        signal.signal(signal.SIGALRM, deadline); signal.signal(signal.SIGXCPU, deadline)
        signal.alarm(540)
        freeze = json.loads((ROOT / "EXECUTION_FREEZE.json").read_text())
        for name, expected in freeze["files_sha256"].items():
            assert sha((ROOT / name).read_bytes()) == expected, "FROZEN_SOURCE_CHANGED:" + name
        activity["execution_freeze_sha256"] = sha((ROOT / "EXECUTION_FREEZE.json").read_bytes())
        activity["source_sha256"] = freeze["files_sha256"]
        import numpy as np
        import scipy
        import torch
        from experiment import select_case, score_case, qualify
        torch.set_num_threads(1); torch.set_num_interop_threads(1)
        torch.manual_seed(42); torch.use_deterministic_algorithms(True)
        versions = {"python": platform.python_version(), "numpy": np.__version__,
                    "scipy": scipy.__version__, "torch": torch.__version__,
                    "platform": platform.platform(), "affinity": sorted(os.sched_getaffinity(0)),
                    "torch_threads_initial": torch.get_num_threads(), "device": "cpu"}
        activity["versions"] = versions
        atomic_json(output / "ENVIRONMENT_BEFORE_MODEL_WORK.json", {
            "at_utc": datetime.now(timezone.utc).isoformat(), "versions": versions,
            "execution_freeze_sha256": activity["execution_freeze_sha256"],
            "versions_are_runtime_bound_not_predeclared": True, "Adam_updates": 0,
            "data_or_model_forward_calls": 0})
        spec = json.loads((ROOT / "ASSET_SPEC.json").read_text())
        activity["phase"] = "public_input_preparation"; persist()
        get_author_files(ROOT, spec, activity["download_receipts"])
        MLP32, methods, baselines, rank_pass, audits = load_methods(ROOT, torch, np, scipy)
        atomic_json(output / "ORIGINAL_FUNCTION_AST_BINDING.json", {
            "selected_nodes": audits, "namespace": "Real torch, NumPy, SciPy, dataclass; no fake modules",
            "bodies_changed": False, "excluded": "Unrelated editor/training/dataset-library CLI imports"})
        qualification = qualify(torch, np, rank_pass)
        atomic_json(output / "SYNTHETIC_QUALIFICATION.json", qualification)
        cfg = json.loads((ROOT / "original/review_followup/manifest.json").read_text())
        assert cfg["historical_analytical"] == baselines.CONFIG["analytical"]
        cfg_adam = cfg["settings"]["adam"]
        assert cfg_adam["epochs"] == 1000 and cfg_adam["batch_seed"] == 20261118
        assert cfg_adam["learning_rate"] == .001 and cfg_adam["batch_size"] == 50
        assert cfg["settings"]["strengths"] == [.25, .5, .75, 1.]
        splits = {dataset: json.loads((ROOT / filename).read_text()) for dataset, filename in spec["split_files"].items()}
        training_inputs = {}; tensors_by_dataset = {}
        for dataset in ["MNIST", "Fashion-MNIST"]:
            images, labels = raw_dataset(dataset, True, spec["data"], activity["download_receipts"], np)
            projection = splits[dataset]
            repair_ids = projection["repair_indices"]; validation_ids = projection["validation_indices"]
            assert len(repair_ids) == 200 and len(set(repair_ids)) == 200
            assert not set(repair_ids) & set(validation_ids)
            assert len(validation_ids) == (5979 if dataset == "MNIST" else 5980)
            assert np.array_equal(np.bincount(labels[np.asarray(repair_ids)], minlength=10), np.full(10, 20))
            repair = tensors(images, labels, repair_ids, torch, np)
            validation = tensors(images, labels, validation_ids, torch, np)
            tensors_by_dataset[dataset] = (repair, validation)
            training_inputs[dataset] = {"train_image_sha256": spec["data"][dataset]["train-images-idx3-ubyte"]["sha256"],
                "train_label_sha256": spec["data"][dataset]["train-labels-idx1-ubyte"]["sha256"],
                "projection_sha256": sha((ROOT / spec["split_files"][dataset]).read_bytes()),
                "repair_rows": len(repair_ids), "validation_rows": len(validation_ids),
                "repair_label_counts": [20] * 10}
            del images, labels
            persist()
        atomic_json(output / "INPUTS_QUALIFIED_BEFORE_FITTING.json", {
            "at_utc": datetime.now(timezone.utc).isoformat(), "inputs": training_inputs,
            "source_checkpoints": spec["checkpoints"], "test_data_accessed": False,
            "Adam_updates": activity["completed_Adam_updates"]})
        selections = []; states = {}
        for case in spec["cases"]:
            if time.perf_counter() - started > 450:
                raise TimeoutError("NEXT_CASE_RESOURCE_BOUND")
            activity["phase"] = "select:" + case["id"]; persist()
            raw_path = ROOT / "original" / case["path"]
            assert sha(raw_path.read_bytes()) == case["sha256"]
            state = torch.load(raw_path, weights_only=True, map_location="cpu")
            states[case["id"]] = state
            repair, validation = tensors_by_dataset[case["dataset"]]
            selection = select_case(case, state, repair, validation, cfg, output, activity, persist,
                                    MLP32, methods, rank_pass, torch, np)
            selections.append(selection); activity["selected_cases"] += 1; persist()
        assert activity["completed_Adam_updates"] == 24000
        assert sum(len(s["choices"]) for s in selections) == 24
        seal_files = {}
        for selection in selections:
            choice_file = output / selection["id"] / "SELECTION.json"
            seal_files[str(choice_file.relative_to(output))] = sha(choice_file.read_bytes())
            for choice in selection["choices"].values():
                path = output / choice["selected_file"]
                seal_files[choice["selected_file"]] = sha(path.read_bytes())
        seal = {"at_utc": datetime.now(timezone.utc).isoformat(),
                "execution_freeze_sha256": activity["execution_freeze_sha256"],
                "all24_choices_fixed": True, "test_access_started": False, "files": seal_files}
        atomic_json(output / "SELECTION_SEAL.json", seal)
        activity["selection_seal_sha256"] = sha((output / "SELECTION_SEAL.json").read_bytes())
        for name, expected in seal_files.items():
            assert sha((output / name).read_bytes()) == expected
        activity["phase"] = "sealed_test"; activity["test_data_access_started"] = True; persist()
        outcomes = []
        for dataset in ["MNIST", "Fashion-MNIST"]:
            images, labels = raw_dataset(dataset, False, spec["data"], activity["download_receipts"], np)
            test = tensors(images, labels, range(10000), torch, np)
            for case, selection in zip(spec["cases"], selections):
                if case["dataset"] != dataset:
                    continue
                for name, expected in seal_files.items():
                    assert sha((output / name).read_bytes()) == expected, "SELECTION_CHANGED_AFTER_SEAL"
                result = score_case(case, states[case["id"]], selection, test, output,
                                    MLP32, methods, rank_pass, torch, np)
                outcomes.append(result); activity["scored_cases"] += 1; persist()
            del images, labels, test
        atomic_json(output / "QUALITY_COMPARISON.json", {
            "schema": "heptatrader.wsp.diagnosis_repair.quality.v1",
            "cases": outcomes, "source_Adam_updates": activity["completed_Adam_updates"],
            "synthetic_optimizer_steps": 0, "new_LLM_calls": 0,
            "scope": "Three source checkpoints at fixed seed1001; no nine-case or new-editor claim"})
        assert activity["scored_cases"] == 3
        activity["science_complete"] = True; activity["phase"] = "complete"; status = 0
    except BaseException as error:
        activity["failure"] = {"type": type(error).__name__, "message": str(error)[:1600],
                               "traceback": traceback.format_exc(limit=12)}
    finally:
        signal.alarm(0)
        activity.update(finished_at_utc=datetime.now(timezone.utc).isoformat(), exit_code=status,
                        CPU_seconds=time.process_time() - cpu, wall_seconds=time.perf_counter() - started,
                        max_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
        persist()
        atomic_json(output / "COMPLETION.json", {k: v for k, v in activity.items() if k != "download_receipts"})
        print(json.dumps({k: activity[k] for k in ["science_complete", "phase", "completed_Adam_updates",
            "selected_cases", "scored_cases", "failure", "CPU_seconds", "wall_seconds", "exit_code"]}), flush=True)
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(main(parser.parse_args().output))
