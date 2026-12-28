"""Additional obligations for the original complete consumers, never a subset runner.

Call these functions from the existing immutable-source consumer admission and
compiled-inventory stages. Keep its original three Agentd profiles, whole Worker,
Eval parent protocols, all supporting packages, Bellman, CLI/ELFs and end checks.
This module does not execute commands, select a shorter suite, or admit a source
from a previous head's result.
"""
import re
import tomllib
from pathlib import Path

AGENTD = 'codex-hepta-agentd'
WORKER = 'codex-hepta-infer-worker-host'
EVAL = 'codex-hepta-intelligence-eval'
BELLMAN = 'codex-hepta-bellman-operator'
BINARY = AGENTD + '::native_retrieval_terminal_capture_durable'
PARENT = (BINARY, 'same_domain_candidate_loop::same_query_memory_choices_reach_physical_learning_actual_evaluation_and_cold_selected_rank')
CHILD = (BINARY, 'same_domain_candidate_loop::cold_child_reopens_admitted_host_and_revalidates_original_selection')
OBJECTIVE_PHYSICAL = (BINARY, 'objective_product_path::published_objective_memory_kg_ndu_context_output_and_learning_reach_next_candidate')
ORIGINAL_PHYSICAL = (
    (BINARY, 'retrieval_v2_uses_real_started_owner_and_cold_query_without_replaying_v1'),
    (BINARY, 'candidate_loop::actual_retrieval_output_to_acknowledged_learning_and_next_candidate_without_replay'),
    (BINARY, 'evaluated_candidate_loop::publicly_evaluated_ranker_reaches_context_output_learning_and_next_candidate'),
)
AGENTD_UNIT = tuple((AGENTD, 'cognitive_ranker::evaluation::tests::' + name) for name in (
    'frozen_context_binds_query_decision_order_and_exact_memory_revision_content',
    'frozen_context_rejects_false_content_duplicate_actions_and_duplicate_decisions',
    'complete_holdout_grammar_requires_one_reserved_abstain_and_all_memory_actions',
    'exact_payload_ranks_memory_without_fabricating_an_abstain_cell_or_observation',
    'a_missing_memory_cell_rejects_instead_of_turning_it_into_reserved_abstain',
))
EVAL_CASES = tuple((EVAL, prefix + name) for prefix, names in (
    ('self_evolution_clock::tests::', (
        'one_sample_preserves_sub_millisecond_owner_boundaries',
        'large_host_time_is_checked_without_wrapping',
        'pre_epoch_sample_is_rejected')),
    ('fenced_holdout_file::tests::', (
        'readonly_inspection_replays_original_writer_bytes_and_preserves_exclusive_recovery',
        'readonly_inspection_rejects_bad_or_unacknowledged_history_without_rewrite_or_lock_leak')),
) for name in names)
PROFILE_NAMES = ('production', 'read-only', 'qualification')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_ids(values):
    require(type(values) is list and all(type(row) is list and len(row) == 2
            and all(type(value) is str and value for value in row) for row in values),
            'compiled/selected identities must be exact binary-and-case pairs')
    result = [tuple(row) for row in values]
    require(len(result) == len(set(result)), 'duplicate compiled/selected identities')
    return set(result)


def admit_agentd_plan(plan):
    require(plan.get('schema') == 'codex.hia.agentd-offline-plan.v1'
            and set(plan.get('profiles', {})) == set(PROFILE_NAMES),
            'the original full three-profile plan is required')
    required = {PARENT, OBJECTIVE_PHYSICAL, *ORIGINAL_PHYSICAL, *AGENTD_UNIT}
    selected = {}
    for profile in PROFILE_NAMES:
        row = plan['profiles'][profile]
        require(row.get('profile') == profile and row.get('package') == AGENTD,
                'Agentd profile identity differs')
        compiled = exact_ids(row['compiled_test_ids'])
        selected[profile] = exact_ids(row['selected_test_ids'])
        require({PARENT, CHILD, OBJECTIVE_PHYSICAL, *ORIGINAL_PHYSICAL, *AGENTD_UNIT} <= compiled,
                'new or original exact Agentd identity is missing from actual compiled inventory')
        require(CHILD not in selected[profile], 'cold child cannot run as a standalone test')
        require(row.get('same_domain_child_parent_ids') == [list(CHILD), list(PARENT)],
                'cold child protocol is not bound to its exact physical parent')
    require(required <= selected['production'],
            'new and original physical/codec cases must run in the original production profile')
    offline = exact_ids(plan['offline_test_ids'])
    require(set.union(*selected.values()) == offline
            and sum(map(len, selected.values())) == len(offline),
            'full Agentd dynamic union was reduced or duplicated')
    require(CHILD in exact_ids(plan['excluded_test_ids'])
            and plan.get('same_domain_child_parent_ids') == [list(CHILD), list(PARENT)],
            'original delegated-child accounting was not extended exactly')
    return {'required_production_ids': sorted(map(list, required)),
            'new_child_parent_ids': [list(CHILD), list(PARENT)],
            'actual_profile_count': len(selected), 'full_offline_test_count': len(offline),
            'parent_still_requires_actual_same_elf_child_protocol': True,
            'behavior_qualified': False}


def admit_eval_selection(selection):
    require(selection.get('package') == EVAL, 'original full Eval selection is required')
    compiled = exact_ids(selection['compiled_test_ids'])
    selected = exact_ids(selection['selected_test_ids'])
    require(set(EVAL_CASES) <= compiled and set(EVAL_CASES) <= selected,
            'new clock/CAS cases missing from original full Eval scope')
    return {'required_default_eval_ids': list(map(list, EVAL_CASES)),
            'original_parent_protocols_must_still_be_admitted': True,
            'new_hia_native_feature_added_to_eval': False, 'behavior_qualified': False}


def admit_feature_manifest(source):
    source = Path(source)
    result = {}
    for package, relative in ((AGENTD, 'hepta-agentd'), (WORKER, 'hepta-infer-worker-host'),
                              (EVAL, 'hepta-intelligence-eval'), (BELLMAN, 'hepta-bellman-operator')):
        manifest = tomllib.loads((source / 'codex-rs' / relative / 'Cargo.toml').read_text())
        require(manifest['package']['name'] == package, 'package manifest identity changed')
        present = 'hia-native' in manifest.get('features', {})
        require(present is (package != EVAL), 'native feature scope changed and requires review')
        result[package] = {'native_feature_exists': present,
                           'required_modes': ['default', 'native'] if present else ['default']}
    return result


def admit_frozen_source_binding(preparation, native, source_binding):
    """Only compare actual final preparation values; no draft or old-head fallback."""
    require(preparation.get('passed') is True and native.get('passed') is True,
            'actual final source preparation and native build must pass')
    for key in ('source_commit', 'source_tree'):
        value = source_binding.get(key)
        require(type(value) is str and re.fullmatch('[0-9a-f]{40}', value)
                and preparation.get(key) == native.get(key) == value,
                'new whole consumers are not bound to the same final source')
    require(source_binding.get('whole_history_backup_claimed') is False
            and source_binding.get('prior_head_behavior_transferred') is False,
            'source-only composition cannot inherit earlier qualification')
    return {'source_commit': source_binding['source_commit'],
            'source_tree': source_binding['source_tree'],
            'new_source_requires_original_complete_consumers': True}
