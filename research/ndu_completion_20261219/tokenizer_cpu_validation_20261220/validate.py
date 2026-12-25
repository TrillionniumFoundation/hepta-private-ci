"""Run frozen v3 tokenizer/processor gates locally, with no model weights."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CONTROL = HERE.parent / "generative_controller"
COHORT = CONTROL / "new_cohort/constrained_generation_v1"
FREEZE = COHORT / "ACTOR_SOURCE_FREEZE_V3.json"
CONFIG_IDENTITY = {"bytes": 726, "sha256": "660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd"}


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def source_identities():
    frozen = json.loads(FREEZE.read_text())
    result = {}
    for row in frozen["bundled_dependencies"]:
        actual = identity(ROOT / row["source_path"])
        if actual != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("source differs from v3 freeze: " + row["source_path"])
        result[row["source_path"]] = actual
    input_path = str((COHORT / "INPUTS.json").relative_to(ROOT))
    row = next(row for row in frozen["files"] if row["path"] == input_path)
    result[input_path] = identity(ROOT / input_path)
    if result[input_path] != {key: row[key] for key in ("bytes", "sha256")}:
        raise ValueError("input masks differ from v3 freeze")
    for path in (FREEZE, Path(__file__).resolve()):
        result[str(path.relative_to(ROOT))] = identity(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--phase", choices=("tokenizer", "processor"), required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {"schema": "hepta.ndu.corrected-v3-cpu-validation.v1", "phase": args.phase,
              "status": "started", "stage": "source_binding",
              "scope": "live pinned tokenizer; optional CPU processor with synthetic scores",
              "original_failed_cloud_run_reclassified": False, "model_weight_loads": 0,
              "model_generate_calls": 0, "gpu_tensor_calls": 0, "sealed_reference_labels_read": False,
              "python_version": platform.python_version(),
              "platform": {"system": platform.system(), "machine": platform.machine()}}
    try:
        before = source_identities()
        report["sources"] = before
        sys.path[:0] = [str(CONTROL / "ascii_mask_decoder"), str(CONTROL / "constrained_controller")]
        from transformers import AutoConfig, AutoTokenizer
        from tokenizer_admission import admit_fixed_tokenizer

        report["stage"] = "tokenizer_load"
        phase_start = time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(
            args.tokenizer_dir, trust_remote_code=False, local_files_only=True, use_fast=True)
        report["tokenizer_load_wall_seconds"] = time.perf_counter() - phase_start
        report["tokenizer_implementation"] = type(tokenizer).__module__ + "." + type(tokenizer).__name__
        report["stage"] = "tokenizer_admission"
        phase_start = time.perf_counter()
        admission = admit_fixed_tokenizer(tokenizer, args.tokenizer_dir)
        report["tokenizer_admission_wall_seconds"] = time.perf_counter() - phase_start
        write(args.output_dir / "TOKENIZER_ADMISSION.json", admission.receipt)
        report["tokenizer_admission_passed"] = True
        report["processor_preflight_passed"] = None
        if args.phase == "processor":
            report["stage"] = "processor_preflight"
            import torch
            from processor_preflight import preflight_processor

            torch.set_num_threads(2)
            if identity(args.tokenizer_dir / "config.json") != CONFIG_IDENTITY:
                raise ValueError("config.json differs from the original model manifest")
            config = AutoConfig.from_pretrained(args.tokenizer_dir, trust_remote_code=False, local_files_only=True)
            inputs = json.loads((COHORT / "INPUTS.json").read_text())
            report["model_config_identity"] = CONFIG_IDENTITY
            report["model_vocabulary_size"] = config.vocab_size
            report["torch_build"] = {"version": torch.__version__, "cuda": torch.version.cuda}
            report["cpu_threads"] = torch.get_num_threads()
            phase_start = time.perf_counter()
            preflight = preflight_processor(tokenizer, admission,
                [packet["damaged_text"] for packet in inputs["packets"]], config.vocab_size)
            report["processor_preflight_wall_seconds"] = time.perf_counter() - phase_start
            write(args.output_dir / "PROCESSOR_PREFLIGHT.json", preflight)
            report["processor_preflight_passed"] = True
        if source_identities() != before:
            raise ValueError("source bytes changed during validation")
        report["source_bytes_unchanged"] = True
        report["environment_distributions"] = {
            d.metadata["Name"]: d.version for d in metadata.distributions()}
        report["outputs"] = {p.name: identity(p) for p in sorted(args.output_dir.glob("*.json"))}
        report["stage"], report["status"] = "completed", "passed"
    except Exception as error:
        message = str(error).replace(str(args.tokenizer_dir), "<tokenizer-dir>").replace(str(ROOT), "<repository>")
        report["status"] = "failed"
        report["failure"] = {"type": type(error).__name__, "message": message}
    report["wall_seconds"] = time.perf_counter() - started
    write(args.output_dir / "VALIDATION.json", report)
    print(json.dumps({key: report.get(key) for key in ("phase", "status", "stage",
        "tokenizer_admission_passed", "processor_preflight_passed", "failure", "wall_seconds")}, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
