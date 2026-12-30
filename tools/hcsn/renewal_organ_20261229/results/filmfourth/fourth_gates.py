"""Apply the frozen fourth-panel tests and decompose the errors using published aggregates."""
from pathlib import Path
import json,hashlib,sys
PIN='d523762f8c310446b62cd5e360fea62265c13b6cb4c73ffbf7554019a9efaba7'
def need(c):
    if not c:raise ValueError('fourth protocol')
def evaluate(src):
    b=src.read_bytes()
    need(hashlib.sha256(b).hexdigest()==PIN)
    s=json.loads(b)
    A=s['arms']
    C=s['comparisons']
    H=['1-hop','2-hop','3-hop']
    def gain(t):
        p=C['spanlocal_vs_'+t]
        e=p['all']
        strict=[e[k][1]>e[k][0]for k in ('joint','exact')]+[e['f1'][2]>0]
        exact=[p[h]['exact'][1]-p[h]['exact'][0]for h in H]
        return dict(strict=strict,exact_delta=exact,passed=all(strict)and min(exact)>=0)
    def loss(x,y):
        pairs=C[y+'_vs_'+x]
        delta={k:pairs['all'][k]for k in ('joint','exact')}
        prior={k:pairs['old'][k]for k in delta}
        for part in (delta,prior):
            need(all(a+c==b+d for a,b,c,d in part.values()))
        return dict(all=delta,old=prior,old_kept=all(v[-1]==0 for v in prior.values()),
                   strict_no_loss=all(b>a and d==0 for a,b,c,d in delta.values()))
    sequence=['spanroot','span1','span2','span3','spanlocal']
    steps=[loss(i,j)for i,j in zip(sequence,sequence[1:])]
    def error(k):
        r=A['spanlocal'][k]
        official=r['controls']['official'][0]
        n=r['n']
        need(r['graph_set']==n and r['exact']==r['triple'])
        # Joint failures and correct-graph/reference disagreements exhaust wrong answers.
        mismatch=r['joint']-r['triple']
        need(n-official==mismatch)
        ans=dict(n=n,wrong_subject_only=r['route']-r['joint'],
                 wrong_route_only=r['topic']-r['joint'],
                 wrong_both=n-r['topic']-r['route']+r['joint'],
                 joint_graph_disagreement=mismatch,exact=r['exact'])
        need(sum(ans.values())==2*n and min(ans.values())>=0)
        return ans
    return dict(score=PIN,gates={k:gain(k)for k in ('baseguard','basefull','spanraw','spanroot','spanfull','spanguard')},
       retention=loss('spanroot','spanlocal'),steps=steps,all_steps=all(t['strict_no_loss'] for t in steps),
       old_steps=all(t['old_kept']for t in steps),diagnosis={k:error(k)for k in ['all']+H})
if __name__=='__main__':print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=1))
