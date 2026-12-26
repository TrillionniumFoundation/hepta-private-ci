"""Two fixed local methods over the complete parent-model parameter field."""

import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def load_verified_module(name, path, expected):
    require(name not in sys.modules, "unexpected previous module import: " + name)
    source = Path(path).read_bytes()
    require(hashlib.sha256(source).hexdigest() == expected, "source changed before module compilation: " + name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def peak_rss():
    try:
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform == "darwin":
            return {"bytes": int(value), "source": "getrusage process-lifetime peak RSS"}
        if sys.platform.startswith("linux"):
            return {"bytes": int(value * 1024), "source": "getrusage process-lifetime peak RSS; Linux KiB converted to bytes"}
    except ImportError:
        pass
    return {"bytes": None, "source": "peak RSS unavailable on this platform"}


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output = Path(args.out)
    require(output.is_absolute() and output.is_dir(), "launcher-created absolute output directory required")
    require(sorted(path.name for path in output.iterdir()) == ["SOURCE_ADMISSION.json"], "new launcher admission directory required")
    identity, counts, identities = None, {}, {}
    progress = {"stage": "source_admission"}
    try:
        receipt_path = output / "SOURCE_ADMISSION.json"
        require(sha(receipt_path) == args.admission_receipt_sha256, "external source-admission receipt SHA mismatch")
        receipt = json.loads(receipt_path.read_text())
        require(receipt["schema"] == "pft.full-parameter-inverse.source-admission.v1" and receipt["verification_before_ml_interpreter_start"] is True,
                "external source admission is required")
        require(receipt["manifest_sha256"] == args.source_manifest_sha256, "launcher/child source manifest mismatch")
        manifest_path = HERE / "SOURCE_FREEZE.json"
        require(sha(manifest_path) == args.source_manifest_sha256, "source manifest changed after admission")
        manifest = json.loads(manifest_path.read_text())
        launcher = load_verified_module("pft_inverse_launcher", HERE / "launch_registered.py", manifest["files"]["launch_registered.py"])
        checked = launcher.verify_bundle(HERE, args.source_manifest_sha256)
        require(checked == receipt, "source-admission identities changed before child start")
        identities[str(manifest_path)] = {"sha256": args.source_manifest_sha256, "bytes": manifest_path.stat().st_size}
        identities[str(receipt_path)] = {"sha256": args.admission_receipt_sha256, "bytes": receipt_path.stat().st_size}
        for record in checked["files"].values():
            identities[record["path"]] = {"sha256": record["sha256"], "bytes": record["file_bytes"]}
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        modules = {}
        for name in ("inverse_math", "parameter_identity", "full_parameter_probe"):
            modules[name] = load_verified_module(name, HERE / (name + ".py"), manifest["files"][name + ".py"])
        forward_name = "../calibration_forward/calibration_forward.py"
        forward = load_verified_module("pft_frozen_calibration_forward", HERE / forward_name, manifest["files"][forward_name])
        forward_root = HERE.parent / "calibration_forward"
        forward_protocol = json.loads((forward_root / "PROTOCOL.json").read_text())
        require(manifest["files"]["../calibration_forward/PROTOCOL.json"] == protocol["forward_protocol_sha256"], "original forward protocol changed")
        require(manifest["files"]["../calibration_forward/SOURCE_FREEZE.json"] == protocol["forward_source_manifest_sha256"], "original forward source manifest changed")
        for key in ("model_sha256", "config_sha256", "input_manifest_sha256", "calibration_splits", "original_worker_sha256"):
            require(protocol[key] == forward_protocol[key], "input/worker pin differs from original forward protocol: " + key)
        runtime = forward.load_pinned_runtime(types.SimpleNamespace(source_manifest=str(forward_root / "SOURCE_FREEZE.json"),
            source_manifest_sha256=protocol["forward_source_manifest_sha256"]), forward_protocol, identities)
        write_json(output / "STARTED.json", {"protocol_id": protocol["id"], "source_manifest_sha256": args.source_manifest_sha256,
            "observation_rows": protocol["observation_rows"], "protection_rows": protocol["protection_rows"],
            "arms": protocol["arms"], "methods": protocol["methods"], "final_data_allowed": False})
        progress["stage"] = "input_admission"
        forward.admit(args.model, protocol["model_sha256"], identities)
        forward.admit(args.config, protocol["config_sha256"], identities)
        panels = forward.load_calibration_inputs(args.inputs, forward_protocol, identities)
        require(all(os.environ.get(name) == str(protocol["threads"]) for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")), "fixed pre-start thread environment required")
        require(os.environ.get("HF_HUB_OFFLINE") == "1" and os.environ.get("TRANSFORMERS_OFFLINE") == "1", "offline model loading required")
        progress["stage"] = "parent_loader"
        import torch
        require(str(torch.__version__) == protocol["required_torch"] and torch.version.cuda is None and torch.version.hip is None,
                "registered CPU Torch build required")
        runtime.set_threads()
        model, model_meta = runtime.load_model(types.SimpleNamespace(model=args.model, config=args.config))
        require(model_meta["transformers"] == protocol["required_transformers"], "registered Transformers build required")
        require("logits_to_keep" in inspect.signature(model.forward).parameters, "canonical forward lacks logits_to_keep")
        counts["loader_probe"] = model_meta["canonical_last_readout_parity"]
        identity = modules["parameter_identity"].FullParameterIdentity(model)
        memory_after_loader = peak_rss()
        experiment = modules["full_parameter_probe"].run_probe(model, identity, panels, protocol, forward, output, counts, progress)
        progress["stage"] = "final_identity_and_input_recheck"
        identity.check_parent()
        require(runtime.parameter_sha(model) == model_meta["parent_parameter_sha256"], "original runtime full-parent identity mismatch")
        for path, record in identities.items():
            require(sha(forward.regular(path)) == record["sha256"], "input/source changed during execution")
        result = {"protocol_id": protocol["id"], "complete": True, "experiment": experiment,
            "model": model_meta, "source_manifest_sha256": args.source_manifest_sha256,
            "external_source_admission_sha256": args.admission_receipt_sha256, "input_and_source_identities": identities,
            "parent_parameters_and_buffers_restored": True, "model_files_modified": False,
            "cost": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                "peak_rss_after_loader": memory_after_loader, "peak_rss_at_completion": peak_rss(),
                "admitted_file_bytes": sum(record["bytes"] for record in identities.values()),
                "scope": "source/input checks, loader probes, true autograd, both methods at three epsilons, restoration and artifact readback; launcher separately records complete child wall time"},
            "environment": {"python": platform.python_version(), "torch": str(torch.__version__),
                "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads()},
            "historical_runtime_qualification_transferred": False, "fresh_holdout_claim": False,
            "final_data_loaded": False, "historical_weight_recovery_claim": False, "global_optimum_claim": False,
            "uniform_hessian_or_jacobian_error_bound_claim": False, "decentralized_speedup_claim": False,
            "standard_multistep_backprop_training_speed_comparison": False}
        write_json(output / "FULL_PARAMETER_INVERSE_RESULT.json", result)
        return result
    except Exception as error:
        restoration_error = None
        if identity is not None:
            try:
                identity.restore("wrapper_exception")
            except Exception as restore_error:
                restoration_error = repr(restore_error)
        write_json(output / "FAILED.json", {"complete": False, "stage": progress["stage"],
            "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
            "restoration_error": restoration_error, "identity": None if identity is None else identity.metadata(),
            "counts": counts, "files_present": sorted(path.name for path in output.iterdir()),
            "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
            "peak_rss": peak_rss()})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "config", "inputs", "source-manifest-sha256", "admission-receipt-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    result = execute(parser.parse_args())
    print(json.dumps({"protocol_id": result["protocol_id"], "complete": result["complete"],
                      "all_registered_arms_evaluated": result["experiment"]["all_registered_arms_evaluated"]}))


if __name__ == "__main__":
    main()
