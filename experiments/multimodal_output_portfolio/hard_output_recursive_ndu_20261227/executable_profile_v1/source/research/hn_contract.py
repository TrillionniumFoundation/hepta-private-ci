"""One predeclared actual-hard N2 credit-chain and two-direction qualification."""
from pathlib import Path

PROFILE = 'ndu.actor72.hard-native-credit.fixed-two-fd.v1'
WORKSPACE = Path('/home/qian-qi/work/ndu-actor72-hard-native-credit-29c21622-20261226-v1')
OUTPUT_NAME = 'first_hard_ndu_q1'
ROLE = 'qualify_hard_ndu'
RESOURCES = {
    'work_seconds': 120, 'child_wait_seconds': 150, 'normal_seconds': 240,
    'address_space_bytes': 2 << 30, 'cpu_soft_seconds': 126, 'cpu_hard_seconds': 127,
    'raw_cap_bytes': 128 << 20, 'science_archive_cap_bytes': 256 << 20,
    'outer_archive_cap_bytes': 512 << 20, 'minimum_free_disk_bytes': 1 << 30,
    'normal_cpu_percent': 100, 'nice': 15, 'new_worker_sessions': 1,
    'max_scientific_evaluations': 5, 'automatic_retry': False,
}
FD = {'step': 2.0 ** -12, 'absolute_tolerance': 2.0 ** -24,
      'relative_tolerance': 2.0 ** -16, 'minimum_absolute_analytic_signal': 2.0 ** -24,
      'rule': 'abs(fd-dot) <= atol + rtol*max(abs(fd),abs(dot))',
      'directions': ['D0_emit_bias', 'D1_remaining_plus_bounded_mass'],
      'endpoint_order': ['D0_plus', 'D0_minus', 'D1_plus', 'D1_minus']}
TRACE_COUNTS = {'hard_ndu_actor': 25, 'hard_ndu_action_ce': 25,
                'hard_ndu_context_ce': 5, 'hard_ndu_floor_pullback': 5,
                'hard_ndu_merge_parameter_bars': 1,
                'prepare_fixed_directions': 1, 'same_owner_static': 1,
                'actor_endpoint_owner': 4, 'fixed_direction_comparison': 2}
PAIRED_COUNTS = dict(TRACE_COUNTS, hard_ndu_c0=50, hard_ndu_c0_reverse=10,
                     native_worker_start=1, native_numeric=122,
                     native_c0_scalar=100, native_c0_reverse=20)
UNPAIRED_COUNTS = {'source_admission': 1, 'hard_ndu_evaluation_binding': 5,
                   'evaluate_hard_ndu': 5, 'native_worker_terminal': 1,
                   'hard_ndu_fixed_study': 1}
EXPECTED_CAPTURES = 2 * sum(PAIRED_COUNTS.values()) + sum(UNPAIRED_COUNTS.values())
EXPECTED_EVENTS = 2
EXPECTED_FRAMES = EXPECTED_CAPTURES + EXPECTED_EVENTS
NATIVE = {
    'path': '/home/qian-qi/work/ndu-walsh-native-ndu-real-tree-29c21622-20261226-v2/first_qualification_q1/ndu-finite-law-numeric',
    'bytes': 593656,
    'sha256': '45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972',
    'profile': 'ndu.native-c0.numeric.v1',
    'base_native_commit': 'b066437990dae3b4950ac2711bcf3f7ac8f54d08',
    'build_source_manifest_sha256': '59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551',
}
CLAIMS = {'same_physical_owner_and_hard_cache': True, 'actor_parameter_words': 72,
          'new_linearize_scalars': 100, 'new_native_vjp_scalars': 20,
          'new_cubic_solves': 100, 'new_recursive_primal_evaluations': 5,
          'analytic_reverse_evaluations': 1, 'fixed_central_FD_directions': 2,
          'same_owner_static_context_evaluations': 1,
          'new_generation': 0, 'new_encoder': 0, 'new_physics': 0, 'new_head': 0,
          'new_codec': 0, 'new_target_reads': 0, 'new_hard_scoring': 0,
          'new_native_compile': 0, 'parameter_updates': 0, 'automatic_adoption': False,
          'full_72_coordinate_FD_qualification': False, 'machine_outward_proof': False,
          'continuous_four_modality_allocation_implemented': False,
          'population_or_holdout_gain_claimed': False}
