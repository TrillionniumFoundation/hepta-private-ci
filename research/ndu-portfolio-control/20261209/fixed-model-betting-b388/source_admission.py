"""Exact prior source, current runtime and all-five-checkpoint admission."""

from pathlib import Path
import platform
import sys

from common import identity, module_from, read, require, sha, verify_source
from plan import original_models, protocol, registration


def environment():
    import numpy as np
    import torch
    return {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
            "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()}


def detailed_environment():
    import PIL
    return {**environment(), "pillow": PIL.__version__, "platform": platform.platform(),
            "machine": platform.machine()}


def original_cv_qualification(directory, p):
    names = ("RESULTS.json", "ADMISSION.json", "COMPONENTS.json", "KERNEL_V5_QUALIFICATION.json")
    result, admitted, components, kernel = [read(directory / name) for name in names]
    require(result["status"] == "complete_fixed_parameter_qualification"
            and result["complete_student_paths"] == 195 and result["core_transitions"] == 585
            and result["media_files"] == 780 and result["gradient_vectors"] == 96
            and result["optimizer_updates"] == result["clipping_calls"] == 0
            and len(result["completed"]) == 48 and result["primary_paired_paths"] == 192
            and result["additional_original_path_parity_paths"] == 3
            and [row["mask"] for row in result["summaries"]] == [1, 8, 15]
            and all(row["independent_replicates"] == 16 and len(row["blocks"]) == 55
                    for row in result["summaries"]),
            "The full original same-runtime numerical qualification is required")
    require(admitted["environment"] == environment()
            and admitted["source_manifest_sha256"] == p["cv_manifest_sha256"]
            and admitted["parent_source_manifest_sha256"] == p["parent_manifest_sha256"]
            and result["model_unchanged_sha256"] == admitted["model_sha256"]
            == original_models()["models"][0]["model_sha256"]
            and result["kernel_profile"] == admitted["kernel_profile"] == kernel["kernel_profile"] == p["kernel_profile"]
            and result["core_profile"] == admitted["core_profile"] == p["core_profile"]
            and result["kernel_unit_qualification_sha256"] == admitted["kernel_qualification_sha256"]
            == sha(directory / "KERNEL_V5_QUALIFICATION.json"), "Prior numerical source, model, runtime or profile differs")
    require(components["status"] == kernel["status"] == "passed"
            and kernel["preserved_coordinates"] == 31 and kernel["preserved_forward_scalar_bits"] == 434
            and kernel["preserved_gradient_scalar_bits"] == 372
            and kernel["kernel_api_attempts"] == 4 and kernel["autograd_calls"] == 6
            and kernel["neural_model_instantiations"] == kernel["random_draws"] == kernel["optimizer_updates"] == 0
            and not kernel["new_region_uniform_floating_error_certificate_claimed"],
            "The original numerical extension qualification is incomplete")
    return {name: sha(directory / name) for name in names}


def dependencies(config):
    root, p = Path(__file__).resolve().parent, protocol()
    pins = {"source_manifest_sha256": verify_source(root),
            "protocol_sha256": sha(root / "PROTOCOL.json"),
            "registration_sha256": sha(root / "REGISTRATION.json"),
            "parent_manifest_sha256": verify_source(Path(config["source"]), p["parent_manifest_file"], p["parent_manifest_sha256"]),
            "cv_manifest_sha256": verify_source(Path(config["cv_source"]), expected=p["cv_manifest_sha256"]),
            "training_manifest_sha256": verify_source(Path(config["training_source"]), expected=p["training_manifest_sha256"]),
            "betting_manifest_sha256": verify_source(root / "betting_lib", expected=p["betting_manifest_sha256"])}
    require(read(root / "REGISTRATION.json") == registration(), "The complete scientific registration changed")
    require(sha(root / "ORIGINAL_MODELS.json") == p["original_models_sha256"]
            and sha(root / "betting_lib/proper_kernel.py") == p["proper_kernel_source_sha256"]
            and sha(Path(config["source"]) / "proper_joint_data_v1/kernel_intervals.py")
            == p["native_kernel_interval_source_sha256"], "Original model or native-risk arithmetic source changed")
    pins["same_environment_numerical_qualification"] = original_cv_qualification(Path(config["qualification"]), p)
    for row in original_models()["models"]:
        require(sha(root / row["checkpoint_receipt"]) == row["checkpoint_receipt_sha256"]
                and sha(root / row["training_result"]) == row["training_result_sha256"], "Original model receipt changed")
    require(sha(Path(config["data"]) / "RESULTS.json") == p["data_result_sha256"]
            and sha(Path(config["data"]) / "POSTERIOR.json") == p["posterior_sha256"], "Original target population changed")
    return pins


def checkpoint_map(path):
    value = read(path)
    expected = {row["endpoint"] for row in original_models()["models"]}
    require(set(value) == expected, "All five complete original checkpoint payloads are required")
    result = {}
    for row in original_models()["models"]:
        source = Path(value[row["endpoint"]])
        require(source.is_absolute() and source.resolve() == source and source.is_file() and not source.is_symlink(),
                "Use the original non-aliased complete checkpoint file")
        require(source.stat().st_size == row["checkpoint_bytes"] and sha(source) == row["checkpoint_sha256"],
                "A full original model/Adam checkpoint changed")
        result[row["endpoint"]] = str(source)
    return result


class FrozenModels:
    def __init__(self, config, mapping):
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        for key in ("cv_source", "source"):
            sys.path.insert(0, config[key])
        source = Path(config["training_source"])
        original = module_from(source / "experiment.py", "original_complete_cv_training_experiment")
        old_plan = module_from(source / "plan.py", "original_complete_cv_training_plan")
        self.experiment = original.Experiment(Path(config["source"]), Path(config["cv_source"]),
            Path(config["ancestors"]), Path(config["data"]), read(source / "PROTOCOL.json"))
        self.models, self.optimizers, self.receipts = {}, {}, {}
        old = original_models()
        for row in old["models"]:
            name, path, run = row["endpoint"], Path(mapping[row["endpoint"]]), row["original_run"]
            require(run in old_plan.runs(), "Original run was not among the complete frozen eight arms")
            require(sha(path) == row["checkpoint_sha256"], "The original complete checkpoint bytes changed")
            payload = torch.load(path, map_location="cpu", weights_only=True)
            require(self.experiment.digest(payload) == row["checkpoint_tensor_tree_sha256"],
                    "Original complete model/buffer/Adam payload tensor identity differs")
            del payload
            model, optimizer, completed = self.experiment.restore(
                path, row["checkpoint_sha256"], run, row["completed_updates"], old["historical_training_source_pins"])
            require(completed == [old_plan.case("TRAIN", run["training_replicate"], i)["case_id"]
                                  for i in range(row["completed_updates"])], "The original complete training prefix differs")
            require(self.experiment.digest(model.state_dict()) == row["model_sha256"]
                    and len(self.experiment.optimizer_step_counts(model, optimizer)) == 55
                    and set(self.experiment.optimizer_step_counts(model, optimizer).values()) == {row["completed_updates"]},
                    "A frozen model or all55 original Adam counters changed")
            self.models[name], self.optimizers[name] = model, optimizer
            self.receipts[name] = {"checkpoint_sha256": row["checkpoint_sha256"],
                "checkpoint_tensor_tree_sha256": row["checkpoint_tensor_tree_sha256"],
                "model_sha256": row["model_sha256"], "buffers_sha256": self.experiment.digest(dict(model.named_buffers())),
                "optimizer_sha256": self.experiment.digest(optimizer.state_dict()),
                "optimizer_step_counts": self.experiment.optimizer_step_counts(model, optimizer),
                "execution_snapshot_sha256": identity(self.experiment.validate(model)),
                "all_original_model_buffers_Adam_restored": True, "completed_updates": row["completed_updates"]}
        self.check_unchanged()

    def check_unchanged(self):
        for name, model in self.models.items():
            optimizer, receipt = self.optimizers[name], self.receipts[name]
            require(self.experiment.digest(model.state_dict()) == receipt["model_sha256"]
                    and self.experiment.digest(dict(model.named_buffers())) == receipt["buffers_sha256"]
                    and self.experiment.digest(optimizer.state_dict()) == receipt["optimizer_sha256"]
                    and self.experiment.optimizer_step_counts(model, optimizer) == receipt["optimizer_step_counts"]
                    and identity(self.experiment.validate(model)) == receipt["execution_snapshot_sha256"]
                    and all(parameter.grad is None for parameter in model.parameters()),
                    "Read-only confirmation changed a frozen model, buffer, Adam or gradient state")
