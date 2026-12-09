"""Post-run descriptive accounting for each actual arm; no graph or heuristic execution."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import gzip,json,statistics,sys
from pathlib import Path
dev,con=(json.loads(gzip.decompress(Path(p).read_bytes())) for p in sys.argv[1:])
out=defaultdict(dict);L=defaultdict(list)
def total(seq):
    return list(map(sum,zip(*seq))) if seq else []
for arm in con['rows'][0]['outputs']:
    records=[(r,r['outputs'][arm]) for r in con['rows']]
    lengths=[float(F(v['L'],r['L0'])) for r,v in records];L[arm]=lengths
    item=out[arm];item['mean_L_fraction_of_start']=statistics.mean(lengths)
    item['mean_by_family']={r['family']:statistics.mean(z for z,(rx,_) in zip(lengths,records) if rx['family']==r['family']) for r,_ in records}
    item['mean_by_size']={n:statistics.mean(z for z,(rx,_) in zip(lengths,records) if rx['n']==n) for n in (48,96)}
    item['mean_by_lineage']={li:statistics.mean(z for z,(rx,_) in zip(lengths,records) if rx['lineage']==li) for li in range(4)}
    if 'cost' in records[0][1]:
        item['counters_attempt_valid_accept_kick_distance_best']=total([v['cost'] for _,v in records])
        item['offered']=sum(len(v['events']) for _,v in records)
        item['adopted']=sum(e[3] for _,v in records for e in v['events'])
        wall=[(v['elapsed_ns']+r['setup_ns'])/1e6 for r,v in records]
    else:
        work=[v['work'] for _,v in records if v.get('work') is not None]
        item['final_counters_if_complete']=total(work)
        item['counter_records']=len(work)
        item['status_histogram']=dict(Counter(v['status'] for _,v in records))
        item['subprocesses_terminated_after_grace']=sum(v.get('killed',False) for _,v in records)
        item['owner_verified_timely_improvements']=sum(len(v.get('owner_receipts',[])) for _,v in records)
        item['observed_late_improvements']=sum(len(v.get('late_receipts',[])) for _,v in records)
        wall=[v['elapsed_ns']/1e6 for _,v in records if 'elapsed_ns' in v]
    if wall:item['ms_p50_p95_max']=[statistics.median(wall),sorted(wall)[int(.95*len(wall))],max(wall)]
def pair(x,y):
    diffs=[a-b for a,b in zip(L[x],L[y])]
    return dict(diff=statistics.mean(diffs),wins=sum(z<0 for z in diffs),ties=sum(z==0 for z in diffs),losses=sum(z>0 for z in diffs))
pairs={a+' minus '+b:pair(a,b) for a,b in [('rec_all','seed_all'),('rec_all','ancestry_all'),('rec_all','ordinary'),
                ('rec_all','ordinary_search_all'),('rec_gate','ancestry_gate'),('rec_gate','rec_all'),
                ('any_rec','any_ordinary'),('any_rec','or_gls'),('any_ordinary','or_gls')]}
obj=dict(development_counters=total([r[6] for r in dev['ledger']]),arms=out,secondary_descriptive_pairs=pairs,
         total_confirmation_parent_wall_s=con['parent_wall_ns']/1e9,total_confirmation_parent_cpu_s=con['parent_cpu_ns']/1e9,
         total_confirmation_child_cpu_s=con['child_system_cpu_s']+con['child_user_cpu_s'],standard_solver=con['external'])
print(json.dumps(obj,indent=2,sort_keys=True))
