"""Apply the frozen sixth-panel tests and decompose the errors using published aggregates."""
from pathlib import Path
import json,hashlib,sys
PIN='5dcab5cb7a8a19833199c09a3e70115bd6232c1c8bede64d5f7b6a43667bee99'
def need(c):
    if not c:raise ValueError('sixth protocol')
def evaluate(src):
    b=src.read_bytes()
    need(hashlib.sha256(b).hexdigest()==PIN)
    s=json.loads(b)
    need(s['seal']=='2fa08fa2525108b7156f60bf99135f5349e5b13f08d4de0661f42d9c05755f7b')
    need(s['program']=='63acb140ff1289d3ecfe0b6ce88c4d26be50c48fe2bfa0aebb81ee67743f7ccd')
    A=s['arms']
    C=s['comparisons']
    H=['1-hop','2-hop','3-hop']
    def gain(t):
        p=C['self5_vs_'+t]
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
    sequence=['parent']+['self'+str(k)for k in range(1,6)]
    steps=[loss(i,j)for i,j in zip(sequence,sequence[1:])]
    def error(k):
        r=A['self5'][k]
        official=r['controls']['official'][0]
        n=r['n']
        need(r['graph_set']==n and r['graph_order']==n)
        mismatch=r['joint']-r['triple']
        need(0<=mismatch<=n-official)
        ans=dict(n=n,wrong_subject_only=r['route']-r['joint'],
                 wrong_route_only=r['topic']-r['joint'],
                 wrong_both=n-r['topic']-r['route']+r['joint'],
                 joint_graph_disagreement=mismatch,triple=r['triple'])
        need(sum(ans.values())==2*n and min(ans.values())>=0)
        ans.update(exact=r['exact'],exact_without_joint=r['exact']-r['triple'],
                   topic_missing_top10=n-r['top10'],topic_in_top10_lost=r['top10']-r['topic'])
        need(min(ans.values())>=0)
        return ans
    need(len(A)==11 and len(C)==11 and all(a['all']['n']==768 for a in A.values()))
    return dict(score=PIN,gates={k:gain(k)for k in ('parent','raw')},
       retention=loss('parent','self5'),steps=steps,all_steps=all(t['strict_no_loss'] for t in steps),
       old_steps=all(t['old_kept']for t in steps),diagnosis={k:error(k)for k in ['all','old','additional']+H})
if __name__=='__main__':print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=1))
