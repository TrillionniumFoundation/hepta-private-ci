"""Bind unchanged sources and the actual completed same-runtime RR qualification."""

import importlib.util
from pathlib import Path
import platform
import sys

from admission import read, require, sha, verify_source


def paths(args):
    root = Path(__file__).resolve().parent
    for location in (args.cv_source, args.source, args.rr_source / "numeric", args.rr_source / "rr", args.rr_source, root):
        sys.path.insert(0, str(location))


def load_experiment(args, protocol):
    spec = importlib.util.spec_from_file_location("frozen_original_training_experiment", args.training_source / "experiment.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.Experiment(args.source, args.cv_source, args.ancestors, args.data, protocol)
    paths(args)
    return result


def environment():
    import numpy as np
    import torch
    import PIL
    return {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
            "device": "cpu", "dtype": "float64", "threads": torch.get_num_threads()}, PIL.__version__


def admit(args, root, p, population_sha):
    pins = {}
    sources = (("source_manifest_sha256", root, "SOURCE_MANIFEST.json", None),
               ("parent_source_manifest_sha256", args.source, "NUMERICAL_SOURCE_MANIFEST.json", p["parent_source_manifest_sha256"]),
               ("cv_source_manifest_sha256", args.cv_source, "SOURCE_MANIFEST.json", p["cv_source_manifest_sha256"]),
               ("rr_source_manifest_sha256", args.rr_source, "SOURCE_MANIFEST.json", p["rr_source_manifest_sha256"]),
               ("original_training_manifest_sha256", args.training_source, "SOURCE_MANIFEST.json", p["original_training_manifest_sha256"]))
    for key, directory, manifest, expected in sources:
        pins[key] = verify_source(directory, manifest, expected)
    qualification, admitted = (read(args.rr_qualification / name) for name in ("RESULTS.json", "ADMISSION.json"))
    actual, pillow = environment()
    require(sha(args.rr_qualification / "RESULTS.json") == p["rr_qualification_result_sha256"]
            and sha(args.rr_qualification / "ADMISSION.json") == p["rr_qualification_admission_sha256"]
            and qualification["status"] == "complete_registered_positive_RR_neural_qualification"
            and qualification["source_pins"]["source_manifest_sha256"] == p["rr_source_manifest_sha256"]
            and qualification["environment"] == admitted["environment"] == actual
            and qualification["pillow"] == admitted["pillow"] == pillow
            and qualification["complete_generator_gradient_vectors"] == 147
            and qualification["actual_complete_outputs"] == 346
            and len(qualification["completed"]) == 52 and qualification["optimizer_updates"] == 0,
            "The actual full RR qualification or exact numerical environment differs")
    require(sha(args.data / "RESULTS.json") == p["data_result_sha256"], "Original complete target data changed")
    pins.update(protocol_sha256=sha(root / "PROTOCOL.json"), population_sha256=population_sha,
                ancestor_file_sha256=p["ancestor_file_sha256"], rr_qualification_result_sha256=p["rr_qualification_result_sha256"],
                rr_qualification_admission_sha256=p["rr_qualification_admission_sha256"], environment=actual, pillow=pillow)
    return pins
