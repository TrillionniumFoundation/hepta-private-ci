"""Case-matched exact accounting on the original VERIFY-1 scientific JSONL export."""

import collections
import hashlib
import json
import math
import sys
import tarfile
from pathlib import Path


FIELDS = ('initial_alive','effects','reconciliations','optional','mandatory','score_operations',
          'feature_operations','readout_operations','forwards','tokens','accepted','observed_error',
          'false_accept','reached_step','interrupted')
KINDS = {'host_initialize':'initial_alive','host_effect':'effects',
         'host_reconcile_without_replay':'reconciliations','optional_host_check':'optional',
         'mandatory_host_check':'mandatory','model_score':'score_operations',
         'model_features':'feature_operations','trained_readout':'readout_operations'}


def paired_delta(rows, case_ids, left, right):
    pairs = {case:{k:rows[left,case][k]-rows[right,case][k] for k in FIELDS}
             for case in sorted(case_ids)}
    return {'left':left,'right':right,'n':len(pairs),
            'positive_count':{k:sum(v[k]>0 for v in pairs.values()) for k in FIELDS},
            'negative_count':{k:sum(v[k]<0 for v in pairs.values()) for k in FIELDS},
            'sum_delta':{k:sum(v[k] for v in pairs.values()) for k in FIELDS}}


