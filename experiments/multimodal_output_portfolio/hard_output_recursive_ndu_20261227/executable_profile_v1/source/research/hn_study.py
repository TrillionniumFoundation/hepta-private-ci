"""Fixed saved-hard NDU primal, reverse, static comparator and two central FDs."""
from fractions import Fraction
import math
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_objective_adaptive_actor_native as objective
import natural400_terminal as terminal
import ndu_weighted_driver as driver
from natural400_common import owned
from actor72_hard_cache import ACTOR_SHAPES, ACTIVE, actor_values, bind_actor_owner
from actor72_support import Trace, array, digest, same_words
from native_c0_client import NativeClient
from native_weighted_adapter import NativeWeightedAdapter
from hard_ndu_actor import evaluate_hard_ndu
from hn_contract import FD, NATIVE, PROFILE, CLAIMS


def fixed_directions(nodes):
    directions = [{k: np.zeros(s, dtype='<f8') for k,s in ACTOR_SHAPES.items()} for _ in range(2)]
    directions[0]['actor_b'][:] = (1., -.5, -.5)
    directions[1]['actor_w'][14, :] = (1., -.5, -.5)
    directions[1]['actor_mass'][:] = (1./64, -1./128, -1./128)
    coefficients = {}
    for path in ACTIVE:
        f = array(nodes[path]['actor_features'], (2,15), 'Fixed actor feature words')
        u = array(nodes[path]['mass'], (2,8), 'Fixed learned8 words', bound=1 + 2.**-24)
        wanted = core.remaining(len(path)) / core.CAP
        if not np.array_equal(f[:,14], np.full(2,wanted,dtype='<f8')):
            raise ValueError('The second fixed direction uses the actual remaining-clock feature')
        c = owned(f[:,14] + u.sum(axis=1)/64)
        if np.any(c <= 0):
            raise ValueError('Non-gauge, nonzero visible logit contrast required')
        coefficients[path] = c
    return {'directions':tuple({k:owned(v) for k,v in d.items()} for d in directions),
            'D1_actual_effective_coefficients':coefficients,
            'selection_uses_no_target_or_new_objective':True,
            'positive_logit_contrast_does_not_prove_nonzero_objective_derivative':True,
            'contract':dict(FD)}


def endpoint_owner(old, values):
    """One exact existing factory; only the three declared actor blocks differ."""
    return core.make_owner(old.input_weights, old.head_owner, old.initial_weights,
        old.readout_weights, old.body, old.adapter, old.driver_raw,
        values['actor_w'], values['actor_b'], actor_mass=values['actor_mass'])


def static_comparator(rows, extra):
    if type(rows) is not tuple or len(rows) != 2:
        raise TypeError('Two complete retained static hard score rows')
    array(extra,(2,),'Same retained up-front fee')
    gross, exact_net, fees = [], [], []
    for i,r in enumerate(rows):
        g, f = r['gross_quality'], r['fees']
        if (type(g) is not Fraction or not 0 <= g <= 1 or f['mode'] != 'static'
                or f['depth'] != 0 or f['abstract_path_units'] != 15
                or f['operation_fee'] != 15 * terminal.UNIT_PRICE
                or r['external_net_reward'] != g-f['external_total_fee']):
            raise ValueError('Original exact hard gross and once-only static tariff')
        gross.append(g); fees.append(f)
        exact_net.append(r['external_net_reward'] - Fraction.from_float(float(extra[i])))
    emit = owned(np.asarray(tuple(map(float,gross)),dtype='<f8') - 9*core.PRICE)
    fixed = owned(np.asarray([float(6*terminal.UNIT_PRICE+f['setup_fee']+f['copy_fee'])
                             for f in fees],dtype='<f8') + extra)
    values = owned(emit-fixed)
    value, posterior = objective._context(values)
    return {'recursive_static_ndu':value, 'context_values':values, 'context_posterior':posterior,
            'gross_exact':tuple(gross), 'saved_fees':tuple(fees), 'extra_initial_fee':owned(extra),
            'emit_f64':emit,'fixed_fee_f64':fixed,'exact_total_net':tuple(exact_net),
            'rounded_context_minus_exact':tuple(Fraction.from_float(float(values[i]))-exact_net[i] for i in range(2)),
            'arithmetic':'float(gross)-9P - (float(6P+setup+copy)+extra), then original _context',
            'new_generation_or_scoring':0,'C0_calls':0,'same_saved_physical_owner':True,
            'fresh_static_generation_claimed':False,'machine_outward_interval':False}


