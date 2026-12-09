"""Descriptive accounting from already archived kernel counters. No solver import."""
from collections import defaultdict
import gzip,json,sys
from pathlib import Path
def summarize(path):
    z=json.loads(gzip.decompress(Path(path).read_bytes()))
    assert z['ok'] and len(z['rows'])==48
    deployments=defaultdict(lambda:{'paid':[0]*6,'pilot_events':0,'strict_adoptions':0,'elapsed_ns':0})
    diagnostic={k:[0]*6 for k in ('prefix','256','1024','4096')}
    signs=defaultdict(lambda:[0,0,0]);comparison=defaultdict(lambda:[0,0,0]);costs=['attempted_moves','valid_two_opt','improving_two_opt','kicks','distance_reads','new_best']
    for row in z['rows']:
        f=row['family']
        for v in row['live']:
            key=f+'/'+str(v['arm']);r=deployments[key]
            r['paid']=[a+b for a,b in zip(r['paid'],v['cost'])]
            r['pilot_events']+=len(v['events']);r['strict_adoptions']+=sum(e[3] for e in v['events']);r['elapsed_ns']+=v['elapsed_ns']
        d=row['diagnosis'];diagnostic['prefix']=[a+b for a,b in zip(diagnostic['prefix'],d['prefix_cost'])]
        for branch in d['probes']:
            for h,c,_ in branch:diagnostic[str(h)]=[a+b for a,b in zip(diagnostic[str(h)],c)]
        pp=d['probes']
        for idx,code in [(1,4),(2,12)]:
            old=pp[0];new=pp[idx]
            for jh,h in [(0,256),(1,1024),(2,4096)]:
                a,b=old[jh][2]['value'],new[jh][2]['value']
                signs[f+'/'+str(code)+'/'+str(h)][0 if b<a else 1 if b==a else 2]+=1
        ls=[a['L'] for a in row['live']]
        for left,right in ((4,2),(4,3),(4,1),(4,6),(3,5),(6,5),(2,1)):
            comparison[f+'/'+str(left)+'v'+str(right)][0 if ls[left]<ls[right] else 1 if ls[left]==ls[right] else 2]+=1
    return dict(counter_order=costs,deployments=dict(deployments),diagnostic=diagnostic,branch_better_equal_worse=dict(signs),endpoint_better_equal_worse=dict(comparison),scope='Secondary raw accounting. No new selection or confidence test.')
if __name__=='__main__':print(json.dumps(summarize(sys.argv[1]),sort_keys=True,indent=2))
