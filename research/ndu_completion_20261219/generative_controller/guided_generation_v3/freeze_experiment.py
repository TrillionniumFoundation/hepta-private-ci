"""Freeze fixed guide identities and target-free neural-generation protocol."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import numpy as np

COMMIT = "53a308e7b77ea84581386e368d7fc5e5c1cbf24d"
PREFIX = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
          + COMMIT + "/research/ndu_completion_20261219/conditional_bridge_20261219/run/models/")
ARMS = ["initial", "conditional_nll", "ndu"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(root):
    previous = root.parent / "constrained_generation_v2"
    original = root.parent / "ascii_mask_decoder"
    finite = root.parent.parent / "conditional_bridge_20261219"
    raw_inputs = (previous / "frozen_bundle/INPUTS.json").read_bytes()
    inputs = json.loads(raw_inputs)
    assert inputs["target_content_included"] is False and len(inputs["packets"]) == 96
    assert [row["packet_index"] for row in inputs["packets"]] == list(range(96))
    assert all(set(row) == {"packet_index", "damaged_text", "input_bytes", "input_sha256",
                            "experimental_split"} for row in inputs["packets"])
    archived = {Path(row["path"]).name: row
                for row in json.loads((finite / "CHECKPOINT_ARCHIVE.json").read_text())["model_files"]}
    guides = {}
    for arm in ARMS:
        path = finite / "run/models" / (arm+".npz")
        raw = path.read_bytes()
        expected = archived[path.name]
        assert len(raw) == expected["bytes"] and sha(raw) == expected["sha256"]
        with np.load(path, allow_pickle=False) as obj:
            assert obj.files == ["logits"]
            logits = obj["logits"]
            assert logits.shape == (9025, 94) and logits.dtype == np.float64
            assert np.isfinite(logits).all()
            array_sha = sha(logits.astype("<f8", copy=False).tobytes(order="C"))
        guides[arm] = {"url": PREFIX+path.name, "bytes": len(raw), "sha256": sha(raw),
                       "logits_float64_le_sha256": array_sha,
                       "shape": [9025, 94], "dtype": "float64", "training": False}
    plan = json.loads((previous / "frozen_bundle/PLAN.json").read_text())
    plan.pop("prior_failed_run")
    plan["schema"] = "hepta.ndu.guided288-plan.v3"
    plan["intent"] = "Three fixed finite continuation guides coupled to a frozen Qwen decoder, one call per existing actor input per guide."
    plan["predecessor"] = {
        "request_id": "ndu-constrained96-cbdf-20261219-v2",
        "source_sha256": "0084acc628556d629ff83a0bed58e982bd73103b8545124b832e630f035b6c3f",
        "outputs_sha256": "67b7d35a1b7ea1b5719b89a1bb0d8f07c68ed3774be43b140fc5e475cfad302b",
        "prior_outputs_already_scored": True, "prior_results_informed_method": True,
        "all_new_comparisons_are_development": True,
    }
    plan["libraries"]["numpy"] = "2.4.6"
    plan["generation"].update({
        "calls": 288, "calls_per_packet": 3, "calls_per_packet_per_guide": 1,
        "order": "packet_index ascending, then initial/conditional_nll/ndu",
        "seed_rule": "same 2026124700+packet_index for each guide; no arm-specific seed search",
        "processing_order": "FSA legality, then temperature*absolute finite-guide log h(next byte position,last2), then unchanged temperature/top-k/top-p",
    })
    plan["guidance"] = {
        "arms": ARMS, "models": guides, "source_commit": COMMIT,
        "training": False, "Qwen_training": False, "hyperparameter_search": False,
        "temperature_multiplier": 0.7, "post_temperature_log_h_coefficient": 1.0,
        "formula": "legal logits z(t) + T*log h_psi(position+len(bytes(t)), context_after_all_bytes(t)); then the unchanged T/top-k/top-p warpers",
        "remaining_event": "all unconsumed known mask bytes and the frozen nonspace, nonunderscore hole convention",
        "terminal_log_h": 0.0, "backward_method": "absolute log-space sparse forward-reachable order-two contexts",
        "per_position_normalization": False,
        "current_state_log_h": "not subtracted because it is identical across candidates and cancels",
        "guide_token_likelihood_factor": "none; Qwen supplies the candidate-token score, guide supplies only remaining-event likelihood",
        "distilled_from_Qwen": False, "exact_Qwen_Doob_transform": False,
        "claim": "Hybrid approximation using previously frozen finite models, inspired by tractable probabilistic guidance. No exact neural conditioning or end-to-end neural NDU-training claim.",
    }
    plan["physical_cost"].update({
        "hard_output_token_bound": 3*sum(len(row["damaged_text"])+1 for row in inputs["packets"]),
        "per_call_preparation_includes_lookahead": True,
        "lookahead_preparation_subset_reported_separately": True,
        "processor_wall_subset_of_generation_reported": True,
        "guide_download_and_load_reported": True,
        "checkpoint_and_archive_overhead_in_actor_wall": True,
        "initial_valid_archive_and_refresh_every_completed_calls": 12,
        "archive_may_lag_latest_atomic_individual_checkpoints_on_hard_timeout": True,
        "final_archive_refresh_timing_retained_in_stdout": True,
    })
    plan["runtime"]["timeout_seconds"] = 600
    plan["runtime"]["duration_estimate"] = "Prior successful 96-call generation+preparation ~101s. Three sets plus shared setup and finite guidance expected below 600s; a ceiling, not a guaranteed duration."
    plan["failure_policy"] = "Stop on failed admission, download, guide validation or first invalid/incomplete generation. Retain atomic original checkpoints, partial attempts and observed costs; interrupted GPU effects remain unknown. Collect the same request after any timeout. No hidden retry, replacement result, target projection or unconstrained fallback."
    plan["evaluation_after_retention"].update({
        "comparison": "Report each frozen guide separately against the previously fixed Qwen/FSA action and fixed finite-model outputs on the same previously scored development inputs.",
        "no_new_independent_heldout_claim": True,
        "no_superiority_claim_over_finite_model_from_method_description": True,
        "no_selection_of_new_guides_or_parameters_from_this_run": True,
    })
    plan["claim_scope"] = "Actual Qwen generation guided by a finite backward approximation. Reused-cohort development comparison, not exact Qwen Doob sampling, neural NDU training, global portfolio optimality or multimodal validation."
    plan["references"] = [
        {"method": "GeLaTo", "title": "Tractable Control for Autoregressive Language Generation",
         "url": "https://proceedings.mlr.press/v202/zhang23g.html"},
        {"method": "Ctrl-G", "title": "Adaptable Logical Control for Large Language Models",
         "url": "https://arxiv.org/abs/2406.13892"},
    ]
    modules = {"mask_fsa": original / "mask_fsa.py", "tokenizer_admission": previous / "tokenizer_admission.py",
               "adapter": previous / "adapter.py", "lookahead": root / "lookahead.py",
               "guided_adapter": root / "guided_adapter.py"}
    return plan, inputs, raw_inputs, modules


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    plan, inputs, raw_inputs, modules = build(root)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "INPUTS.json").write_bytes(raw_inputs)
    (args.output / "PLAN.json").write_text(json.dumps(plan, sort_keys=True, indent=2)+"\n")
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
    source += "exec(compile(_runtime,'guided288_runtime.py','exec'))\n"
    ast.parse(source)
    assert len(source.encode()) <= 262144
    (args.output / "cloud_task.py").write_text(source)
    files = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
             for path in sorted(args.output.iterdir())}
    receipt = {"schema": "hepta.ndu.guided288-freeze.v3", "files": files, "modules": identities,
               "model_calls": 0, "targets_read": False, "frozen_before_new_model_outputs": True,
               "reused_previously_scored_cohort": True, "new_model_training": False}
    (args.output / "BUNDLE_MANIFEST.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
