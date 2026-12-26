"""One fixed Q32 certified-family calculation using saved exact PMFs."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import struct
import sys
import zipfile
import certified_core as cc
import quantized_evidence as qe
import prior_core
import prior_codec

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'original_ndu/ndu_budget'))
import budget_contract as budget

Q=1<<48
LABELS=('learned_exact','archived_independent')


def execute(protocol, folder, result, save, phase):
    assert budget.SCALE==qe.SCALE==1<<32
    data={}
    with zipfile.ZipFile(ROOT/'INPUT.private.zip')as z:
        assert set(z.namelist())==set(protocol['PMFS'])
        for name,pin in protocol['PMFS'].items():
            raw=z.read(name)
            assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
            data[name]=prior_codec.pmf(raw)
    result['saved_PMFS_decoded']=6
    phase('exact_endpoint_statistics_and_Q32_enclosures',{'real_law_models':[0,2]})
    models=[];exact=[]
    for law in LABELS:
        m,e=qe.model(*(data[law+'_'+label+'.bin'] for label in ('e6','safe','global')))
        models.append(m);exact.append(e)
    result['real_law_models_completed']=2
    result['primitive_scalar_enclosures_checked']=sum(9+2*len(m['risk_lines'])for m in models)
    phase('integer_certified_family',{'real_family_calculations':[0,1]})
    segments=cc.feasible_sets(models,Q)
    feasible=[r for r in segments if r['bounds']is not None]
    if not feasible:
        raise ValueError('EMPTY_CERTIFIABLE_HARD_BUDGET_SET')
    margins=cc.uniform_mean_margin(models,segments,Q)
    assert all(m>0 for m in margins),'STRICT_NDU_GATE_NOT_PROVED_FOR_WHOLE_FAMILY'
    endpoints=sorted({k for row in feasible for k in row['bounds']})
    # Exact learned J is convex on each interval. Test every interval endpoint.
    endpoint_values={k:prior_core.evaluate(exact[0],F(k,Q))['J']for k in endpoints}
    chosen=max(endpoints,key=lambda k:(endpoint_values[k],-k))
    result['real_family_calculations_completed']=1
    result['whole_certifiable_family_strict_NDU_proved_by_mean_margin_q32']=dict(zip(LABELS,margins))
    prior=json.loads((ROOT/'PRIOR_CANDIDATE.private.json').read_text())
    assert prior['policy_hashes']==protocol['policy_hashes']
    old_k=prior['integer_k']
    assert 0<chosen<old_k<Q
    assert all(cc.hard_pass(m,chosen,Q)for m in models)
    assert not all(cc.hard_pass(m,chosen+1,Q)for m in models)
    result['new_control_parameter_words']=None
    phase('control_candidate_persistence',{'new_control_parameter_artifacts':[0,1]})
    raw=struct.pack('<d',float(chosen))
    assert F(struct.unpack('<d',raw)[0])==chosen
    parameter=save(folder/'MIX_Q48.f64le',raw)
    result['new_control_parameter_words']=1
    candidate={'schema':'hepta-Q32-certified-root-mixture-candidate-v1',
        'integer_k':chosen,'scale_bits':48,'numeric_metric_scale_bits':32,
        'parameter':parameter,'policy_hashes':protocol['policy_hashes'],
        'quality_reference':'E6','rollback_control_parent':'support_safe k=0',
        'same_weight_under_both_known_laws':True,'no_actual_random_draws':True}
    result['candidate']=save(folder/'CANDIDATE.private.json',candidate)
    result['new_control_parameters_completed']=1
    evidence={'schema':'hepta-fixed-PMF-Q32-root-mixture-evidence-v1',
        'source_input_sha256':protocol['input']['sha256'],'models':dict(zip(LABELS,models)),
        'segments':segments,'grid':Q,'coefficient_enclosure_method':'exact Fraction floor/ceil at fixed 2^32',
        'source_policy_hashes':protocol['policy_hashes']}
    result['evidence']=save(folder/'Q32_EVIDENCE.private.json',evidence)
    policy=protocol['numeric_policy']
    policy_sha=budget.digest({'protocol_sha256':result['protocol_sha256'],'numeric_policy':policy})
    evidence_sha=budget.digest(evidence)
    results={};native_reference_reports={}
    variants=(('certified',chosen),('next_grid',chosen+1),('old_exact_optimum',old_k))
    assert len({k for name,k in variants})==3
    phase('exact_selected_tail_validation_and_original_numeric_reference',
          {'selected_tail_distributions':[0,2],'budget_pack_calls':[0,2],
           'budget_reference_calls_including_pack_validation':[0,4]})
    for law,m,e in zip(LABELS,models,exact):
        selected=qe.tail_fill(*qe.exact_mixture(data[law+'_safe.bin'],data[law+'_global.bin'],F(chosen,Q)))
        box=cc.box(m,chosen,Q)
        assert selected==prior_core.evaluate(e,F(chosen,Q))
        for key in ('mean','CVaR','calls'):
            assert F(box[key][0],qe.SCALE)<=selected[key]<=F(box[key][1],qe.SCALE)
        baseline={('cvar'if name=='CVaR'else name):[F(x,qe.SCALE)for x in pair]
                  for name,pair in m['parent'].items()}
        candidates=[];control_bounds={}
        for name,k in variants:
            b=cc.box(m,k,Q);body=struct.pack('<d',float(k))
            assert F(struct.unpack('<d',body)[0])==k
            row={('cvar'if key=='CVaR'else key):[F(x,qe.SCALE)for x in pair]for key,pair in b.items()}
            row.update(sha256=hashlib.sha256(body).hexdigest(),edit_cost=[F(0),F(0)],flags=7)
            candidates.append(row)
            if name!='certified':
                control_bounds[name]={'hard_budget_pass':cc.hard_pass(m,k,Q),
                    'risk_delta_upper_q32':b['CVaR'][1]-m['parent']['CVaR'][0]}
        law_sha=budget.digest({'world_sha256':protocol['world_sha256'],'name':law,
            'known_law_used_for_design':True,'risk':'loss-CVaR95 of complete saved root law',
            'PMFS':{name:pin for name,pin in protocol['PMFS'].items()if name.startswith(law+'_')}})
        packed=budget.pack(policy,baseline,[candidates[0]],policy_sha256=policy_sha,
            evidence_sha256=evidence_sha,parent_sha256=protocol['policy_hashes']['e6'],law_sha256=law_sha)
        extent=budget.OUT_HEADER+budget.OUT_ROW
        code,output=budget.reference(packed,extent)
        assert code==0
        decoded=budget.decode(output)
        assert decoded['rows'][0]['rejection_bits']==0
        assert decoded['rows'][0]['score_lower_q32']>0
        assert decoded['selected_index']==1 and decoded['eligible_count']==1
        if law=='learned_exact':
            assert all(v['risk_delta_upper_q32']>0 for v in control_bounds.values())
        native_reference_reports[law]={'input':save(folder/(law+'.budget_input.private.bin'),packed),
            'expected_output':save(folder/(law+'.budget_expected.private.bin'),output),
            'decoded':decoded,'candidate_order':['certified'],
            'unselectable_postfreeze_scalar_controls':control_bounds,
            'native_calls':0,'scope':'unchanged published numerical wire/reference; original Q147 owner callback does not accept this new control-program domain'}
        safe=e['safe'];parent=e['parent'];old=prior_core.evaluate(e,F(old_k,Q))
        results[law]={'selected':{key:prior_codec.record(x)for key,x in selected.items()},
            'deltas_vs_E6':{key:prior_codec.record(selected[key]-parent[key])for key in selected},
            'deltas_vs_safe':{key:prior_codec.record(selected[key]-safe[key])for key in selected},
            'deltas_vs_old_exact_optimum':{key:prior_codec.record(selected[key]-old[key])for key in selected},
            'risk_budget_slack_exact':prior_codec.record(parent['CVaR']-selected['CVaR']),
            'metric_intervals_q32':box,'parent_intervals_q32':m['parent'],
            'reference_numeric_gate':decoded['rows'][0]}
        result['completed_law_validations']=len(results)
        save(folder/'PARTIAL_LAW_REPORTS.json',results)
    # Prove the active true risk branch and monotonicity without more policies.
    monotonic=[]
    for segment in feasible:
        lo,hi=segment['bounds'];active=[]
        for index,(eta,a,b)in enumerate(exact[0]['lines']):
            if all(a+b*F(k,Q)<=aa+bb*F(k,Q)for k in (lo,hi)for et,aa,bb in exact[0]['lines']):
                slope=exact[0]['mean_slope']-b/4-exact[0]['calls_slope']/100
                active.append({'threshold_index':index,'learned_J_slope':prior_codec.record(slope),'strictly_increasing':slope>0})
        monotonic.append({'bounds':segment['bounds'],'active_branch_proofs':active})
    result.update(completed=True,phase='complete',metrics=results,
        existing_numeric_reference=native_reference_reports,
        parameter_probability_display=float(F(chosen,Q)),
        reduction_from_old_Q48_grid_units=old_k-chosen,
        max_certifiable_k_matches_selected=chosen==max(r['bounds'][1]for r in feasible),
        threshold_pairs=len(segments),feasible_segments=len(feasible),interval_endpoints_compared=len(endpoints),
        monotonicity_certificate=monotonic,original_numeric_reference_calls_including_pack_validation=4,
        exact_selected_tail_distributions=2,new_control_parameter_words=1,
        exact_learned_J_loss_vs_old_optimum=prior_codec.record(prior_core.evaluate(exact[0],F(old_k,Q))['J']-prior_core.evaluate(exact[0],F(chosen,Q))['J']),
        whole_family_optimum_scope='all common root Q48 parameters accepted by the frozen Q32 coefficient-enclosure budget evaluator; exact learned J objective; positive mean margin proves strict numerical J gate everywhere',
        native_calls=0,owner_calls=0,production_adoption=False,original_E6_parameter_updates=0)
