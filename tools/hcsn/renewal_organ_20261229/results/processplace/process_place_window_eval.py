"""Post-prediction evaluation on the fixed training projection, Python >=3.10."""
import hashlib,os,sys,json
from collections import Counter
from pathlib import Path
from process_place_window import predict as proposal
MODES=['local']+[f"{m}{i}"for i in range(4)for m in ('bounded','own','swapped','shift')]
def predict(row,m):
    return proposal(row,'local') if m=='local' else proposal(row,m[:-1],int(m[-1]))
from propara_score import eval_arm,norm
from propara_grid import grid,sha,check,write,jsonb

LEASE='357fcbd39cd40b99e101816046ba42a0eb6ac7106b60eaaa4d01f3bf08d067bf'
SHORT='51576898b633756d8da5cf910d9f6c809b2df360ed5317d3208fcb29e584d8fb'
LOCK='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
MODEL='40947fca805916b16c8c9e7b870a74aaabe64acdeca14b492008876000cbd7c7'
PAIRS=[f"bounded{i}/"+b for i in range(4)for b in ('local',f'own{i}',f'swapped{i}',f'shift{i}')]+[f'bounded{i}/bounded{i-1}'for i in range(1,4)]
def test(a,b):
    p=Counter()
    for u,v in zip(a,b,strict=True):
        d=0
        for i,j in zip(u,v,strict=True):
            p['gain']+=int(i and not j)
            p['loss']+=int(j and not i)
            p['both']+=int(i and j)
            p['n']+=1
            d+=int(i)-int(j)
        p['better']+=d>0;p['worse']+=d<0;p['tied']+=d==0
    return p

def region(ss,t,y):
    if y in ('-','?'):return 'absent' if y=='-' else 'unknown'
    if y in ss[t-1]:return 'current'
    if any(y in s for s in ss[:t-1]):return 'prior'
    if any(y in s for s in ss[t:]):return 'future'
    return 'unwritten'

def run(train):
    raw=Path(train).read_bytes()
    check(sha(raw)==LOCK,"training")
    check(sha(Path(__file__).with_name("process_place.py").read_bytes())==MODEL,"weights")
    check(sha(Path(__file__).with_name("process_place_bounded.py").read_bytes())==LEASE,"gate")
    check(sha(Path(__file__).with_name("process_place_window.py").read_bytes())==SHORT,"window")
    rows=list(map(json.loads,raw.splitlines()))
    order=list(enumerate([dict(sentence_texts=d['sentence_texts'],participants=d['participants'])for d in rows]))
    preds={m:[predict(r,m)for _,r in order]for m in MODES}
    check(all(grid(r,x)for group in preds.values()for (_,r),x in zip(order,group,strict=True)),"shape")
    truth=[r['states']for r in rows]
    H={};summary={}
    for m,x in preds.items():
        H[m],summary[m]=eval_arm(order,x,truth)
        summary[m]['output_sha256']=sha(b''.join(jsonb(t)for t in x))
    comp={}
    for p in PAIRS:
        a,b=p.split('/')
        comp[p]={k:test(H[a][k],H[b][k])for k in H[a]}
    # All grouping criteria below use reference states after prediction only.
    strata={}
    for i,r in order:
        ss=list(map(norm,r['sentence_texts']));target=[[norm(v)for v in z]for z in truth[i]]
        for j,T in enumerate(target):
            for t,y in enumerate(T[1:],1):
                site=region(ss,t,y)
                other=[u[t-1] for k,u in enumerate(target)if k!=j]
                names=['all',site,'stable' if T[t-1]==y else 'change']
                if y not in ('?','-'):
                    names+=['named']
                    if site=='prior':
                        names+=['prior_same' if y==T[t-1] else 'prior_cross' if y in other else 'prior_other']
                        if y in other:names.append('prior_any_cross')
                z={m:norm(g[i][j][t])for m,g in preds.items()}
                if z['bounded1']!=z['own1']:
                    names+=['bounded1_changes_own1']
                    if t>1 and z['bounded1']==norm(preds['bounded1'][i][j][t-1]) and z['own1']==norm(preds['own1'][i][j][t-1]):
                        names+=['retained_difference']
                for key in names:
                    entry=strata.setdefault(key,dict(n=0,hits=Counter(),pairs={p:Counter()for p in PAIRS}))
                    entry['n']+=1
                    for m,val in z.items():entry['hits'][m]+=int(y==val)
                    for p in PAIRS:
                        a,b=p.split('/');c=entry['pairs'][p]
                        c['changed']+=z[a]!=z[b]
                        c['gain']+=z[a]==y and z[b]!=y
                        c['loss']+=z[a]!=y and z[b]==y
                        c['both_wrong_changed']+=z[a]!=z[b] and y not in (z[a],z[b])
    for m in MODES:
        check(strata['all']['hits'][m]==summary[m]['scores']['post']['correct'],"metric agreement")
    for p in PAIRS:
        for q in ('gain','loss'):
            check(strata['all']['pairs'][p][q]==comp[p]['post'][q],"paired totals")
    for x in strata.values():
        for p,k in x['pairs'].items():
            a,b=p.split('/')
            check(k['changed']==k['gain']+k['loss']+k['both_wrong_changed'] and
                  x['hits'][a]-x['hits'][b]==k['gain']-k['loss'],"stratum partition")
    return dict(scope='training projection only, descriptive, no blind data',train=LOCK,
                model=MODEL,gate=LEASE,window=SHORT,paragraphs=len(rows),arms=summary,comparisons=comp,strata=strata)
if __name__=="__main__":
    os.umask(0o077)
    print(write(Path(sys.argv[2]),jsonb(run(sys.argv[1]))))
