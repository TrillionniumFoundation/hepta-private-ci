"""Check counts, equality projections and integer budgets of the frozen V2 run."""
from pathlib import Path
from collections import Counter,defaultdict
import json,zlib,base64,sys
def need(x):
    if not x:raise ValueError('trace')

def derive(evidence,slim):
    q=evidence['plan'];s=evidence['summary'];r=evidence['run'];v=evidence['review']
    need(len(evidence['files'])==len(set(k for k,_,_ in evidence['files']))==49)
    need(s['group_records']==r['group_records']==v['group_records']==q['expected_group_records']==slim['groups'])
    need(s['records']==q['expected_total_records']==sum(slim['groups'].values())==46)
    need(q['expected_individual_cases']==s['individual_cases']==r['individual_cases']==v['individual_cases']==52)
    need(q['seeds']==v['baseline_seeds']==[2963,2965,2967]and s['source_freeze_sha256']==v['source_freeze_sha256']==r['source_freeze_sha256'])
    need(s['training_steps']==r['training_steps']==s['optimizer_steps']==r['optimizer_steps']==0 and not s['natural_quality_evaluated'])
    need(s['all_passed']and v['all_exact']and r['execution_passed']and r['source_and_private_inputs_unchanged'])
    need(s['baseline_parameters']+s['optional_parameters']==q['combined_parameters']==35712)
    need(s['optional_parameters']==q['memory_parameters']==10624)
    t=q['parallel_vs_stream_tolerance']
    need(s['one_shot_vs_stream_tolerance']==t)
    counts=Counter();trace=Counter();costs=defaultdict(Counter);floors={};observed=[];coverage=Counter()
    schedules=[[i for i,k in enumerate(row)if k=='MEMORY']for row in q['switch_actions']]
    for group,seed,amounts,events,extra in slim['rows']:
        need(seed in q['seeds'])
        counts[group]+=1;trace[group]+=len(events)
        baseline,completed,optional,starts,left=amounts
        need(0<=completed<=baseline and 0<=optional<=baseline and starts>=0)
        first=remaining=events[0][1]
        for n,before,debit,after,reserve in events:
            need(all(type(k)is int for k in (n,before,debit,after,reserve)))
            need(n>0 and debit>=4*n and before==remaining and after==before-debit and after>=reserve>=0)
            remaining=after
            floors[group]=min(floors.get(group,after-reserve),after-reserve)
        need(first-left==4*baseline+2*optional+3*starts and left==remaining)
        costs[group].update(dict(inputs=baseline,completed=completed,optional=optional,initializations=starts,charged=first-left))
        if group=='short':
            need(max(extra)<=t and optional==starts==0)
            observed.append(extra)
        elif group=='generation':
            need(len(events)==q['generation_steps']==16 and [z[0]for z in events]==[extra[0]]+[1]*15 and not optional)
        elif group=='switch':
            need(extra[0] in schedules and len(extra[0])==optional and extra[1]>1e-8 and baseline==12)
            coverage[seed,schedules.index(extra[0])]+=1
    counts['admission']=1
    need(counts==slim['groups']and len(coverage)==9 and set(coverage.values())=={1})
    need(sum(trace.values())==s['counters']['ledger_events_checked']==450)
    need([trace[k]for k in ('short','generation','switch')]==[108,192,108])
    maxima=list(map(max,zip(*observed)))
    need(maxima==[s['max_one_shot_vs_stream_logit_error'],s['max_one_shot_vs_stream_cache_error']])
    k=costs['switch']
    return dict(ledger_events=trace,totals=costs,min_unused_after_reserve=floors,rows=len(slim['rows']),
                active_positions_per_schedule=list(map(len,schedules)),errors=maxima,
                switch_base_units=4*k['inputs'],switch_extra_units=2*k['optional']+3*k['initializations'],
                parameter_increment=[s['optional_parameters'],s['baseline_parameters']],
                source_bytes=sum(x[2]for x in evidence['files']))
def main():
    p=Path(__file__).resolve().parent
    slim=json.loads(zlib.decompress(base64.b64decode((p/'projection523.b64').read_bytes().strip(),validate=True)))
    need(slim['sha256']=='0a7d0a32cd9f8016e067f978147f95a52dd6cde98e3d57aefd05542eb7357b06')
    return derive(json.loads((p/'basis523.json').read_bytes()),slim)
if __name__=='__main__':print(json.dumps(main(),indent=2,sort_keys=True))
