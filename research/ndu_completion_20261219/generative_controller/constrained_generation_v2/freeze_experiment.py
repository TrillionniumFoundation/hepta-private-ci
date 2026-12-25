"""Freeze only target-free actor inputs, numerical source and an explicit plan."""
import argparse
import ast
import hashlib
import json
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    actor = root.parent / "new_cohort/runtime_v2/selection/actor_inputs"
    original = root.parent / "ascii_mask_decoder"
    packets, input_files = [], []
    for split in ("train", "calibration", "sealed_test"):
        source = actor / ("INPUTS_"+split+".json")
        raw = source.read_bytes()
        obj = json.loads(raw)
        assert obj["target_content_included"] is False
        for packet in obj["packets"]:
            assert set(packet) == {"packet_index", "damaged_text", "input_bytes", "input_sha256"}
            packets.append(dict(packet, experimental_split=split))
        input_files.append({"name": source.name, "bytes": len(raw), "sha256": sha(raw)})
    assert [packet["packet_index"] for packet in packets] == list(range(96))
    inputs = {"schema": "hepta.ndu.constrained96-inputs.v1", "target_content_included": False,
              "source_license": "CC BY-NC 4.0", "packets": packets}
    plan = {
        "schema": "hepta.ndu.constrained96-plan.v2", "date": "2026-12-19",
        "intent": "One new constrained generation per fixed target-free actor input.",
        "frozen_before_new_model_outputs": True,
        "prior_failed_run": {"request_id": "ndu-constrained96-cbdf-20261219-v1",
                             "original_archive_sha256": "f0325f6e489a740775377eb726e8765b0dcd3fc8413bfa0c9f13f14138965efb",
                             "model_calls": 0, "weights_downloaded": False,
                             "failure": "Original gate incorrectly required no normalizer; exact pinned payload has NFC.",
                             "runtime_released_after_collection": True,
                             "changes": ["Accept exact pinned encode-only NFC normalizer while retaining all decoder gates.",
                                         "Disable model-default config merging explicitly and retain effective settings."],
                             "unchanged": ["inputs", "model checkpoint", "prompt", "seeds", "sampling parameters", "evaluation metrics"]},
        "model": {"id": "Qwen/Qwen3-0.6B", "revision": "c1899de289a04d12100db370d81485cdf75e47ca",
                  "training": False, "dtype": "float16", "trust_remote_code": False,
                  "weight": {"path": "model.safetensors", "bytes": 1503300328,
                             "sha256": "f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b"}},
        "libraries": {"transformers": "4.51.3", "tokenizers": "0.21.4", "huggingface-hub": "0.30.2",
                      "safetensors": "0.5.3", "torch": "provider-installed; exact version recorded"},
        "cohort": {"inputs": input_files, "packets": 96, "split_order": ["train", "calibration", "sealed_test"],
                   "reuse_of_previously_scored_inputs": True, "new_independent_test_claimed": False,
                   "historical_results_informed_method": True, "targets_exported_to_actor": False,
                   "scoring_targets_read_by_this_builder": False, "pretraining_contamination_known": False},
        "generation": {"calls": 96, "calls_per_packet": 1, "seed_base": 2026124700,
                       "do_sample": True, "temperature": 0.7, "top_k": 20, "top_p": 0.8,
                       "batch_size": 1, "num_beams": 1, "enable_thinking": False,
                       "use_model_defaults": False,
                       "max_new_tokens": "ASCII mask length plus terminal EOS, at most 64",
                       "processing_order": "FSA legality then temperature/top-k/top-p",
                       "postprocessing": "none; retain exact verified raw output bytes"},
        "tokenizer_admission": "Pinned file identities and libraries; exact NFC input normalizer, sole ByteLevel decoder, full ASCII token inspection, every admitted singleton and bounded concatenation, all one-byte pairs, terminal EOS and each whole completion.",
        "physical_cost": {"hard_output_token_bound": 6144, "actual_input_and_output_tokens_retained": True,
                          "gpu_generation_wall_and_cuda_events_retained": True,
                          "tokenizer_admission_model_setup_and_FSA_preparation_reported_separately": True,
                          "model_weight_file_written": False},
        "runtime": {"provider": "colab", "account": "sunfo", "accelerator": "T4", "timeout_seconds": 600,
                    "allocation_attempts": 1, "account_rotation": False,
                    "timeout_is_ceiling_not_requested_compute_duration": True},
        "failure_policy": "Stop on failed admission or first invalid/incomplete generation; retain all attempted identities, raw generated IDs when available and costs. No unconstrained fallback, target projection or automatic retry of unknown cloud effects.",
        "evaluation_after_retention": {"metrics": ["raw exact match", "missing-character accuracy",
                                                   "all visible-byte agreement", "completion fraction",
                                                   "actual model calls, tokens and latency", "empirical entropic certainty equivalent"],
                                       "comparison": "Frozen existing copy/free generation baselines on the same inputs; label this a reused-cohort follow-up.",
                                       "test_outcomes_must_not_select_new_hyperparameters": True},
        "claim_scope": "Constraint-correct text-restoration action for a frozen decoder; not model-weight training, global conditional sampling, multimodal semantic validation or global portfolio optimality.",
    }
    args.output.mkdir(parents=True, exist_ok=False)
    for name, obj in (("PLAN.json", plan), ("INPUTS.json", inputs)):
        (args.output / name).write_text(json.dumps(obj, sort_keys=True, indent=2)+"\n")
    modules = {"mask_fsa": original / "mask_fsa.py", "tokenizer_admission": root / "tokenizer_admission.py",
               "adapter": root / "adapter.py"}
    identities = {name: {"bytes": len(path.read_bytes()), "sha256": sha(path.read_bytes())}
                  for name, path in modules.items()}
    runtime = (root / "cloud_runtime.py").read_text()
    identities["cloud_runtime"] = {"bytes": len(runtime.encode()), "sha256": sha(runtime.encode())}
    source = "import hashlib,json,sys,types\n"
    for name, path in modules.items():
        code = path.read_text()
        source += (f"_code={code!r}\nassert hashlib.sha256(_code.encode()).hexdigest()=={sha(code.encode())!r}\n"
                   f"_module=types.ModuleType({name!r})\nsys.modules[{name!r}]=_module\n"
                   f"exec(compile(_code,{(name+'.py')!r},'exec'),_module.__dict__)\n")
    source += f"PLAN=json.loads({json.dumps(plan, sort_keys=True)!r})\n"
    source += f"INPUTS=json.loads({json.dumps(inputs, sort_keys=True)!r})\n"
    source += f"MODULE_IDENTITIES=json.loads({json.dumps(identities, sort_keys=True)!r})\n"
    source += f"_runtime={runtime!r}\nassert hashlib.sha256(_runtime.encode()).hexdigest()=={sha(runtime.encode())!r}\n"
    source += "exec(compile(_runtime,'constrained96_runtime.py','exec'))\n"
    ast.parse(source)
    assert len(source.encode()) <= 262144
    (args.output / "cloud_task.py").write_text(source)
    files = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
             for path in sorted(args.output.iterdir())}
    receipt = {"schema": "hepta.ndu.constrained96-freeze.v1", "files": files,
               "modules": identities, "model_calls": 0, "targets_read": False,
               "frozen_before_new_model_outputs": True, "reused_previously_scored_cohort": True}
    (args.output / "BUNDLE_MANIFEST.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
