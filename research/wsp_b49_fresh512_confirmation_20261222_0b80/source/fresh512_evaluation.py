"""Canonical exact root distributions of all five previously sealed policies."""
import struct
from fractions import Fraction as F
from fresh512_io import need
from fresh512_actor import ARMS
import fresh512_core as core

LAWS=('learned','independent')


def run(np,ctx,reader,writer,protocol,index,previous,counts,check):
    graphs=ctx.previous_index('generation',previous['generation'],'GRAPH_INDEX.json')
    actors=ctx.previous_index('actor',previous['actor'],'ACTOR_INDEX.json')
    need(actors['source_graph_index']==graphs['source_ref'],'same complete generated world axis')
    counts.update(worlds_started=0,worlds_completed=0,root_brier_started=0,root_brier_completed=0,exact=core.initial_counts())
    for g,a in zip(graphs['cases'],actors['cases']):
        need(all(g[k]==a[k] for k in ('ordinal','case_id','split','states')),'graph/Actor same case axis')
        for ref in [g['allowed'],*g['laws'].values(),*a['actions'].values()]:reader.scope.admit(ref['path'],ref)
    work=ctx.work;cases=[]
    for g,a in zip(graphs['cases'],actors['cases']):
        check();counts['worlds_started']+=1
        world=reader.zipped(g['allowed']['path'],g['allowed'])
        need(world['root']==0 and len(world['states'])==len(world['masks'])==g['states'],'canonical state axis')
        actions={arm:reader.raw(a['actions'][arm]['path'],a['actions'][arm]) for arm in ARMS}
        need(all(len(v)==g['states'] for v in actions.values()),'complete action tables')
        laws={}
        for name in LAWS:
            raw=reader.zipped(g['laws'][name]['path'],g['laws'][name])
            law=core.parse_law(raw,world['states'],world['masks'],work,counts['exact']);arm_rows={}
            for arm in ARMS:
                check();record=core.complete_root(law,actions[arm],actions['parent'],work,counts['exact'])
                counts['root_brier_started']+=1
                word=bytes.fromhex(a['root_belief_F64le_hex'][arm]);need(len(word)==8,'original belief word extent')
                p=work.value(F(struct.unpack('<d',word)[0]));q=law['posterior'][0]
                record['root_brier']=str(core.expected_root_brier(p,q,work))
                record['root_scoring_source']=dict(actor_belief_word=a['root_belief_F64le_hex'][arm],
                    law_posterior_root=str(q),event='positive normalized coordinate at target_tick6')
                counts['root_brier_completed']+=1;arm_rows[arm]=record
            laws[name]=arm_rows
        row=dict(ordinal=g['ordinal'],case_id=g['case_id'],split=g['split'],states=g['states'],
            changed_actions=a['changed_actions'],laws=laws,source_allowed=g['allowed'],
            source_laws=g['laws'],source_actions=a['actions'])
        ref=writer.zipped(g['case_id']+'/ROOT_DISTRIBUTIONS.json.gz',row)
        cases.append(dict(ordinal=g['ordinal'],case_id=g['case_id'],split=g['split'],states=g['states'],record=ref))
        counts['worlds_completed']+=1
    need(counts['worlds_completed']==512 and counts['exact']['root_pmf_started']==counts['exact']['root_pmf_completed']==5120
        and counts['root_brier_started']==counts['root_brier_completed']==5120,'all5120 root PMFs and binary scores')
    ref=writer.json('EVALUATION_INDEX.json',dict(complete=True,cases=cases,counts=counts.copy(),
        source_graph_index=graphs['source_ref'],source_Actor_index=actors['source_ref']))
    return dict(complete=True,phase='evaluation',index=ref,worlds=512,counts=counts.copy(),
        canonical_profile='exact F64 edge fees and probabilities; rows within original2e-11 tolerance normalized as rationals; terminal +/-1 minus cumulative fee or STOP minus fee',
        root_Brier='single probability expected score under each fixed evaluation law; no extra Actor or posterior call',
        no_maxDP=True,no_new_policy_selection=True)


def statistics(np,ctx,reader,writer,protocol,index,previous,counts,check):
    import fresh512_statistics as stats
    evaluation=ctx.previous_index('evaluation',previous['evaluation'],'EVALUATION_INDEX.json')
    counts.update(root_records_started=0,root_records_completed=0,summarize_started=0,summarize_returned=0)
    records=[]
    for case in evaluation['cases']:
        check();ref=case['record'];reader.scope.admit(ref['path'],ref);counts['root_records_started']+=1
        record=reader.zipped(ref['path'],ref)
        need(all(record[k]==case[k] for k in ('ordinal','case_id','split','states')),'saved evaluation axes')
        records.append(record);counts['root_records_completed']+=1
    counts['summarize_started']+=1;result=stats.summarize(records,check);counts['summarize_returned']+=1
    ref=writer.json('STATISTICS.json',result,limit=2<<20)
    need(result['complete'] and result['counts']['mixtures']==30 and result['counts']['contrasts']==42,'complete fixed statistics')
    return dict(complete=True,phase='statistics',statistics=ref,worlds=512,counts=counts.copy(),
        summary_counts=result['counts'],primary_family_mean_comparisons=18,
        descriptive_intervals=336,simultaneous_coverage_claimed=False,production_NDU=False,
        full_bad_world_axis_saved=True,selected_winner=None)
