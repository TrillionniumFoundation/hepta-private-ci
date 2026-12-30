"""Sequential dev, pre-feedback transfer and final scoring."""
from pathlib import Path
import sys,json,base64,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from observe import data,X,deploy
from slots import Child,parse,N
from editor import fit,execute,SCHEMES,consensus
from collections import Counter,defaultdict
import numpy as np
pack=X.pack
sha=X.sha
def save(file,obj):
    path=D/file
    t=pack(obj)+b'\n'
    if path.exists():assert path.read_bytes()==t,file
    else:
        with path.open('xb') as f:f.write(t)
def load(file):return json.loads((D/file).read_bytes())
def lock():
    pins=load('LOCK.json')
    for file,h in pins.items():assert sha((D/file).read_bytes())==h,file
    return sha(pack(pins))
def digest(y):return sha(np.asarray(y,dtype='<i8').tobytes())
def label(root,tag,data):return list(map(int,X.labels(root,tag,data[1])))
def prep(root,tag):
    names,obs,bits=data(root,tag)
    assert len(names)==N
    par=deploy.snapshot()
    before=[deploy.score(x,par) for x in obs]
    freeze=X.load('DEV.json' if tag=='dev' else 'BLIND.json')
    assert all(before) and digest(before)==freeze['readings']['continuous']['logits']
    return names,obs,bits,before
def commitment(D):
    names,obs,bits,before=D
    return dict(n=len(obs),signals=sha(pack(names)),features=sha(pack([obs,bits])),parent=digest(before))
def metrics(y,s,p,ids):
    loss=sum(y[i]>0 and p[i]>0 and s[i]<0 for i in ids)
    gain=sum(y[i]<0 and p[i]>0 and s[i]<0 for i in ids)
    correct=sum(y[i]>0 and s[i]>0 for i in ids)
    wrong=sum(y[i]<0 and s[i]>0 for i in ids)
    assert all(not s[i]>0 or p[i]>0 for i in ids)
    return dict(n=len(ids),correct=correct,wrong=wrong,lost=loss,averted=gain,utility=correct-4*wrong)
def freeze(D,children,rule):
    names,obs,bits,before=D
    values={}
    for k,child in children.items():
        y=[child.score(p,b) for p,b in zip(before,bits,strict=True)]
        assert y==[-abs(p) if execute(child.rows,b) else p for p,b in zip(before,bits,strict=True)]
        values[k]=y
    # Direct controls, no graph identities.
    idx=names.index('language.load.0')
    more=names.index('language.compete.0')
    values['uncovered']=[-abs(p) if b>>idx&1 else p for b,p in zip(bits,before)]
    values['better']=[-abs(p) if b>>more&1 else p for b,p in zip(bits,before)]
    values['exact']=[-abs(p) if (x,b) in rule else p for x,b,p in zip(obs,bits,before,strict=True)]
    return values,{k:digest(v) for k,v in values.items()}
def folds(D,y):
    names,obs,bits,before=D
    groups=sorted(set(o[2] for o in obs))
    positions={k:i%5 for i,k in enumerate(groups)}
    index=[positions[o[2]] for o in obs]
    plan=[]
    results={k:[0]*len(obs) for k in ('joint','single','triplet')}
    for j in range(5):
        train=[i for i,k in enumerate(index) if k!=j]
        test=[i for i,k in enumerate(index) if k==j]
        assert test and not set(obs[i][2] for i in train).intersection(obs[i][2] for i in test)
        state={}
        for scheme in results:
            child,summary=fit(*D,y,scheme,train)
            val=results[scheme]
            for i in test:val[i]=child.score(before[i],bits[i])
            state[scheme]=dict(weights=base64.b64encode(child.binary()).decode(),rows=len(child.rows),
                   test=metrics(y,val,before,test),fit=summary)
        plan.append(dict(fold=j,groups=len(set(obs[i][2] for i in test)),by_scheme=state))
    assert all(all(v) for v in results.values())
    return dict(groups=len(groups),plan=plan,total={k:metrics(y,val,before,range(len(obs))) for k,val in results.items()})
def dev(root):
    code=lock()
    D=prep(root,'dev')
    names,obs,bits,before=D
    y=label(root,'dev',D)
    children={}
    logs={}
    ids=range(len(y))
    for name in SCHEMES:children[name],logs[name]=fit(*D,y,name,ids)
    weights=dict(parent=deploy.RELEASE,arms={k:base64.b64encode(v.binary()).decode() for k,v in children.items()})
    rule=consensus(obs,bits,y)
    values,digests=freeze(D,children,rule)
    reports={k:metrics(y,v,before,ids) for k,v in values.items()}
    assert all(reports[k]['lost']==0 for k in list(SCHEMES)+['exact'])
    save('CHILDREN.json',weights)
    save('EDITS.json',logs)
    save('FOLDS.json',folds(D,y))
    release=dict(code=code,observe=commitment(D),rule=sha(pack(sorted(rule))),weights=sha(pack(weights)),
                 edits=sha(pack(logs)),folds=sha(pack(load('FOLDS.json'))),logits=digests,stats=reports)
    save('DEV.json',release)
    print('sealed dev',sha(pack(release)),len(children['joint'].rows),reports['joint'])
