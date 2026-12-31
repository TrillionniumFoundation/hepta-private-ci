"""Post-score diagnostics of frozen SQA arms. Only aggregate output.
All history-dependent predictions in the oracle are from their own chronological
replay. Selecting among them after seeing the key is never a deployable result.
"""
from pathlib import Path
import sys,json,hashlib,collections
from fractions import Fraction
from math import comb

SEAL='76d9320c963d76124b1f45623878a8bda2365d57103b83336ef33922197102fa'
TRAIN='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
def fixed(path,h):
    b=Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest()!=h:raise ValueError('file identity')
    return b
def load(path,h):
    return [json.loads(a)for a in fixed(path,h).splitlines()]
def text(t):return json.dumps(t,ensure_ascii=False,separators=(',',':'))
def cells(y):return frozenset(tuple(s)for s in y)
def axes(y):return frozenset(r for r,c in y),frozenset(c for r,c in y)
def rectangle(y):
    a,b=axes(y)
    return len(a)*len(b)==len(y)
def exact(ds):
    vals=list(ds);v=[abs(a)for a in vals if a]
    b=collections.Counter({0:1})
    for n in v:
        p=collections.Counter()
        for k,c in b.items():
            p[k+n]+=c;p[k-n]+=c
        b=p
    assert sum(b.values())==2**len(v)
    tail=sum(c for k,c in b.items()if abs(k)>=abs(sum(vals)))
    w=sum(x>0 for x in vals);l=sum(x<0 for x in vals)
    both=2*sum(comb(w+l,i)for i in range(min(w,l)+1))
    return dict(gain=sum(max(0,n)for n in vals),loss=sum(max(0,-n)for n in vals),net=sum(vals),
        wins=w,losses=l,ties=len(vals)-w-l,magnitude_p=str(Fraction(tail,2**len(v))),
        sign_p=str(min(1,Fraction(both,2**len(v)))))
def safe_case(row):
    t,q,truth,guess=row
    assert len(q)==len(truth)and all(len(s)==len(q)for s in guess.values())
    for y in [truth,*guess.values()]:
        assert all(all(0<=i<len(t)-1 and 0<=j<len(t[0])for i,j in turn)for turn in y)
def rows(ref,cfg):
    out=[]
    for x,y in zip(ref['panels'],cfg['panels'],strict=True):
        for k in x:assert x[k]==y[k]
        obs=load(Path(y['data'])/'input.jsonl',x['input_sha256'])
        seen={k:load(y['arms'][k],h)for k,h in x['sha256'].items()}
        labels=load(Path(y['data'])/'key.jsonl',x['key_sha256'])
        assert all(len(z)==len(obs)==len(labels)==x['sessions']for z in seen.values())
        part=[]
        for i,((t,q),answer)in enumerate(zip(obs,labels,strict=True)):
            a=(t,q,tuple(map(cells,answer)),{k:tuple(map(cells,z[i]))for k,z in seen.items()})
            safe_case(a);part.append(a)
        out.append(part)
    return out
def analysis(dataset,train,words):
    group=collections.defaultdict(collections.Counter)
    def put(labels,t,d):
        for k in labels:group[k][t]+=d
    a=collections.Counter();tables=set()
    gen=['seed']+['g'+str(i)for i in range(1,7)]
    seq=collections.defaultdict(collections.Counter)
    for table,q,key,arms in dataset:
        t=text(table);novel=t not in train;tables.add(t)
        flags=['all']
        if novel:flags.append('unseen_table')
        if all(x not in words for x in q):flags.append('all_unseen_questions')
        if novel and len(flags)==3:flags.append('both_unseen')
        a['dialogs']+=1;a['turns']+=len(q)
        for f in flags:
            a[f+'_dialogs']+=1;a[f+'_turns']+=len(q)
        same={k:s==key for k,s in arms.items()}
        a['one_of_34_dialogs']+=any(same.values())
        a['one_of_7_dialogs']+=any(same[k]for k in gen)
        a['distinct_dialog_outputs_total']+=len(set(arms.values()))
        put(flags,t,int(same['g6'])-int(same['seed']))
        good=collections.Counter()
        for j,y in enumerate(key):
            seq[t,tuple(q[:j+1])][y]+=1
            allset={s[j]for s in arms.values()};gset={arms[k][j]for k in gen}
            a['distinct_outputs_total']+=len(allset)
            a['unanimous']+=len(allset)==1
            a['unanimous_wrong']+=len(allset)==1 and y not in allset
            a['any_nonrectangular_predicted']+=any(not rectangle(v)for v in allset)
            a['nonrectangular_labels']+=not rectangle(y)
            r,c=axes(y)
            rr,cc=zip(*(axes(s)for s in allset))
            ok=dict(any34=y in allset,any7=y in gset,row=r in rr,column=c in cc,
                   recombined=rectangle(y)and r in rr and c in cc,
                   coordinate_union=y.issubset(frozenset().union(*allset)))
            local=[k for k,v in ok.items()if v]
            good.update(local)
            for k in local:a[k+'_turns']+=1
            if y not in allset:
                a['missed_by_all']+=1
                a['axes_miss_'+str(int(r not in rr))+str(int(c not in cc))]+=1
                a['no_coordinate_overlap']+=all(not (z&y)for z in allset)
            for i,k in enumerate(gen[1:]):
                if arms[k][j]!=y and arms[gen[i]][j]==y:a['temporary_or_final_losses']+=1
        for k,v in good.items():a[k+'_dialogs']+=v==len(q)
    a['tables']=len(tables)
    a['prefix_collision_lower_bound']=sum(sum(d.values())-max(d.values())for d in seq.values())
    assert a['any34_turns']+a['missed_by_all']==a['turns']
    return dict(counts=a,signs={k:exact(d.values())for k,d in group.items()})
def run(seal,cfg):
    r=json.loads(fixed(seal,SEAL))
    c=json.loads(Path(cfg).read_bytes())
    train=set();words=set()
    for t,q in load(Path(c['train'])/'input.jsonl',TRAIN):
        train.add(text(t));words.update(q)
    a,b=rows(r,c)
    return {k:analysis(d,train,words)for k,d in [('dev',a),('test',b),('combined',a+b)]}
if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