def main(archive, dest):
    record={}
    def read(name):
        stream=archive.extractfile('verify1-live/original/run-v2/'+name+'.jsonl')
        raw=stream.read()
        record[name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
        return [json.loads(line) for line in raw.splitlines()]
    ops=read('operations');tr=read('trajectory_rows');dec=read('decisions')
    rec=read('verification_receipts');assess=read('assessments')
    attempts=read('attempts')
    assert len(tr)==108 and len(ops)==len(attempts)==1966
    assert [r['operation_id'] for r in ops]==[f'op/{i}' for i in range(1,1967)]
    assert len({r['operation_id'] for r in attempts})==1966
    assert sum(x['kind']=='frozen_dependency_loading' for x in ops)==1
    rows={(x['arm'],x['case_id']):{k:0 for k in FIELDS} for x in tr}
    assert len(rows)==108
    previous=collections.Counter()
    by_split=collections.defaultdict(collections.Counter)
    deltas=collections.defaultdict(collections.Counter)
    for op in ops:
        assert op['status']=='completed'
        counters=op['counters']
        diff={k:counters[k]-previous[k] for k in counters}
        assert min(diff.values())>=0
        previous=collections.Counter(counters)
        ctx=op['context'];split=ctx.get('split','setup');kind=op['kind']
        by_split[split].update(diff);deltas[kind].update(diff)
        if split=='confirmation':
            row=rows[ctx['arm'],ctx['case_id']]
            row['forwards']+=diff['forward_passes']
            row['tokens']+=diff['input_tokens']
            if kind in KINDS:
                row[KINDS[kind]]+=1
    assert previous['forward_passes']==652 and previous['input_tokens']==88151
    assert sum(x['forward_passes'] for x in by_split.values())==652
    assert sum(x['input_tokens'] for x in by_split.values())==88151
    assert all(not c['forward_passes'] and not c['input_tokens'] for k,c in deltas.items()
               if k not in ('model_score','model_features'))
    actions=collections.defaultdict(list)
    for x in dec:
        actions[x['arm'],x['case_id']].append((x['tick'],x['selection']))
    assert len(dec)==156
    receipt_counts=collections.Counter((x['scope']['attempt_id'],x['scope']['task_id']) for x in rec)
    assert len(rec)==178
    endpoints={};case_meta={};scores=collections.defaultdict(list)
    for x in tr:
        arm,case=x['arm'],x['case_id']
        row=rows[arm,case]
        assert receipt_counts[arm,case]==row['optional']+row['mandatory']
        assert row['initial_alive']==1
        if x['accepted']:assert row['mandatory']>=1
        row.update(accepted=int(x['accepted']),observed_error=int(x['outcome_error']),
                   false_accept=int(x['accepted'] and x['outcome_error']),
                   interrupted=int(x['interrupted']),reached_step=int(x['reached_step']))
        endpoints[arm,case]=(row['accepted'],row['observed_error'])
        if case in case_meta:assert case_meta[case]==(x['fault'],x['source_group'])
        case_meta[case]=(x['fault'],x['source_group'])
        if x['initial_assessment'] is not None:
            scores[arm].append((x['initial_assessment']['score'],row['observed_error']))
    arms=sorted({x[0] for x in rows});main_arms=[a for a in arms if '/' not in a]
    assert len(main_arms)==7
    cases={a:{c for y,c in rows if y==a} for a in arms}
    all_cases=cases[main_arms[0]]
    assert len(all_cases)==12 and all(cases[a]==all_cases for a in main_arms)
    summary={}
    for a in arms:
        cs=cases[a]
        totals={k:sum(rows[a,c][k] for c in cs) for k in FIELDS}
        groups=collections.Counter(case_meta[c][1] for c in cs)
        pos=[s for s,y in scores[a] if y];neg=[s for s,y in scores[a] if not y]
        # The event here is the observed trajectory outcome. A separate fixed
        # uninterrupted outcome would need a difference in estimand and data.
        auroc=sum((a>b)+0.5*(a==b) for a in pos for b in neg)/(len(pos)*len(neg)) if pos and neg else None
        summary[a]=dict(cases=len(cs),totals=totals,groups=dict(groups),
                        unique_initial_scores=len({v for v,_ in scores[a]}),
                        initial_auroc_for_observed_error=auroc)
    comparisons=[]
    for a in arms:
        ref='constant_prior' if a in main_arms else 'single'
        if a==ref:continue
        cs=cases[a]&cases[ref]
        diff=paired_delta(rows,cs,a,ref)
        diff['same_observed_sequence']=sum(actions[a,c]==actions[ref,c] for c in cs)
        diff['same_endpoint']=sum(endpoints[a,c]==endpoints[ref,c] for c in cs)
        comparisons.append(diff)
    for lo,hi in [('intervention/risk_low','intervention/risk_high'),
                  ('intervention/cost_low','intervention/cost_high')]:
        cs=cases[lo]
        assert cases[hi]==cs and len(cs)==6
        comparison=paired_delta(rows,cs,lo,hi)
        comparison['same_endpoint']=sum(endpoints[lo,c]==endpoints[hi,c] for c in cs)
        comparison['same_observed_sequence']=sum(actions[lo,c]==actions[hi,c] for c in cs)
        comparisons.append(comparison)
    repeat=paired_delta(rows,all_cases,'repeat_two','single')
    repeat['same_endpoint']=sum(endpoints['repeat_two',c]==endpoints['single',c] for c in all_cases)
    repeat['same_observed_sequence']=sum(actions['repeat_two',c]==actions['single',c] for c in all_cases)
    comparisons.append(repeat)
    matched_interventions={}
    for case in sorted(cases['intervention/risk_low']):
        candidates=[x for x in dec if x['case_id']==case and x['arm'].startswith('intervention/')]
        assert len(candidates)==4
        for key in ('tick','evidence_sha256','matched_evidence_parent_sha256','raw_model_score'):
            assert len({x[key] for x in candidates})==1
        assert all(x['tick']==2 for x in candidates)
        matched_interventions[case]={x['arm']:x['selection'] for x in candidates}
    # Fixed checking deferred at tick 2 for all cases, so the fixed arm gives
    # a complete within-panel comparison at ticks 0, 2 and 3.
    envelopes={}
    for tick in (0,2,3):
        sample=[x for x in assess if x['arm']=='fixed_check' and x['context']['split']=='confirmation'
                and x['context']['tick']==tick and x['context']['arm']=='fixed_check']
        assert len(sample)==12 and len({x['context']['case_id'] for x in sample})==12
        cells=collections.defaultdict(list)
        for x in sample:
            label=endpoints['fixed_check',x['context']['case_id']][1]
            cells[json.dumps(x['view'],sort_keys=True)].append(label)
        best_error=sum(min(sum(labels),len(labels)-sum(labels)) for labels in cells.values())
        scores_labels=[(sum(labels)/len(labels),v) for labels in cells.values() for v in labels]
        pos=[q for q,y in scores_labels if y]; neg=[q for q,y in scores_labels if not y]
        auroc=sum((u>v)+0.5*(u==v) for u in pos for v in neg)/(len(pos)*len(neg))
        entropy=-sum(math.log(q if y else 1-q) for q,y in scores_labels)/len(sample)
        brier=sum((q-y)**2 for q,y in scores_labels)/len(sample)
        envelopes[tick]=dict(view_groups=[dict(view=json.loads(key),observed_error=sum(labels),
                             n=len(labels)) for key,labels in sorted(cells.items())],
                             least_mistakes_on_panel=best_error,maximum_auroc_on_panel=auroc,
                             minimum_Brier_on_panel=brier,minimum_NLL_on_panel=entropy)
    assert envelopes[0]['least_mistakes_on_panel']==4 and envelopes[2]['least_mistakes_on_panel']==2
    assert all(envelopes[j]['maximum_auroc_on_panel']==0.75 for j in (2,3))
    result=dict(schema='hepta.verify1.matched_economics.v1',inputs=record,source_operations=len(ops),
        source_assessments=len(assess),source_decisions=len(dec),source_receipts=len(rec),
        global_by_split=by_split,global_by_operation=deltas,per_arm=summary,comparisons=comparisons,
        matched_interventions=matched_interventions,view_information_envelope=envelopes,
        cases=[dict(arm=a,case_id=c,fault=case_meta[c][0],source_group=case_meta[c][1],
                    actions=actions[a,c],**r) for (a,c),r in sorted(rows.items())],
        scientific_scope='Post-hoc paired accounting. No new model calls, model fitting or host effects.')
    dest.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({a:[v['totals'][k] for k in ('effects','reconciliations','optional','mandatory','forwards','tokens','accepted','false_accept')] for a,v in summary.items()},sort_keys=True))
    print(json.dumps([{k:v for k,v in x.items() if k in ('left','right','n','same_observed_sequence','same_endpoint')} for x in comparisons],sort_keys=True))


if __name__=='__main__':
    with tarfile.open(sys.argv[1],'r:gz') as source:
        main(source,Path(sys.argv[2]))