def family(names,bits):
    def cols(labels):
        mask=sum(1<<i for i,k in enumerate(names) if k.split('.')[0] in labels)
        return [b&mask for b in bits]
    return {k:cols(groups) for k,groups in [('raw',()),('views',('view',)),('paths',('graph',)),
       ('language',('language',)),('all',('view','graph','language'))]}
def certificate(dev,dev_y,dev_val,D,y,vals):
    # Post-only. No label or instance key from this diagnostic is used by the gate.
    names,obs,bits,before=D
    prior=family(names,dev[2])
    fresh=family(names,bits)
    tables={}
    baseline=set()
    for kind in prior:
        z={}
        votes=defaultdict(Counter)
        for o,v,t in zip(obs,fresh[kind],y):votes[o,v][t]+=1
        free=sum(min(v[-1],v[1]) for v in votes.values())
        for arm in ('parent','joint'):
            guards=defaultdict(Counter)
            for o,v,t,s in zip(dev[1],prior[kind],dev_y,dev_val[arm]):
                if t*s>0:guards[o,v][t]+=1
            impossible=sum(min(v[-1],v[1]) for v in guards.values())
            if impossible:
                z[arm]=dict(dev_min_forgetting=impossible)
                continue
            fixed={key:next(iter(v)) for key,v in guards.items()}
            missed=sum(v[1] for k,v in votes.items() if fixed.get(k)==-1)
            fixed_bad={i for i,(o,v,t) in enumerate(zip(obs,fresh[kind],y)) if fixed.get((o,v))==1 and t<0}
            if kind=='raw' and arm=='parent':
                baseline=fixed_bad
                assert len(baseline)==121
            if arm=='parent':assert fixed_bad<=baseline
            floor=len(fixed_bad)+missed+sum(min(v[-1],v[1]) for k,v in votes.items() if k not in fixed)
            z[arm]=dict(fixed_wrong=len(fixed_bad),forced_missed=missed,lower= floor,protected_classes=len(fixed))
        tables[kind]=dict(classes=len(votes),free=free,forced=z)
    old={x[2] for x in dev[1]}
    coarse=set(dev[1])
    new_combo=set(zip(dev[1],dev[2]))
    groups=dict(all=list(range(len(y))),prior_121=sorted(baseline),
          novel_events=[i for i,x in enumerate(obs) if x[2] not in old],
          novel_raw=[i for i,x in enumerate(obs) if x not in coarse],
          novel_augmented=[i for i,x in enumerate(obs) if (x,bits[i]) not in new_combo])
    return dict(floors=tables,metrics={k:{name:metrics(y,v,before,r) for name,v in vals.items()} for k,r in groups.items()})
def read_dev(root):
    locked=load('DEV.json')
    assert lock()==locked['code'] and sha(pack(load('FOLDS.json')))==locked['folds']
    assert sha(pack(load('EDITS.json')))==locked['edits']
    D=prep(root,'dev')
    assert commitment(D)==locked['observe']
    y=label(root,'dev',D)
    rule=consensus(D[1],D[2],y)
    assert sha(pack(sorted(rule)))==locked['rule']
    weights=load('CHILDREN.json')
    assert sha(pack(weights))==locked['weights'] and weights['parent']==deploy.RELEASE
    children={k:parse(base64.b64decode(v,validate=True)) for k,v in weights['arms'].items()}
    values,digests=freeze(D,children,rule)
    assert digests==locked['logits']
    return locked,D,y,rule,children,values
def transfer(root,score):
    locked,prior,old_y,rule,children,dev_values=read_dev(root)
    D=prep(root,'new')
    assert D[0]==prior[0]
    vals,digests=freeze(D,children,rule)
    packet=dict(dev=sha(pack(locked)),observe=commitment(D),logits=digests)
    if not score:
        save('BLIND.json',packet)
        print('sealed transfer',sha(pack(packet)))
        return
    assert packet==load('BLIND.json')
    y=label(root,'new',D)
    result=certificate(prior,old_y,dev_values,D,y,vals)
    save('TRANSFER.json',dict(sealed=sha(pack(packet)),**result))
    print('score',sha(pack(result)))
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise ValueError('keep assertions')
    root=Path(sys.argv[2]).resolve()
    assert sys.argv[1] in ('dev','blind','score')
    if sys.argv[1]=='dev':dev(root)
    else:transfer(root,sys.argv[1]=='score')
