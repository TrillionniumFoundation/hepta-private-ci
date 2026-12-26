"""Exactly six existing direct solves; no new objective, training or inference."""
import json
import time
import numpy as np
import matched_core as core
from io_utils import dump, save_array
from science import full_state_identity_gate
import checkpoint_reader


def run(prepared, inputs, pgd_results, output, contract, activity, persist):
    records = []
    for pin, state, W, stats, radius in prepared:
        case = pin['case']
        for domain, rows in [('full', tuple(range(10))), ('row', (pin['diagnosed_row'],))]:
            name = domain+'_direct_recompute'
            activity['phase'] = 'direct:'+case+':'+domain
            activity['direct_solves_started'] += 1
            persist()
            D, fit = core.direct_solve(stats, rows, radius['radius'])
            activity['direct_solves_completed'] += 1
            persist()
            c = time.process_time()
            w = time.perf_counter()
            with np.load(inputs/case/(domain+'_direct.npz'), allow_pickle=False) as old:
                old_weight = old['classifier_weight'].copy()
            assert (core.fq(radius['radius'])*(1-core.NORM_TOL))**2 <= core.norm2(D) <= core.fq(radius['radius'])**2
            objective = core.objective_exact(stats,D,rows)
            lower = core.exact_dual_lower_bound(stats,D,rows,fit['mu'],radius['radius'])
            assert objective >= lower
            edited, serialization = core.serialize_candidate(W,D,rows,radius)
            stored = core.objective_rational(stats,core.effective_delta_exact(W,edited,rows),rows)
            physical = core.exact_dual_lower_bound_radius2(stats,D,rows,fit['mu'],radius['physical_cap2_exact'])
            assert stored >= physical
            full_state, gate = full_state_identity_gate(state,edited,old_weight)
            assert checkpoint_reader.identity(state) == pin['source_tensor_identity']
            same_pgd = True
            with np.load(pgd_results/case/(domain+'_NumPy_PGD_full_state.npz'),allow_pickle=False) as reference:
                assert set(reference.files) == set(full_state)
                for key in full_state:
                    same_pgd = bool(same_pgd and full_state[key].tobytes() == reference[key].tobytes())
            allowed = bool(gate['all_four_tensor_bytes_equal_to_same_domain_direct'] and same_pgd)
            verification = {'CPU_seconds':time.process_time()-c,'wall_seconds':time.perf_counter()-w}
            c = time.process_time()
            w = time.perf_counter()
            artifact = output/case/(name+'.npz')
            artifact_sha = save_array(artifact,continuous_delta=D,classifier_weight=edited)
            full_artifact = output/case/(name+'_full_state.npz')
            full_sha = save_array(full_artifact,**full_state)
            with np.load(full_artifact,allow_pickle=False) as loaded:
                assert all(loaded[k].tobytes() == full_state[k].tobytes() for k in full_state)
            save_cost = {'CPU_seconds':time.process_time()-c,'wall_seconds':time.perf_counter()-w}
            record = {'case':case,'domain':domain,'rows':list(rows),'fit':fit,
                      'continuous_J_exact':objective,'continuous_LB_exact':lower,
                      'continuous_gap_exact':objective-lower,'stored_F32_J_exact':stored,
                      'physical_cap_LB_exact':physical,'stored_physical_gap_exact':stored-physical,
                      'serialization':serialization,'full_tensor_byte_gate':gate,
                      'same_all_four_tensor_bytes_as_new_PGD':same_pgd,
                      'quality_cache_reuse_allowed':allowed,
                      'quality':'retained-v2 F32 prediction audit identical' if allowed else 'unknown',
                      'quality_source_SHA256':contract['prior_PGD_result_SHA256']['CACHED_QUALITY.json'] if allowed else None,
                      'new_prediction_or_test_array_reads':0,'new_model_calls':0,
                      'original_choice_retained':pin['direct_candidates'][domain+'_direct']['choice'] if allowed else None,
                      'artifact':artifact.name,'artifact_SHA256':artifact_sha,
                      'full_state_artifact':full_artifact.name,'full_state_artifact_SHA256':full_sha,
                      'verification':verification,'save_reload':save_cost}
            dump(output/case/(name+'.json'),record)
            records.append(record)
    assert activity['direct_solves_completed'] == activity['direct_solves_started'] == 6
    return {'completed':True,'records':records,
            'same_hardware_solver_CPU_seconds':sum(x['fit']['CPU_seconds'] for x in records),
            'same_hardware_solver_wall_seconds':sum(x['fit']['wall_seconds'] for x in records),
            'verification_CPU_seconds':sum(x['verification']['CPU_seconds'] for x in records),
            'save_reload_CPU_seconds':sum(x['save_reload']['CPU_seconds'] for x in records),
            'actual_direct_solves':6,'new_training_updates':0,'new_model_calls':0,
            'new_validation_or_test_array_reads':0,'planned_finite_menu_unchanged':True,
            'post_PGD_cost_revision':True,'same_hardware_as_PGD':True}
