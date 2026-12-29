"""Stage A: ten saved R partials -> one W proposal -> eight cached projections."""
import sw_contract as R
from sw_sources import canonical


def run(binding, baseline, *, source_sha, capture, emit):
    import gc_contract as C
    from sw_cached import originals, project_pair
    from sw_proposal import propose
    from sw_environment import cached_environment
    import fresh_tensor_words
    spec = binding['stage_input']; point = baseline['point']
    capture.set_phase('cached_environment_before')
    torch, np, before = cached_environment(binding['provider_root'], spec['preparation'],
        retain=capture.snapshot, check=capture.gate)
    capture.set_phase('original_f_caches')
    caches, old_W = originals(point, retain=capture.snapshot, check=capture.gate)
    capture.set_phase('shared_w_proposal')
    proposed = propose(point, spec['replays'], old_W, retain=capture.snapshot, check=capture.gate)
    summary = {k: v for k, v in proposed['value'].items() if k != 'trial_W_f32le'}
    weight_file = emit('candidate/TRIAL_W.f32le', proposed['value']['trial_W_f32le'])
    emit('candidate/PROPOSAL.json', canonical(summary))
    files = []; calls = ()
    if summary['status'] == 'CANDIDATE':
        capture.set_phase('new_cached_projection')
        tickets, calls = project_pair(point, caches, proposed, source_sha=source_sha,
            run_identity=capture.store.run_identity, retain=capture.snapshot,
            check=capture.gate, torch=torch, np=np, tensor_words_module=fresh_tensor_words)
        for i, ticket in enumerate(tickets):
            files.append(emit('candidate/ROW%d.CACHED_VALUE.json' % i, canonical(ticket['value'])))
    capture.set_phase('cached_environment_after')
    cached_environment(binding['provider_root'], spec['preparation'], retain=capture.snapshot,
                        check=capture.gate, before=before)
    value = {'schema': R.PROFILE, 'stage': 'project', 'passed': True,
        'source_manifest_sha256': source_sha, 'run_identity': capture.store.run_identity,
        'status': summary['status'], 'point_run_identity': point['run_identity'],
        'baseline': baseline['origin'], 'proposal': summary,
        'proposal_receipt': proposed['receipt'], 'trial_W_file': weight_file,
        'ticket_files': tuple(files), 'original_R_partials_consumed': 10,
        'shared_global_columns': 5, 'additional_context_average': False,
        'new_linear_calls': len(calls) // 2, 'new_pool_calls': len(calls) // 2,
        'new_foundation_calls': 0, 'new_autograd_calls': 0, 'full_NDU_trial_calls_here': 0,
        'only_existing_final_projection_W_proposed': True,
        'old_provider_F_profile_or_new_full_encoder_execution_claimed': False,
        'hard_improvement_or_global_optimum_claimed': False,
        'outer_normal_and_complete_archive_admission_here': False}
    C.keep(capture.snapshot, 'sw.project.complete_return', value)
    return value
