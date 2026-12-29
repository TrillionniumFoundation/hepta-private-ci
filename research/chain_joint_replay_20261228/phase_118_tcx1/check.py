"""Verify the projected output from the pinned route integration test on Linux."""
import hashlib, json, re, sys
from pathlib import Path
D=Path(__file__).resolve().parent
def need(ok):
    if not ok:raise ValueError("observation mismatch")
def read(name):return (D/name).read_bytes()
def h(data):return hashlib.sha256(data).hexdigest()
def load(name):return json.loads(read(name))
def rows(text,key):
    return [json.loads(x.split(key+' ',1)[1]) for x in text.splitlines() if key+' ' in x]
def main():
    receipt=load('route118-published.json')
    sha='d00c48b13c296983eb9b7e5e14c5bb7df07e3178'
    tree='afbc1f953d34cbc86cfe687f254ce94db068b111'
    need(receipt['dest']==receipt['after']==sha and receipt['tree']==tree)
    preflight=load('route118-review.json')
    need(preflight['exit']==0 and 'verified '+sha+' '+tree in preflight['output'])
    need(len(receipt['files'])==2 and all(f+' '+g in preflight['output'] for f,g in receipt['files']))
    jobs=load('calls.json')
    need(len(jobs)==16 and [(r['log'],r['rc']) for r in jobs if r['rc']] ==[('only-first.log',101)])
    logs={}
    for r in jobs:
        if 'projection' in r:
            b=read(r['log'])
            need(h(b)==r['projection'])
            logs[r['log'][:-4]]=b.decode()
        if r['cmd'][:2]==['cargo','test']:
            need(r['cmd'][2:10]==['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--test','route_hot'])
    need('error[E0373]' in logs['only-first'] and 'test result:' not in logs['only-first'])
    def catalog(key):
        x=[s[:-6] for s in logs[key].splitlines() if s.endswith(': test')]
        need(len(x)==len(set(x)))
        return set(x)
    def passed(key,n,ignored,filtered):
        s=logs[key]
        need(f'test result: ok. {n} passed; 0 failed; {ignored} ignored; 0 measured; {filtered} filtered out;' in s)
        blocks=re.split(r'^test (\S+) \.\.\. ',s,flags=re.M)
        winners={a for a,b in zip(blocks[1::2],blocks[2::2]) if 'ok' in b.splitlines()}
        need(len(winners)==n)
        return winners
    need(passed('suite-second',6,3,0)==catalog('list')-catalog('ignored'))
    need(passed('explicit',3,0,6)==catalog('ignored'))
    need(passed('only-second',1,0,8)=={'adopted::tcx1_route_fetches_one_changed_tensor_and_replays_rollback'})
    need(passed('baseline',1,0,7)=={'adopted::cached_route_replays_rollback_after_writer_exit'})
    views=[]
    for kind,n in [('baseline',1),('only-second',1),('suite-second',2)]:
        phase=rows(logs[kind],'ROLLBACK_RESTART')
        need(len(phase)==n)
        for v in phase:
            a,b=v['phases']
            need(a.pop('pid')!=b.pop('pid'))
            need(a['writer'] and not b['writer'])
            need(a['current_calls']==2 and b['current_calls']==1 and b['blocked_current']==b['history_calls']==1)
            need(all(a[k]==b[k]for k in ['tas1','score_sha256','tcv1']))
            need(h(bytes.fromhex(a['tas1']))=='4d58a18432b35fb39726f25215efbacf77e4fc82920b3d9fdb180885d9bb3986')
            need(v['distinct_predictions']==542 and v['distinct_scores']==1626 and not v['production_activation'])
            views.append(v)
    need(all(x==views[0] for x in views))
    [a,b]=rows(logs['only-second'],'TCX1_TRANSFER')+rows(logs['suite-second'],'TCX1_TRANSFER')
    need(a==b==dict(cached_after_shutdown=2,connections=1,downloaded=3159,preprovided_snapshot_bytes=2409,production_activation=False,recipe_bytes=618,response_bytes=3168,reused_rules=43,wan=False))
    return dict(commit=sha,tree=tree,compiler_failure_before_tests=101,listed=9,default=6,explicit=3,same_replay_without_process_ids=True,traffic=a,output_scores=views[0]['phases'][0]['score_sha256'],performance_claim=False)
if __name__=='__main__':
    s=json.dumps(main(),indent=2,sort_keys=True)+'\n'
    if sys.argv[1:]==['--check']:need(s.encode()==read('verified.json'))
    else:print(s,end='')