def compare_direction(bars, direction, plus, minus, endpoint_identities):
    contributions = {k:owned(array(bars[k],ACTOR_SHAPES[k],k)*direction[k]) for k in ACTOR_SHAPES}
    analytic = math.fsum(float(x) for v in contributions.values() for x in v.flat)
    finite_difference = (plus-minus)/(2*FD['step'])
    absolute_error = abs(finite_difference-analytic)
    scale = max(abs(finite_difference),abs(analytic))
    threshold = FD['absolute_tolerance']+FD['relative_tolerance']*scale
    return {'analytic':analytic,'finite_difference':finite_difference,'absolute_error':absolute_error,
            'relative_scale':scale,'threshold':threshold,'plus_root':plus,'minus_root':minus,
            'step':FD['step'],'complete_contributions':contributions,'direction':direction,
            'endpoint_evaluation_identities':tuple(endpoint_identities),
            'finite':bool(all(math.isfinite(x) for x in (analytic,finite_difference,absolute_error,threshold))),
            'nonzero_signal':abs(analytic)>=FD['minimum_absolute_analytic_signal'],
            'within_frozen_tolerance':absolute_error<=threshold,
            'full_coordinate_gradient_qualification':False}


def run_study(state, admitted, binary_path):
    cache, static, rows, old_external, admission = admitted
    r = state['recorder']; trace=Trace(r.retain)
    r.scope='admission'
    r.retain({'operation':'source_admission','phase':'returned','value':admission})
    r.scope='fixed_protocol'
    dirs = trace.call('prepare_fixed_directions',fixed_directions,cache.records['nodes'])
    state['directions']=dirs
    static_result=trace.call('same_owner_static',static_comparator,rows,cache.records['extra_fee'])
    state['static']=static_result
    binding={k:NATIVE[k] for k in ('profile','base_native_commit','build_source_manifest_sha256')}
    binding.update(binary_path=str(binary_path),binary_sha256=NATIVE['sha256'])
    r.scope='native_session'
    client=NativeClient(binding,retain=r.retain,before_compute=r.store.gate)
    state['client']=client
    adapter=NativeWeightedAdapter(core.q,driver,client)
    state['native_binding']=client.public_binding()
    r.scope='baseline'
    baseline=evaluate_hard_ndu(cache,cache.tree.owner,adapter,retain=r.retain,backward=True)
    state['baseline']=baseline
    source_actor=actor_values(cache.tree.owner)
    state['endpoints']={}; state['comparisons']=[]
    for j,direction in enumerate(dirs['directions']):
        values=[]; ids=[]
        for sign,label in ((1,'plus'),(-1,'minus')):
            scope='D%d_%s'%(j,label);r.scope=scope
            proposed={k:owned(source_actor[k]+sign*FD['step']*direction[k]) for k in ACTOR_SHAPES}
            candidate=trace.call('actor_endpoint_owner',endpoint_owner,cache.tree.owner,proposed)
            bind_actor_owner(cache,candidate)
            for k in ACTOR_SHAPES:
                same_words(getattr(candidate,k),proposed[k],'Actual factory endpoint '+k)
            result=evaluate_hard_ndu(cache,candidate,adapter,retain=r.retain,backward=False)
            state['endpoints'][scope]={'actor_words':actor_values(candidate),'owner_identity':candidate.identity,
                                       'evaluation':result}
            values.append(result['recursive_ndu']);ids.append(result['identity'])
        r.scope='D%d_comparison'%j
        compared=trace.call('fixed_direction_comparison',compare_direction,
                            baseline['parameter_bars'],direction,values[0],values[1],tuple(ids))
        state['comparisons'].append(compared)
        if not (compared['finite'] and compared['nonzero_signal'] and compared['within_frozen_tolerance']):
            raise ValueError('Fixed FD/nonzero-signal condition failed; no retry or new direction')
    r.scope='native_session'
    client.close()
    if client.failed or not client.closed or client.sequence!=122 or len(client.contexts)!=100:
        raise ValueError('One complete fresh 100-LINEARIZE/20-VJP native session')
    r.scope='final'
    value={'schema':PROFILE+':study','passed':True,'claims':dict(CLAIMS),
           'admission':admission,'native_binding':state['native_binding'],
           'source_physical_owner_identity':cache.tree.owner.identity,
           'baseline_routing_owner_identity':baseline['binding']['routing_owner_identity'],
           'source_cache_identity':cache.identity,'source_tree_identity':cache.tree.identity,
           'source_static_tree_identity':static.identity,'fixed_nonactor_identity':cache.records['nonactor_identity'],
           'original_saved_external_CE':old_external['external_ce'],
           'baseline_recursive_NDU':baseline['recursive_ndu'],
           'same_owner_saved_static_NDU':static_result['recursive_static_ndu'],
           'baseline_minus_static':baseline['recursive_ndu']-static_result['recursive_static_ndu'],
           'static':static_result,'directions':dirs,'baseline':baseline,
           'endpoints':state['endpoints'],'FD':tuple(state['comparisons']),
           'profile_trace_counts':trace.counts,'native_commands':client.sequence,
           'native_contexts':len(client.contexts),'original_G_status':'FAILED',
           'original_C_status':'succeeded','fixed_exposed_contexts':cache.records['context_ids'],
           'fixed_bad_payoff_table_not_improved_by_this_profile':True,
           'old_external_CE_is_not_this_recursive_NDU':True}
    value['identity']=digest(value)
    r.retain({'operation':'hard_ndu_fixed_study','phase':'returned','value':value})
    r.check_complete()
    state['result']=value
    return value
