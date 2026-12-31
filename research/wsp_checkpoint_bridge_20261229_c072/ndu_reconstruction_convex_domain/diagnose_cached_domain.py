"""One fixed cached-output diagnostic. No model construction, forward or fitting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time
import types


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned_bytes(path, digest, size=None):
    path = Path(path)
    require(path.resolve() == path and path.is_file() and path.stat().st_size <= 1024 * 1024,
            "bounded regular protocol/source path")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest and (size is None or len(raw) == size),
            "protocol/source SHA and size")
    return raw


def load_checked_helper(name, path, pin):
    raw = pinned_bytes(path, pin["sha256"], pin["bytes"])
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def timeout_handler(signum, frame):
    raise TimeoutError("fixed 150-second cached diagnostic deadline")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    protocol_raw = pinned_bytes(Path(args.protocol), args.protocol_sha256)
    protocol = json.loads(protocol_raw)
    require(protocol["schema"] == "hepta.ndu.cached-convex-domain-protocol.v1", "fixed protocol schema")
    sources = {row["file"]: row for row in protocol["sources"]}
    require(set(sources) == {"diagnose_cached_domain.py", "cache_io.py", "cache_math.py"},
            "exactly three own source modules")
    own_before = {}
    for name, pin in sources.items():
        raw = pinned_bytes(here / name, pin["sha256"], pin["bytes"])
        own_before[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    io_tools = load_checked_helper("c072_cached_domain_io", here / "cache_io.py", sources["cache_io.py"])
    math_tools = load_checked_helper("c072_cached_domain_math", here / "cache_math.py", sources["cache_math.py"])
    input_pin = protocol["inputs_declaration"]
    inputs_raw = pinned_bytes(here / input_pin["file"], input_pin["sha256"], input_pin["bytes"])
    inputs = json.loads(inputs_raw)
    require(inputs["schema"] == "hepta.ndu.cached-convex-domain-inputs.v1", "fixed input declaration")
    require(len(inputs["reconstruction_caches"]) == 16 and len(inputs["raw_input_files"]) == 7
            and len(inputs["evaluations"]) == 8 and len(inputs["source_files"]) == 33,
            "fixed cache/target/metadata/source inventory")
    require(args.output == protocol["expected_output_directory"], "fixed isolated output directory")
    output = Path(args.output)
    require(output.parent.is_dir() and output.parent.resolve() == output.parent and not output.exists(),
            "new output in regular existing task directory")
    output.mkdir(mode=0o700)
    started, cpu_started = time.monotonic(), time.process_time()
    result = {
        "schema": "hepta.ndu.cached-convex-domain-result.v1", "status": "FAILED_OR_PARTIAL",
        "execution_completed": False, "protocol_sha256": args.protocol_sha256,
        "inputs_declaration_sha256": input_pin["sha256"],
        "source_identities_before": own_before, "records": [], "cache_load_attempts": 0,
        "cache_loads_completed": 0, "new_model_constructions": 0, "new_model_forwards": 0,
        "new_backwards": 0, "new_root_or_optimizer_solves": 0, "new_candidates": 0,
        "new_observations": 0, "new_TRAIN_reconstructions": 0,
        "missing_TRAIN_by_arm": inputs["missing_train"],
        "dataset_scope": inputs["dataset_contract"],
        "outside_box_does_not_imply_nonconcavity": True,
        "full_parameter_Hessian_or_candidate_domain_convexity_evaluated": False,
        "original_latent_logits_recovered": False,
        "raw_tensors_or_targets_published": False,
    }
    progress = (output / "PROGRESS.public.ndjson").open("xb")
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(150)
    try:
        require(sys.byteorder == "little" and platform.python_version() == inputs["interpreter"]["expected_python"],
                "fixed little-endian Python")
        require(Path(sys.executable).resolve() == Path(inputs["interpreter"]["resolved_path"]),
                "original interpreter resolution")
        result["cgroup_before"] = io_tools.cgroup_observation()
        result["original_input_identities_before"] = io_tools.inventory(inputs)
        require(len(result["original_input_identities_before"]) == 68, "68 fixed original identities")
        freeze = io_tools.load_json(inputs["original_root"], inputs["source_freeze"])
        require(freeze["files"] == inputs["source_files"], "full original source freeze identity chain")
        artifact = io_tools.load_json(inputs["original_root"], inputs["artifact_manifest"])
        require(artifact["private_pending_names"] == [] and artifact["private_unlisted_names"] == [],
                "original completed artifact inventory")
        for pin in inputs["reconstruction_caches"]:
            require(artifact["archives"]["private"]["members"][pin["relative_path"]]
                    == {key: pin[key] for key in ("bytes", "sha256")}, "cache-to-artifact manifest binding")
        result["directed_binary64_thresholds"] = math_tools.thresholds()
        result["exact_threshold_neighbor_checks"] = 6
        import torch
        require(str(torch.__version__) == inputs["interpreter"]["expected_torch"]
                and torch.version.cuda is None, "fixed CPU Torch; no dependency substitution")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        result["runtime"] = {"python": platform.python_version(), "torch": str(torch.__version__),
                             "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                             "cuda_build": torch.version.cuda}
        datasets = io_tools.prepared_targets(torch, inputs)
        result["normalized_target_identities"] = {split: data["identities"] for split, data in datasets.items()}
        eval_pins = {row["relative_path"]: row for row in inputs["evaluations"]}
        for index, pin in enumerate(inputs["reconstruction_caches"]):
            evaluation = io_tools.load_json(inputs["original_root"], eval_pins[pin["evaluation_relative_path"]])
            require(evaluation["generation"] == pin["expected_generation"]
                    and evaluation["label"] == pin["arm"] + ".final." + pin["split"]
                    and evaluation["phase"] == "final" and evaluation["split"] == pin["split"]
                    and evaluation["heldout_kind"] == "development_heldout"
                    and evaluation["used_for_step_selection"] is False, "saved evaluation generation and split")
            require(evaluation["private_predictions"][pin["modality"]]
                    == {"file": Path(pin["relative_path"]).name, "bytes": pin["bytes"], "sha256": pin["sha256"]},
                    "saved evaluation-to-cache identity")
            targets = datasets[pin["split"]]
            result["cache_load_attempts"] += 1
            cache, identity = io_tools.load_cache(torch, inputs, pin, targets)
            result["cache_loads_completed"] += 1
            kind = pin["modality"]
            rows = []
            for i in range(64):
                width = 784 if kind == "image" else 4096
                valid = width if kind == "image" else int(targets["lengths"][i])
                values = cache["reconstruction"][i].reshape(-1)[:valid].tolist()
                target_values = targets[kind][i].reshape(-1)[:valid].tolist()
                rows.append(math_tools.summarize_row(kind, values, target_values, i, width))
            summary = math_tools.summarize_rows(rows)
            require(summary["coordinates_checked"] == (50176 if kind == "image" else int(targets["lengths"].sum())),
                    "all image pixels or exactly valid speech coordinates")
            record = {"cache_index": index, "arm": pin["arm"], "modality": kind, "split": pin["split"],
                      "cache_identity": identity, "cache_keys": sorted(cache),
                      "generation": cache["generation"], "generation_matches_saved_evaluation": True,
                      "reconstruction_tensor_identity": io_tools.tensor_identity(torch, cache["reconstruction"]),
                      "target_identity": targets["identities"][kind + ".target"],
                      "length_identity": None if kind == "image" else targets["identities"]["speech.lengths"],
                      "summary": summary, "samples": rows}
            result["records"].append(record)
            progress.write(io_tools.encode({"cache_index": index, "arm": pin["arm"], "modality": kind,
                                           "split": pin["split"], "summary": summary}))
            progress.flush()
            os.fsync(progress.fileno())
            del cache, values, target_values, rows
        result["total_exact_bracket_evaluations"] = sum(row["summary"]["coordinates_checked"] for row in result["records"])
        require(result["total_exact_bracket_evaluations"] <= 2498560, "fixed maximum scalar workload")
        result["all_cache_points_inside_sufficient_box"] = all(row["summary"]["all_coordinates_in_sufficient_box"] for row in result["records"])
        result["all_cached_brackets_nonnegative"] = all(row["summary"]["exact_bracket_negative_count"] == 0 for row in result["records"])
        result["original_input_identities_after"] = io_tools.inventory(inputs)
        require(result["original_input_identities_after"] == result["original_input_identities_before"],
                "all 68 original files unchanged")
        require(pinned_bytes(Path(args.protocol), args.protocol_sha256) == protocol_raw,
                "protocol bytes unchanged")
        require(pinned_bytes(here / input_pin["file"], input_pin["sha256"], input_pin["bytes"]) == inputs_raw,
                "input declaration unchanged")
        for name, pin in sources.items():
            pinned_bytes(here / name, pin["sha256"], pin["bytes"])
        result["source_identities_after"] = own_before
        result["cgroup_after"] = io_tools.cgroup_observation()
        require(len(result["records"]) == result["cache_loads_completed"] == 16,
                "complete fixed diagnostic matrix")
        result.update(status="COMPLETED_CACHE_DIAGNOSTIC", execution_completed=True,
                      original_files_and_own_sources_unchanged=True)
    except BaseException as error:
        result["error_type"] = type(error).__name__
        result["error"] = str(error)[:512]
    finally:
        signal.alarm(0)
        progress.close()
        result["wall_seconds"] = time.monotonic() - started
        result["CPU_seconds"] = time.process_time() - cpu_started
        try:
            result["cgroup_terminal"] = io_tools.cgroup_observation()
        except BaseException as error:
            result["cgroup_terminal_error_type"] = type(error).__name__
        identity = io_tools.write_json_new(output / "RESULT.public.json", result)
        print(json.dumps({"status": result["status"], "execution_completed": result["execution_completed"],
                          "completed_caches": len(result["records"]), "result": identity}, sort_keys=True))
    return 0 if result["execution_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
