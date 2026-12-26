"""Create the explicit V3 source/config/protocol proposal, without cloud calls."""
from pathlib import Path
import ast
import base64
import copy
import hashlib
import json

ROOT = Path(__file__).resolve().parent
V2 = ROOT.parent / 'wsp_public_ml_v72/icl_v2_preparation'
KEY = 'wsp601614-icl-capital-sparse-ablation-20261220-v3'


def enc(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(name, raw):
    path = ROOT / name
    if path.exists():
        assert path.read_bytes() == raw, ('frozen_proposal_collision', name)
    else:
        with path.open('xb') as stream:
            stream.write(raw)


def main():
    old_source = (V2 / 'CLOUD_PROGRAM.py').read_text()
    old_tree = ast.parse(old_source)
    old_config_node = next(n for n in old_tree.body if isinstance(n, ast.Assign)
                           and any(isinstance(x, ast.Name) and x.id == 'CONFIG' for x in n.targets))
    config = copy.deepcopy(ast.literal_eval(old_config_node.value))
    config['key'] = KEY
    sources = {name: (ROOT / 'source' / name).read_text() for name in
               ('public_support.py', 'icl_replay_base.py', 'sparse_support.py', 'icl_replay_worker.py')}
    for name, source in sources.items():
        ast.parse(source, filename=name)
    pins = {name: pin(source.encode()) for name, source in sources.items()}
    config['worker_sources'] = pins
    artifacts = [
        'CLOUD_PROCESS.json', 'CLOUD_STDOUT.bin', 'CLOUD_STDERR.bin',
        'RESULT.json', 'FAILURE.json', 'COSTS.json', 'PROTOCOL.json', 'RUNTIME.json',
        'INSTALL.json', 'PIP_REPORT.json', 'PIP_STDOUT.bin', 'PIP_STDERR.bin',
        'DOWNLOADS.jsonl', 'SOURCE_EVIDENCE.zip', 'MODULES_BEFORE.json', 'MODULES_AFTER.json',
        'MODEL_BEFORE.json', 'MODEL_STATES.jsonl', 'MODEL_FINAL.json',
        'EDIT.jsonl', 'EDIT_SLICES.bin', 'DECODE_LENGTH.json', 'WIKITEXT.jsonl',
        'GENERATIONS_00.jsonl', 'GENERATIONS_01.jsonl', 'GENERATIONS_02.jsonl', 'GENERATIONS_03.jsonl',
        'FORWARDS.jsonl', 'RESTORATION.json', 'TRAINING.jsonl', 'TRAINING_STATE.bin', 'OUTPUT_INDEX.json']
    assert len(artifacts) == len(set(artifacts)) == 32
    config['artifacts'] = artifacts
    protocol = copy.deepcopy(config['protocol'])
    protocol.update({
        'schema': 'same-support-eight-subset-one-fixed-gradient-v1',
        'scientific_key': KEY, 'preparation_status': 'FROZEN_SOURCE_PROPOSAL_NO_TARGET_EXECUTION',
        'artifacts': artifacts, 'worker_sources': pins,
        'requested_resource_profile': 'public-ml-600s-work1g-art32m-v1',
        'requested_resource_contract_sha256': 'ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc',
        'same_support_definition': {
            'layer': 14, 'unit': 4234, 'tensor_order': ['gate_proj', 'up_proj', 'down_proj'],
            'coordinate_count_each': 896, 'maximum_coordinate_support': 2688,
            'gradient_leaf_tensors': 3, 'gradient_leaf_coordinates': 2688,
            'base_model_parameter_requires_grad': False,
            'gradient_parameterization': 'replace exact selected coordinates with three FP32 leaf vectors via out-of-place index_copy; torch.func.functional_call',
            'optimization_starts_at': 'original FP32 slice values, not the full author patch',
            'evaluation': 'copy trained vector values into original model support; same architecture and parameter count',
            'outside_support_proof': 'full per-tensor hashes; restore only allowed selected words in read-only copies and compare whole hashes; inactive subset tensors must match fully',
            'per_arm_restore': 'copy saved original words, then full hash plus 114 raw/token generation rechecks',
        },
        'schedule': {
            'arms': [f'subset_{mask:03b}' for mask in range(8)] + ['adam32_lr001'],
            'subset_bits_order': 'gate,up,down; lexicographic 000 through 111',
            'evaluation_rows_each_format_each_arm': 114,
            'zero_shot_formats': ['train', 'qa', 'arrow', 'word_answer'],
            'restore_generation_rows_each_arm': 114,
            'restore_generation_format': 'train',
            'no_new_16shot_generation': True,
            'no_train_or_dev_generation': True,
            'no_arm_or_format_selection': True,
            'PPL_arms_only': ['subset_000', 'subset_111', 'adam32_lr001'],
        },
        'training': {
            'optimizer': 'torch.optim.Adam', 'steps': 32, 'lr': 0.01,
            'betas': [0.9, 0.999], 'eps': 1e-8, 'weight_decay': 0,
            'amsgrad': False, 'foreach': False, 'maximize': False,
            'capturable': False, 'differentiable': False, 'fused': False,
            'decoupled_weight_decay': False, 'clip_global_l2_norm': 1.0,
            'clip_norm_type': 2.0, 'clip_error_if_nonfinite': True,
            'trainable_scalar_coordinates': 2688, 'batch_size': 16, 'training_examples_presented': 512,
            'data': 'the exact frozen train16 in original order, each canonical first answer',
            'prompt_template': 'Input: {x}\nOutput:', 'target_string': 'one leading ASCII space + canonical first answer',
            'tokenization': 'tokenize full prompt+target with add_special_tokens=False; prefix token IDs must equal separately tokenized prompt exactly',
            'objective': 'native causal-LM shifted token mean cross-entropy, prompt and right-padding labels=-100; answer tokens only',
            'mean_weighting': 'mean over all supervised answer tokens in the 16-row batch, not equal per-example weighting',
            'extra_EOS_or_newline_target': False,
            'model_mode': 'eval, dropout disabled; grad enabled only for functional training forwards/backward',
            'use_cache': False, 'dtype': 'torch.float32', 'seed': 0,
            'scheduler_or_early_stopping': False, 'hyperparameter_candidates': 1,
            'dev_or_test_for_training_or_selection': False,
            'gradient_norm_and_delta_norm_matching_to_author_patch': False,
            'functional_original_and_final_commit_logits_and_loss_bitwise_checks': True,
            'saved_each_step': ['parameter_before', 'gradient_before_clip', 'gradient_used',
                                'parameter_after', 'Adam_first_moment', 'Adam_second_moment'],
        },
        'counts': {
            'arms': 9, 'generation_sequences': 5130, 'generate_batches': 180,
            'generation_root_forward_upper_bound': 1440, 'ppl_root_forwards': 72,
            'teacher_root_forwards': 36, 'target_root_forward_upper_bound': 1548,
            'target_backward_calls': 32, 'target_optimizer_steps': 32,
            'toy_CPU_model_forwards': 3, 'toy_CPU_backward_calls': 2, 'toy_optimizer_steps': 0,
            'all_model_forward_upper_bound_including_toy': 1551,
            'all_backward_upper_bound_including_toy': 34,
            'teacher_forward_decomposition': {'actual_original_baseline': 1, 'functional_initial': 1,
                                             'fixed_training': 32, 'functional_final': 1, 'committed_final': 1},
            'root_forward_sequence_rows_upper_bound': 41688,
            'input_token_slots_upper_bound': 437958,
            'attention_mask_slots_upper_bound': 2807064,
            'attention_mask_slots_scope': 'passed masks only; PPL does not pass a mask; not attention FLOPs or total attention work',
            'successful_full_parameter_hash_passes': 20, 'full_parameter_hash_passes_absolute_bound': 22,
            'parameters_hashed_per_full_pass': 494032768,
            'successful_full_parameter_hash_raw_bytes': 20 * 494032768 * 4,
            'additional_allowed_tensor_restored_copy_hashes': 15,
            'additional_allowed_tensor_restored_copy_hash_bytes': 15 * 896 * 4864 * 4,
            'functional_weight_materializations': 34,
            'functional_dense_weight_copy_bytes': 34 * 3 * 896 * 4864 * 4,
            'training_optimizer_moment_coordinates': 2 * 2688,
            'training_gradient_support_coordinates': 2688,
            'actual_dense_activation_backward_and_temporary_full_gradient_costs_are_not_2688_only': True,
            'additional_training_tokenizer_calls': 32,
            'successful_training_state_bytes': 32 * 6 * 3 * 896 * 4,
            'successful_edit_slice_bytes': 20 * 3 * 896 * 4,
            'source_runtime_identity_hashing_and_evidence_writes_are_additional_costs': True,
        },
        'comparison_scope': {
            'author_results_and_all_114_evaluation_rows_already_exposed': True,
            'original_author_support_and_patch_preselected_by_historical_search': True,
            'historical_author_44_pass_search_not_replayed': True,
            'total_discovery_cost_matched': False,
            'one_fixed_traditional_training_recipe_not_best_possible_training': True,
            'per_arm_quality_and_all_failures_reported': True,
            'all_arms_restored_even_if_quality_improves': True,
            'no_Hepta_trading_return_or_automatic_circuit_understanding_claim': True,
            'fixed_subset_interactions_are_descriptive_exposed_sample_finite_differences': True,
            'quality_improvement_is_not_execution_success_condition': True,
        },
        'secondary_scoring': {
            'primary': 'unchanged exact pinned author normalize/is_correct',
            'first_line_exact': 'author normalization, equality with any accepted alias, no prefix acceptance',
            'whole_generation_exact': 'same Unicode/case/end-punctuation/quote normalization, without first-line truncation; preserve internal whitespace/newlines',
            'status': 'predeclared descriptive secondary output audit, no selection or primary replacement',
            'eight_subset_interactions': 'integer Mobius finite differences of paired correctness, denominator114; computed from saved rows, no extra model calls',
        },
        'zero_operations': {'new_editor_calls': 0, 'new_patch_search': 0,
                            'hyperparameter_search': 0, 'dev_selection': 0,
                            'automatic_scientific_retries': 0},
    })
    protocol['bounds'].update({
        'artifacts_max': 32, 'artifact_bytes_max': 4 * 1024**2,
        'worker_evidence_bytes_max': 24 * 1024**2, 'collection_bytes_max': 32 * 1024**2,
        'provider_cloud_wall_seconds': 600, 'worker_new_work_wall': 530,
        'worker_restoration_wall_limit': 580, 'outer_worker_deadline': 585, 'outer_interrupt_grace': 5,
        'gpu_peak_allocated_observed_max_bytes': 10 * 1024**3,
        'gpu_peak_reserved_observed_max_bytes': 12 * 1024**3,
        'host_peak_rss_observed_max_bytes': 12 * 1024**3,
        'memory_enforcement': 'cooperative before/after operations and terminal acceptance, not cgroup or instantaneous OOM prevention; restoration attempted before terminal memory rejection',
        'new_cloud_resource_profile_or_budget_extension': False,
        'source_bytes_max': 262144,
        'generation_shards': 4, 'generation_shard_max_bytes': 4 * 1024**2,
        'full_manifest_jsonl_max_line_bytes': 131072,
        'original_model_download_attempts_max': 1,
        'public_resource_GET_attempts_max': len(config['public_objects']),
        'public_resource_GET_completed_bytes_if_all_complete': sum(x['bytes'] for x in config['public_objects']),
        'public_resource_bytes_exclude': 'PyPI wheels, controller traffic and provider internal transport; these are not falsely claimed as measured',
        'dependency_install_attempts': 1, 'pip_wall_seconds': 100,
    })
    protocol['decoding'].update({'batch_size': 32, 'padded_prompt_tokens_max': 64,
        'max_new_tokens_required': 8,
        'length_function_reused_from_V2': 'frozen original canonical answer lengths, not a new dev parameter choice'})
    protocol['environment'].update({'observed_V2_torch_required': '2.14.1+cu130',
        'observed_V2_cuda_required': '13.0', 'observed_V2_numpy_required': '2.4.6',
        'different_numerical_runtime_policy': 'record failure and stop; no compatibility retraining/fallback'})
    protocol['wikitext']['conditions'] = ['subset_000', 'subset_111', 'adam32_lr001']
    config['protocol'] = protocol
    put('CONFIG_FROZEN.json', enc(config))
    put('PROTOCOL_FROZEN.json', enc(protocol))
    # Reuse the original outer supervisor and collection behavior verbatim;
    # only CONFIG and SOURCES assignments are replaced by the new frozen proposal.
    lines = old_source.splitlines(keepends=True)
    replacements = {}
    for node in old_tree.body:
        if isinstance(node, ast.Assign):
            names = [x.id for x in node.targets if isinstance(x, ast.Name)]
            if 'CONFIG' in names:
                replacements[node.lineno - 1] = (node.end_lineno, 'CONFIG = ' + repr(config) + '\n')
            if 'SOURCES' in names:
                replacements[node.lineno - 1] = (node.end_lineno, 'SOURCES = ' + repr(sources) + '\n')
    assert len(replacements) == 2
    cloud, i = [], 0
    while i < len(lines):
        if i in replacements:
            end, replacement = replacements[i]
            cloud.append(replacement)
            i = end
        else:
            cloud.append(lines[i])
            i += 1
    cloud = ''.join(cloud).encode()
    ast.parse(cloud)
    assert len(cloud) <= 262144
    put('CLOUD_PROGRAM.py', cloud)
    print(json.dumps({'key': KEY, 'cloud': pin(cloud), 'protocol': pin(enc(protocol)),
                      'sources': pins, 'target_execution': False, 'remote_calls': 0}, indent=2))


if __name__ == '__main__':
    main()
