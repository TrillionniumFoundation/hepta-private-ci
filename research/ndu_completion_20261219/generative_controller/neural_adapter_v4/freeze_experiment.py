"""Freeze both stages' protocol, training labels and evaluation source template."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random

ARMS = ["warm_frozen", "conditional_nll", "ndu_self_normalized", "ndu_unbiased_m"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(root):
    previous = root.parent/"constrained_generation_v2"
    original = root.parent/"ascii_mask_decoder"
    label_path = root.parent.parent/"conditional_bridge_20261219/reproduction/scoring_only/TARGETS_train.json"
    raw_labels = label_path.read_bytes()
    assert sha(raw_labels) == "62e22283e57d30deadb896faefe2cfd47c086ddf36c9b08bacc941e38effea35"
    labels = json.loads(raw_labels)
    assert labels["experimental_split"] == "train" and len(labels["packets"]) == 32
    public_raw = (previous/"frozen_bundle/INPUTS.json").read_bytes()
    assert sha(public_raw) == "78274940422d33d10cb49994ae6e003d11dd4e267425cace369ecef78870410e"
    public = json.loads(public_raw)
    train = {"schema": "hepta.ndu.adapter-train-inputs.v4", "target_content_included": False,
             "packets": [r for r in public["packets"] if r["experimental_split"] == "train"]}
    assert [r["packet_index"] for r in train["packets"]] == list(range(32))
    target_rows = []
    for packet, target in zip(train["packets"], labels["packets"]):
        assert packet["packet_index"] == target["packet_index"]
        mask, text = packet["damaged_text"], target["target_text"]
        assert len(mask) == len(text) and text.isascii()
        assert all(33 <= ord(b) <= 126 and b != "_" if a == "_" else a == b for a,b in zip(mask,text))
        target_rows.append({"packet_index": target["packet_index"], "target_text": text,
                            "target_sha256": sha(text.encode("ascii"))})
    training_labels = {"schema": "hepta.ndu.adapter-authorized-train-labels.v4",
        "experimental_split": "train", "packets": target_rows, "source_sha256": sha(raw_labels),
        "source_license": labels["source_license"], "explicitly_actor_visible_for_this_training": True,
        "calibration_or_sealed_targets_included": False}
    warm_rng, continue_rng = random.Random(2026124801), random.Random(2026124802)
    warm = [[warm_rng.randrange(32) for _ in range(4)] for _ in range(8)]
    continuation = [[continue_rng.randrange(32) for _ in range(4)] for _ in range(16)]
    baseline = json.loads((previous/"frozen_bundle/PLAN.json").read_text())
    libraries = dict(baseline["libraries"], numpy="2.4.6", torch="2.14.1+cu130")
    plan = {
        "schema": "hepta.ndu.neural-adapter-two-phase-plan.v4",
        "intent": "Train a rank-four output-head adapter on a frozen Qwen backbone using train-only labels; compare four fixed checkpoints on reused development inputs.",
        "model": baseline["model"], "libraries": libraries, "arms": ARMS,
        "adapter": {"rank": 4, "A_std": .02, "B_initial": "exact_zero", "initialization_seed": 2026124800,
            "A_generator_device": "CPU", "dtype": "float32", "scale_alpha_over_rank": 1.,
            "only_trainable_names": ["lm_head.A", "lm_head.B"], "base_transformer_training": False,
            "base_lm_head_training": False, "backbone_eval_mode": True},
        "optimizer": {"name": "Adam", "learning_rate": .01, "betas": [.9,.999], "epsilon": 1e-8,
            "weight_decay": 0, "global_gradient_clip_norm": 1., "continuation_state": "fresh_empty_state_for_each_branch",
            "warm_momentum_inherited": False, "same_optimizer_config_all_branches": True,
            "raw_unbiased_gradient_not_claimed_for_clipping_or_Adam_update": True},
        "training": {"train_context_count": 32, "warmup_steps": 8, "continuation_steps_per_arm": 16,
            "warmup_arm": "conditional_nll", "continuation_arms": ARMS[1:], "total_optimizer_steps": 56,
            "contexts_per_step": 4, "paths_per_context_per_NDU_step": 2,
            "warmup_schedule_seed": 2026124801, "continuation_schedule_seed": 2026124802,
            "sampling": "uniform over 32 contexts with replacement, precomputed schedule",
            "warmup_schedule": warm, "continuation_schedule": continuation,
            "rollout_seed_base": 2026124900, "rollout_seed_formula": "base+step_index*8+context_group*2+replicate",
            "same_schedule_and_rollout_seeds_for_both_NDU_arms": True,
            "new_on_policy_rollouts_each_step": True, "no_update_until_all_eight_paths_fixed": True,
            "reward": "fraction of missing characters matching the train target only", "rho": 2.,
            "NLL": "mean of four negative complete-path log probabilities of canonical tokenizer.encode(target,add_special_tokens=False)+[151645]; no token-length normalization; not byte-marginal NLL",
            "self_normalized_loss": "sum_i ((exp(-rho*R_i)/sum_j exp(-rho*R_j)-1/8)/rho).detach * logq_i",
            "M_loss": "sum_i ((exp(-rho*R_i)-mean_j exp(-rho*R_j))/7).detach * logq_i",
            "M_coefficient_has_no_extra_n_or_rho_divisor": True,
            "M_target": "M(theta)=E_uniform_context,q_theta exp(-rho*R); same global optima as entropic CE, different gradient scale",
            "self_normalized_estimator": "finite-batch biased; consistent as independent context-group count grows; 4 independent groups, 2 conditional independent paths each",
            "M_estimator": "raw preclip score is unbiased for grad M by leave-one-out baseline under stated on-policy group law; optimizer trajectory is not an unbiased gradient and no convergence guarantee",
            "all_rewards_equal_policy": "record exact-zero score gradients; do not force updates, extend steps or choose checkpoints",
            "within_branch_adam_momentum_can_move_parameters_after_a_zero_gradient": True,
            "teacher_features": "32 canonical paths computed once with frozen incremental backbone; reused only for NLL adapter gradients",
            "sample_score_graph": "sample from detached realized adapter logits; once paths fixed recompute full legal log-softmax from same retained logits graph; no gradient through sample choices",
            "complete_path_logq_includes_terminal_EOS": True, "all_legal_normalizers_differentiable": True},
        "policy": {"temperature": 1., "top_k": None, "top_p": None, "support": "all admitted FSA-legal tokens",
            "eos_ids": [151643,151645], "max_new_tokens": "public mask byte length+1", "normalizer_dtype": "float64",
            "underflow_policy": "fail if any legal probability is numerically zero", "prompt": "unchanged v2 chat template enable_thinking=False",
            "manual_incremental_sampler": True, "generation_config_inheritance": "none; model.model forwards and explicit full legal softmax"},
        "evaluation": {"calls": 384, "calls_per_arm": 96, "packet_order": "packet index ascending then fixed arms",
            "seed_base": 2026124700, "same_seed_per_packet_across_arms": True, "target_content_included": False,
            "reused_previously_scored_cohort": True, "all_comparisons_are_development": True,
            "no_selection_of_checkpoint_or_parameters_from_results": True,
            "primary_metrics": ["raw mask validity", "missing-character accuracy", "exact-caption accuracy", "rho=2 empirical CE", "full compute ledger"]},
        "binding": {"full_tokenizer_admission_each_phase": True,
            "full_live_contract_checks": "after preprocessing; before/after each training branch; evaluation every 32 outputs; end phase",
            "every_output": "same admitted object identity, FSA replay, ordinary raw decode and terminal skip-special decode all equal",
            "tokenizer_mutations_in_source": False, "independent_original_token_byte_reconstruction_required": True},
        "publication": {"phase1_source_and_both_stage_protocols_frozen_before_training": True,
            "phase2_template_frozen_before_training": True,
            "phase2_materialized_source": "produced only after all four original checkpoints and manifest are externally retained at immutable commit; final binding/source externally frozen before eval",
            "not_claimed_phase2_materialized_source_predates_training": True,
            "publish_all_checkpoints_including_zero_updates_and_negative_results": True},
        "runtime": {"provider": "colab", "account": "sunfo", "accelerator": "T4", "timeout_seconds_per_phase": 600,
            "torch_cuda_version": "13.0", "torch_policy": "require installed version exactly; do not install Torch",
            "phases": ["train", "eval"], "two_distinct_allocations_and_setups": True,
            "failure_policy": "retain journal, partials, checkpoint placeholders, costs and first error; no hidden retry, arm reduction, checkpoint selection or hyperparameter revision"},
        "claim_scope": "A fixed neural output-head training experiment, no learned encoder, multimodal training, exact Qwen Doob law, global convergence or global output-portfolio optimality claim."}
    plan["physical_cost"] = {"phase1_sampled_generation_calls": 256, "phase1_teacher_forced_feature_paths": 32,
        "phase1_optimizer_updates": 56, "phase2_generation_calls": 384,
        "phase1_hard_sampled_output_token_bound": 4*sum(len(train["packets"][i]["damaged_text"])+1 for group in continuation for i in group),
        "phase2_hard_output_token_bound": 4*sum(len(r["damaged_text"])+1 for r in public["packets"]),
        "same_update_and_context_counts_not_compute_matching": True,
        "ledger": "separate sampled generation, teacher-feature backbone forwards/tokens, cached adapter forward/backward exposure, setup, hashes, IO, checkpoint/archive and release",
        "estimated_actor_seconds_per_phase": [300,500], "hard_limit_is_not_a_duration_guarantee": True,
        "estimate_basis": "v3 actual 288 generation wall 129.241390204s and repeated preparation 151.134595057s; v4 removes per-call full binding serialization, but adds adapter/autograd costs",
        "unknown_interrupted_physical_effects_never_zero": True}
    modules = {"mask_fsa": original/"mask_fsa.py", "tokenizer_admission": previous/"tokenizer_admission.py",
        "adapter": previous/"adapter.py", **{name: root/(name+".py") for name in
        ("objectives", "policy", "tensor_checks", "cloud_support")}}
    return plan, train, public, training_labels, modules


def source_for(phase, plan, inputs, labels, modules, runtime, identities):
    source = "import hashlib,json,sys,types\n"
    for name, path in modules.items():
        code = path.read_text()
        source += (f"_code={code!r}\nassert hashlib.sha256(_code.encode()).hexdigest()=={sha(code.encode())!r}\n"
                   f"_module=types.ModuleType({name!r})\nsys.modules[{name!r}]=_module\n"
                   f"exec(compile(_code,{(name+'.py')!r},'exec'),_module.__dict__)\n")
    source += f"PHASE={phase!r}\nPLAN=json.loads({json.dumps(plan,sort_keys=True)!r})\n"
    source += f"INPUTS=json.loads({json.dumps(inputs,sort_keys=True)!r})\n"
    source += f"TRAIN_LABELS=json.loads({json.dumps(labels,sort_keys=True)!r})\n"
    source += f"MODULE_IDENTITIES=json.loads({json.dumps(identities,sort_keys=True)!r})\n"
    source += "CHECKPOINT_BINDING = None  # PHASE2_BINDING_SENTINEL\n"
    source += f"_runtime={runtime!r}\nassert hashlib.sha256(_runtime.encode()).hexdigest()=={sha(runtime.encode())!r}\n"
    source += "exec(compile(_runtime,'neural_adapter_runtime.py','exec'))\n"
    ast.parse(source)
    assert len(source.encode()) <= 262144
    return source


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    plan, train, public, labels, modules = build(root)
    args.output.mkdir(parents=True, exist_ok=False)
    for name,value in (("PLAN.json",plan),("TRAIN_INPUTS.json",train),("EVAL_INPUTS.json",public),("TRAIN_LABELS.json",labels)):
        (args.output/name).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
    identities = {name: {"bytes": len(path.read_bytes()), "sha256": sha(path.read_bytes())}
                  for name,path in modules.items()}
    runtime = (root/"cloud_runtime.py").read_text()
    identities["cloud_runtime"] = {"bytes": len(runtime.encode()), "sha256": sha(runtime.encode())}
    (args.output/"train_task.py").write_text(source_for("train",plan,train,labels,modules,runtime,identities))
    (args.output/"eval_task.template.py").write_text(source_for("eval",plan,public,{},modules,runtime,identities))
    files = {p.name: {"bytes": p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(args.output.iterdir())}
    receipt = {"schema":"hepta.ndu.neural-adapter-two-stage-source-freeze.v4", "files":files,"modules":identities,
        "public_checkpoint_model_calls":0,"only_train_targets_read":True,"all_protocols_pre_training":True,
        "eval_source_is_unbound_template":True,"four_checkpoint_final_binding_not_yet_available":True}
    (args.output/"BUNDLE_MANIFEST.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps(receipt,sort_keys=True))


if __name__ == "__main__":
    main()
