"""Offline check. Read only Git data and JSON, never import target code or load weights."""
from pathlib import Path
from collections import Counter
import sys,json,hashlib,math,subprocess
HERE=Path(__file__).resolve().parent
P='research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_actual_v1/original_public/results/'
def check(ok):
    if not ok:raise ValueError("verification failed")
def recompute(fetch,pins):
    records=[fetch(P+s+'/RESULT.json')for s in ('ordinary_0','ordinary_1','recovery')]
    q=fetch(P+'QUALIFICATION.json')
    check(q['passed'] and q['core_functionality_passed'] and q['analytical_branch_observed'])
    check(not q['complete_algorithm_branch_coverage'] and q['missing_algorithm_branches']==['one_native'])
    check(q['one_native_branch_observed'] is False and q['new_training_updates']==0)
    check(all(q[k] is None for k in ('total_native_work_including_failed_attempt','complete_measured_host_cost_ticks','net_value_in_measured_cost_units')))
    check(len({r['output']['sha256']for r in records})==1)
    for r in records:
        check(r['complete'] and r['local_consumer_acknowledged'] and r['external_delivery_acknowledged'] is False)
        check(r['complete_measured_host_cost_ticks'] is None and r['net_value_in_measured_cost_units'] is None)
        n=0
        for e in r['output']['entries']:
            check(e['encoding']=='float32-little-endian-C' and e['offset']==n)
            check(math.prod(e['shape'])*4==e['bytes'])
            n+=e['bytes']
        check(n==r['logical_output_bytes']==r['output']['bytes']==52288)
        check(all(not any(vals.values()) for m in r['model_flags'].values() for vals in m.values()))
    counts=q['actual_totals']
    ok={k:sum(r['actual_physical'][k]for r in records)for k in counts}
    rest={k:v-ok[k]for k,v in counts.items()}
    check(all(v>=0 for v in rest.values()))
    check(sum(r['logical_output_bytes']for r in records)==q['logical_output_bytes'])
    unique={v[0]:v[1]for v in pins.values()}
    return dict(paths=len(pins),groups=dict(Counter(p.split('/')[2]for p in pins)),distinct=len(unique),
                bytes=sum(v[1]for v in pins.values()),unique_bytes=sum(unique.values()),
                one_output_sha_from_receipts=records[0]['output']['sha256'],outputs=len(records),
                successful=ok,other=rest,actual=counts,logical_bytes=q['logical_output_bytes'],
                failed_unknown=q['failed_native_work_unknown_attempts'],external_ack_count=0,
                new_training_updates=0,full_branch_coverage=False,complete_measured_host_cost_ticks=None)
def main(repo):
    a=json.loads((HERE/'main_delta_780.json').read_text())
    def git(*args):return subprocess.check_output(['git','--no-replace-objects','-C',repo,*args])
    def tree(ref):
        d={}
        for s in git('ls-tree','-rz',ref).split(b'\0'):
            if s:
                meta,n=s.split(b'\t',1)
                d[n.decode('utf8')]=meta.decode('ascii')
        return d
    t,u=tree(a['before']),tree(a['after'])
    check(all(u.get(n)==v for n,v in t.items()))
    d=a['added']
    check(set(d)==set(u)-set(t))
    data={}
    for n,(oid,z,h) in d.items():
        check(u[n].split()[1:]==['blob',oid])
        if oid not in data:data[oid]=git('cat-file','blob',oid)
        b=data[oid]
        check(len(b)==z and hashlib.sha256(b).hexdigest()==h)
        check(hashlib.sha1(b'blob %d\0'%z+b).hexdigest()==oid)
    print(json.dumps(recompute(lambda name:json.loads(data[d[name][0]]),d),indent=1,sort_keys=True))
if __name__=='__main__':main(sys.argv[1])
