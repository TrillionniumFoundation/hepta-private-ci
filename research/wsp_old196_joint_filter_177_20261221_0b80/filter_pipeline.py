"""Seal seven fixed controllers before any own-law or payoff evaluation."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from exact_math import Arithmetic
from filter_rule import ARMS,filter_saved,verify_against_original_gate,need
from saved_io import read,unique,pin,identity
from saved_inputs import PARENT,AXIS,bind,load_evaluation
from policy_flow import root_flow,verify_hinge_bound,payoff_atoms
from directed_mixture import envelopes,compare
from common_threshold import common_threshold

POLICIES=(PARENT,*('old_'+a for a in ARMS),*('filtered_'+a for a in ARMS))


def serial(value):
    if type(value) is F:return str(value)
    if type(value) is dict:return {str(k):serial(v) for k,v in value.items()}
    if type(value) in (list,tuple):return [serial(v) for v in value]
    return value


def sign(value):
    return 'positive' if value>0 else 'negative' if value<0 else 'zero'


def comparison(new,old,ar):
    return dict(mean_delta=ar.sub(new['reward_mean'],old['reward_mean']),
        cvar95_delta=ar.sub(new['cvar95'],old['cvar95']),
        common_eta_hinge_delta=ar.sub(new['hinge_at_common_eta'],old['hinge_at_common_eta']),
        expected_decision_delta=ar.sub(new['expected_decisions'],old['expected_decisions']),
        expected_task_fee_delta=ar.sub(new['expected_task_fee'],old['expected_task_fee']))


def scalar_mean_bounds(values,world_ids):
    # A point mass at each world expectation is used ONLY for the cross-world mean.
    result=envelopes([[dict(payoff=str(v),mass='1')] for v in values],world_ids)
    return dict(mean_interval=result['reward_mean_interval'],width=result['reward_mean_width'],
        scale=result['scale'],world_axis_sha256=result['world_axis_sha256'],
        semantics='uniform mean of saved exact per-world expectations; not a path-cost CVaR')


def run(protocol,allowed,writer,budget):
    log=[];cases,models,previous,threshold=bind(protocol,allowed,log,budget)
    writer.json('MODEL_IDENTITIES.json',models)
    construction=[];source_actions=[];all_counts={a:Counter() for a in ARMS}
    for case in cases:
        budget();n=case['states']
        actions={arm:read(case['refs'][arm],allowed,log,budget) for arm in (PARENT,*ARMS)}
        flags=read(case['refs']['flags'],allowed,log,budget)
        need(len(flags)==7*n,'complete old selected-action flags')
        selected={};counts={}
        for j,arm in enumerate(ARMS):
            filtered,stats=filter_saved(actions[PARENT],actions[arm],flags[j*n:(j+1)*n])
            name=case['output_name']+'_filtered_'+arm+'_ACTIONS.u8'
            row=writer.bytes(name,filtered);selected[arm]=row;counts[arm]=stats
            all_counts[arm].update({k:v for k,v in stats.items() if type(v) is int})
        construction.append({k:case[k] for k in (*AXIS,'output_name')}|
            dict(filtered=selected,counts=counts,source_actions={a:case['refs'][a] for a in (PARENT,*ARMS)},
                 source_flags=case['refs']['flags']))
        source_actions.append(actions)
    need(len(construction)==177 and sum(c['states'] for c in construction)==76984 and
         all(all_counts[a]['replaced_old_actions']==previous['arm_statistics'][a]['all_state_unsafe']
             for a in ARMS),'all original old unsafe states replaced, complete fixed axis')
    seal=writer.json('GLOBAL_FILTER_SEAL.json',dict(schema='hepta.fixed-joint-gate-filter-seal.v1',
        event=protocol['event'],worlds=177,states=76984,policies=7,action_files=1239,action_bytes=538888,
        rule='old if joint-safe else original E6 parent',cases=construction,
        before_any_own_risk_or_payoff_payload_read=True,construction_input_reads=len(log),
        metadata_inputs=protocol['metadata_inputs']))
    seal_ref=dict(path=str(writer.output/'GLOBAL_FILTER_SEAL.json'),**identity(seal))
    allowed.add(seal_ref['path'])
    verified=unique(read(seal_ref,allowed,log,budget))
    need(verified['cases']==construction,'complete written seal exact readback before release')
    writer.seal_candidates({r['name'] for row in construction for r in row['filtered'].values()}|
                           {'GLOBAL_FILTER_SEAL.json'})
    cached_filtered=[]
    for row in construction:
        filtered={}
        for arm,ref in row['filtered'].items():
            path=str(writer.output/ref['name']);allowed.add(path)
            filtered[arm]=read(dict(path=path,**identity(ref)),allowed,log,budget)
        cached_filtered.append(filtered)
    need(len(cached_filtered)==177 and all(len(row)==7 for row in cached_filtered),
         'all 1239 candidate byte identities read back before any evaluation input')
    need(all(case['refs'][name]['path'] not in allowed for case in cases for name in ('own','risk','pmf')),
         'evaluation payload remains closed throughout full candidate readback')
    # This is the sole evaluation-payload release. No candidate is edited after this line.
    for case in cases:
        for name in ('own','risk','pmf'):allowed.add(case['refs'][name]['path'])
    writer.json('EVALUATION_RELEASE.json',dict(seal=seal,all_candidates_sealed=True,
        released_actual_input_files=531,filtered_exact_readbacks_completed=1239,
        payloads_used_to_construct_candidates=['original actions','saved selected-action FLAGS only']))
    counts=Counter(expanded_bytes=0,legal_actions=0,normalized_edges=0,normalized_rows=0,
        parent_anchors=0,root_policy_expansions=0,prefix_nodes=0,positive_edges=0,terminal_paths=0,
        loss_atoms=0,parent_PMF_exact_matches=0,all_state_filtered_actions_verified=0)
    ar=Arithmetic(max_operations=12000000,cpu_seconds=protocol['resources']['work_CPU_stop'],
                  wall_seconds=protocol['resources']['work_wall_stop'])
    original_arithmetic_budget=ar.budget
    def shared_budget():
        budget();original_arithmetic_budget()
    ar.budget=shared_budget
    eta=ar.parse(protocol['fixed_eta']);pmfs={a:[] for a in POLICIES}
    scalar_fields=('expected_decisions','expected_fallback','expected_task_fee','weighted_B_upper')
    scalars={a:{k:[] for k in scalar_fields} for a in POLICIES}
    split_stats={s:{a:Counter() for a in ARMS} for s in ('old','train','validation','iid','ood')}
    totals={a:Counter() for a in ARMS};index=[];parent_saved_pmfs=[]
    for case,row,actions,filtered in zip(cases,construction,source_actions,cached_filtered):
        budget();law,gate,original_parent=load_evaluation(case,actions,protocol,allowed,log,budget,counts,ar)
        for arm,candidate in filtered.items():
            verify_against_original_gate(actions[PARENT],actions[arm],candidate,gate,law['masks'])
            counts['all_state_filtered_actions_verified']+=len(candidate)
        flows={PARENT:root_flow(law,actions[PARENT],ar,eta)}
        need(flows[PARENT]['loss_pmf']==original_parent and flows[PARENT]['weighted_A']==
             flows[PARENT]['weighted_B_upper']==0,'new parent root equals saved atom-by-atom PMF')
        counts['parent_PMF_exact_matches']+=1
        parent_saved_pmfs.append(payoff_atoms(original_parent))
        comparisons={}
        for arm in ARMS:
            old='old_'+arm;new='filtered_'+arm
            flows[old]=root_flow(law,actions[arm],ar,eta)
            flows[new]=root_flow(law,filtered[arm],ar,eta,old_policy=actions[arm])
            original_vs_parent=verify_hinge_bound(flows[old],flows[PARENT],ar,filtered=False)
            filtered_vs_parent=verify_hinge_bound(flows[new],flows[PARENT],ar,filtered=True)
            filtered_vs_old=comparison(flows[new],flows[old],ar)
            need(flows[new]['expected_decisions']>0,'at least one decision per root')
            price=ar.div(filtered_vs_parent['mean_delta'],flows[new]['expected_decisions'])
            comparisons[arm]=dict(old_vs_parent=original_vs_parent,filtered_vs_parent=filtered_vs_parent,
                filtered_vs_old=filtered_vs_old,
                extra_gate_price_break_even_vs_parent_ignoring_all_other_cost_changes=price,
                interpretation='hypothetical extra price per filter decision, no registered runtime price')
            stats=Counter(worlds=1,all_state_gate_passes=1,
                all_state_changed_vs_old=sum(a!=b for a,b in zip(filtered[arm],actions[arm])),
                all_state_changed_vs_parent=sum(a!=b for a,b in zip(filtered[arm],actions[PARENT])),
                roots_with_fallback=int(flows[new]['expected_fallback']>0))
            for label,value in (('old_vs_parent',original_vs_parent),('filtered_vs_parent',filtered_vs_parent),
                                ('filtered_vs_old',filtered_vs_old)):
                for field in ('mean_delta','cvar95_delta','common_eta_hinge_delta'):
                    stats[label+'_'+field+'_'+sign(value[field])]+=1
            totals[arm].update(stats);split_stats[case['split']][arm].update(stats)
        saved_flows={}
        for name in POLICIES:
            flow=flows[name];atoms=payoff_atoms(flow['loss_pmf']);pmfs[name].append(atoms)
            for field in scalar_fields:scalars[name][field].append(flow[field])
            counts['root_policy_expansions']+=1;counts['prefix_nodes']+=flow['nodes']
            counts['positive_edges']+=flow['edges'];counts['terminal_paths']+=flow['terminal_paths']
            counts['loss_atoms']+=flow['loss_atoms']
            saved_flows[name]={k:v for k,v in flow.items() if k not in ('loss_pmf','fee_pmf','call_pmf')}
            saved_flows[name].update(payoff=atoms,
                fee_pmf=[dict(fee=str(f),mass=str(m)) for f,m in sorted(flow['fee_pmf'].items())],
                decision_count_pmf=[dict(decisions=str(d),mass=str(m)) for d,m in sorted(flow['call_pmf'].items())])
        need(counts['prefix_nodes']<=321255 and counts['terminal_paths']<=71685 and
             counts['loss_atoms']<=143370,'fixed complete fifteen-policy work bounds')
        name=case['output_name']+'_POLICY_EVALUATION.json'
        output=writer.json(name,serial(dict(case={k:case[k] for k in AXIS},sources=case['refs'],seal=seal,
            filtered_actions=row['filtered'],law='same saved normalized canonical own binary-payoff law',
            policies=saved_flows,comparisons=comparisons,per_world_CVaR_not_guaranteed=True)))
        index.append({k:case[k] for k in AXIS}|dict(output=output))
    need(counts['root_policy_expansions']==2655 and counts['parent_PMF_exact_matches']==177 and
         counts['all_state_filtered_actions_verified']==538888 and counts['legal_actions']==289166 and
         counts['normalized_edges']==83478 and counts['normalized_rows']==58214 and
         counts['parent_anchors']==76984,'complete unpruned original fifteen-policy evaluation axis')
    need(pin(read(seal_ref,allowed,log,budget))==identity(seal),'unchanged global seal after full evaluation')
    budget();world_ids=[c['case_id'] for c in cases]
    recomputed_eta,parent_envelope=common_threshold(parent_saved_pmfs,world_ids)
    need(recomputed_eta==eta and parent_envelope==threshold['envelope'],
         'same saved parent pooled distribution and exact minimizing common eta')
    bounds={};cost_bounds={}
    for name in POLICIES:
        budget();bounds[name]=parent_envelope if name==PARENT else envelopes(pmfs[name],world_ids)
        cost_bounds[name]={field:scalar_mean_bounds(scalars[name][field],world_ids) for field in scalar_fields}
    all_comparisons={};qualification={}
    for arm in ARMS:
        old,new='old_'+arm,'filtered_'+arm
        all_comparisons[arm]=dict(old_vs_parent=compare(bounds[old],bounds[PARENT]),
            filtered_vs_parent=compare(bounds[new],bounds[PARENT]),filtered_vs_old=compare(bounds[new],bounds[old]))
        t=totals[arm]
        need(t['all_state_gate_passes']==177 and t['filtered_vs_parent_mean_delta_negative']==0 and
             t['filtered_vs_parent_common_eta_hinge_delta_positive']==0,'all exact root sufficient gates')
        qualification[arm]=dict(all_state_joint_safe=True,all_177_root_mean_nonregression=True,
            own_uniform177_pooled_CVaR_nonregression_by_common_eta=True,
            own_uniform177_mean_strictly_improved_by_nonnegative_root_sum=
                t['filtered_vs_parent_mean_delta_positive']>0,
            directed_bounds=all_comparisons[arm]['filtered_vs_parent'],
            individual_world_CVaR_guaranteed=False,production_NDU=False)
    expected=protocol['input_accounting']
    # The complete seal is read after construction and after evaluation; every candidate is also read.
    need(len(log)==expected['metadata_files']+1593+531+1239+2,'complete actual read call axis')
    original_reads=[r for r in log if not r['path'].startswith(str(writer.output)+'/')]
    need(len(original_reads)==expected['metadata_files']+2124 and
         sum(r['bytes'] for r in original_reads)==expected['total_original_input_bytes'],
         'complete fixed original source bytes; sealed output rereads accounted separately')
    counts.update(actual_original_input_files=len(original_reads),actual_original_input_bytes=
        sum(r['bytes'] for r in original_reads),sealed_output_read_calls=len(log)-len(original_reads))
    writer.json('CASE_INDEX.json',index)
    writer.json('INPUT_READ_LOG.json',log)
    writer.json('POOLED_BOUNDS.json',bounds)
    writer.json('POOLED_EXPECTED_COST_BOUNDS.json',cost_bounds)
    return dict(complete=True,seal=seal,arms=ARMS,policies=POLICIES,counts=dict(counts),
        construction_counts={a:dict(c) for a,c in all_counts.items()},
        root_comparison_counts={a:dict(c) for a,c in totals.items()},
        split_comparison_counts={s:{a:dict(c) for a,c in row.items()} for s,row in split_stats.items()},
        uniform177_pooled_comparisons=all_comparisons,qualifications=qualification,
        common_eta=str(eta),tail_mass='1/20',arithmetic=ar.summary(),
        cost_model=dict(actual_model_forwards=0,
            decisions_are_expected_saved_policy_queries_not_measured_runtime_inferences=True,
            fallback_is_potential_extra_parent_query=True,
            net_delta_vs_old='delta_mean - c_old*(D_filtered-D_old) - c_parent*F_filtered - c_gate*D_filtered',
            net_delta_vs_parent='delta_mean - c_old*D_filtered - c_parent*F_filtered + c_parent*D_parent - c_gate*D_filtered',
            table_lookup_runtime_is_a_different_cost_model=True,prices_unregistered=True),
        all_worlds_previously_exposed=True,new_candidate_family='explicit statewise old-or-parent action controller',
        new_Actor=0,new_hidden_or_head_forwards=0,new_argmax=0,new_gradient=0,new_LP=0,
        new_worlds=0,independent_law_reads=0,weight_edits=0,
        new_fixed_policy_root_distribution_expansions=2655,production_NDU=False)
