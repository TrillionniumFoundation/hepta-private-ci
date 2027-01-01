"""One fixed-parent distribution pass followed by complete all-action risk gates."""
from collections import Counter
from fractions import Fraction as F
from exact_math import need
from common_threshold import common_threshold
from saved_inputs import bind,load_pmfs,load_law
from loss_core import parent_distributions,prefix_intervals,case_gate

KAPPAS=(F(0),F(1,4),F(1),F(4))


def compact(law,gate,ar):
    rows=[];counts=[0]*4
    for i,item in enumerate(gate):
        if item['risk_rows'] is None:
            bits=[1<<law['parent'][i]]*4
            rows.append(dict(joint_safe_bits=item['safe_bits'],kappa_safe_bits=bits,
                             prefix=None,advantages=None))
            for j in range(4):
                counts[j]+=1
            continue
        bits=[0]*4;advantages=[]
        for action,record in enumerate(item['risk_rows']):
            if record is None:
                advantages.append(None);continue
            mean=law['advantage'][i][action];risk=ar.parse(record['maximum'])
            advantages.append([str(mean),record['maximum'],record['argmax']])
            for j,kappa in enumerate(KAPPAS):
                value=mean if not kappa else ar.sub(mean,ar.mul(20*kappa,risk))
                if value>=0:
                    bits[j]|=1<<action;counts[j]+=1
        need(all(item['safe_bits']&~value==0 for value in bits),
             'joint gate implies every declared nonnegative risk-price gate')
        need(all(value&(1<<law['parent'][i]) for value in bits),'parent inside all utility gates')
        rows.append(dict(joint_safe_bits=item['safe_bits'],kappa_safe_bits=bits,
                         prefix=item['prefix'],advantages=advantages))
    return rows,dict(zip(map(str,KAPPAS),counts))


def run(protocol,allowed,read_log,writer,ar):
    cases=bind(protocol,allowed,read_log)
    saved_pmfs=load_pmfs(cases,allowed,read_log)
    eta,envelope=common_threshold(saved_pmfs,[c['case_id'] for c in cases])
    writer.json('GLOBAL_PARENT_THRESHOLD.json',dict(threshold=str(eta),tail_mass='1/20',
        uniform_world_weight='1/177',parent_optimal_threshold_confirmed=True,envelope=envelope))
    counts=Counter();split_counts={};case_index=[];root_crosschecks=[];histogram=Counter()
    utility_counts=Counter()
    for case,old_atoms in zip(cases,saved_pmfs):
        ar.budget();law=load_law(case,allowed,read_log,ar)
        tails,tail_stats=parent_distributions(law,ar)
        old={-ar.parse(atom['payoff']):ar.parse(atom['mass']) for atom in old_atoms}
        need(len(old)==len(old_atoms) and tails[0]==old,
             'new fixed-parent root PMF equals original saved own PMF atom for atom')
        intervals,interval_stats=prefix_intervals(law,ar)
        gate,gate_stats=case_gate(law,tails,intervals,eta,ar)
        rows,kappa_counts=compact(law,gate,ar)
        stats=dict(worlds=1,states=law['n'],root_PMF_exact_matches=1,
                   validated_legal_actions=sum(sum(row) for row in law['masks']),
                   validated_normalized_edges=sum(len(row) for edges in law['edges'] for row in edges if row),
                   validated_normalized_rows=sum(bool(row) for edges in law['edges'] for row in edges),
                   **tail_stats,**interval_stats,**gate_stats)
        maxima={key:stats.pop(key) for key in ('maximum_tail_atoms','maximum_depth')}
        for key,value in stats.items():
            counts[key]+=value
        split_counts.setdefault(case['split'],Counter()).update(stats)
        utility_counts.update(kappa_counts)
        histogram.update(str(row['joint_safe_bits']) for row in rows)
        result=dict(schema='hepta.common-eta-all-state-risk-action-gate.v1',
            ordinal=case['ordinal'],case_id=case['case_id'],group=case['group'],split=case['split'],
            states=law['n'],sources=case['refs'],global_eta=str(eta),tail_mass='1/20',
            research_kappa_order=list(map(str,KAPPAS)),
            advantage_tuple_order=['exact_parent_mean_advantage','maximum_hinge_advantage',
                                   'prefix_cost_attaining_maximum'],
            statistics=stats,maxima=maxima,kappa_safe_action_counts=kappa_counts,
            all_parent_actions_admissible=True,rows=rows,
            actual_weight_candidate_or_head_run=False,production_NDU=False)
        name=f"development_{case['ordinal']:03d}_RISK_GATE.json.gz"
        output=writer.json(name,result,compressed=True)
        case_index.append(dict(ordinal=case['ordinal'],case_id=case['case_id'],split=case['split'],
            states=law['n'],output=output,statistics=stats,maxima=maxima))
        root_crosschecks.append(dict(ordinal=case['ordinal'],case_id=case['case_id'],
            root_atoms=len(old),source=case['refs']['payoff'],exact_root_PMF_equal=True,
            new_root_mean=str(law['values'][0])))
        del law,tails,old,intervals,gate,rows,result
    need(counts['worlds']==177 and counts['states']==76984 and
         counts['root_PMF_exact_matches']==177,'complete predetermined risk-gate axis')
    need(counts['validated_legal_actions']==289166 and counts['validated_normalized_edges']==83478 and
         counts['validated_normalized_rows']==58214,'same full original canonical own-law counts')
    need(counts['parent_anchors']+counts['unreachable_states_parent_only']==76984,
         'every state has its original admissible parent action')
    writer.json('CASE_INDEX.json',case_index)
    writer.json('ROOT_PMF_CROSSCHECKS.json',root_crosschecks)
    return dict(complete=True,statistics=dict(counts),split_statistics={k:dict(v) for k,v in split_counts.items()},
        maximum_tail_atoms=max(c['maxima']['maximum_tail_atoms'] for c in case_index),
        maximum_formal_depth=max(c['maxima']['maximum_depth'] for c in case_index),
        joint_safe_bit_histogram=dict(histogram),research_kappa_safe_action_counts=dict(utility_counts),
        common_parent_optimal_eta=str(eta),tail_mass='1/20',uniform_world_weight='1/177',
        risk_gate_is_sufficient_not_necessary=True,new_fixed_policy_distribution_passes=177,
        fixed_parent_state_distributions=counts['parent_state_distributions'],
        new_Actor=0,new_hidden_or_head_forwards=0,gradient_steps=0,new_Bellman_maximizations=0,
        independent_law_reads=0,new_worlds=0,actual_weight_candidates=0,
        all_worlds_previously_exposed=True,production_NDU=False,arithmetic=ar.summary())
