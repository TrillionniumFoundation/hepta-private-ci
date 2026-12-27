"""Audit first-pass normalized scores in MoreiraP12/OpenWSP, v8."""
from pathlib import Path
import json,sys,itertools
from collections import defaultdict,Counter
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parent
REV='e2e6ba0828730b006d80764fe922c226f7729013'
HASHES=dict(paper_v8="6940a112505158d5b9b9199467a6cf9eedd59e7d92fcddddbc34b2516b4e0b4c",
            v8_leaderboard="7c9ff887d6605f51b6a7f6e9f2ec15382de2cba62d94b00cf7e4ece89894ff15")
# Table S25(a) Sol column, rounded to one decimal, in W4 / W5 task order
SOL=[100,99.7,100,100,98.9,0,63.4,89.6,99.9,86.9,0,100,70.5,82.1]
def read(base,key):
    raw=(base/'results'/(key+'.json')).read_bytes()
    assert sha256(raw).hexdigest()==HASHES[key]
    return json.loads(raw)
def stable(x):
    if isinstance(x,dict):return {k:stable(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [stable(v) for v in x]
    if isinstance(x,(float,np.floating)):return round(float(x),8)
    if isinstance(x,np.integer):return int(x)
    return x
def mean(x):return float(np.mean(list(x)))
def group(values,names):
    h=defaultdict(list)
    for k,v in zip(names,values,strict=True):h[k].append(v)
    return h
def equal(values,names):return mean(map(mean,group(values,names).values()))
def signflip(vals,keys=None):
    # Statistic is the total across tasks, even when flipping whole groups.
    z=list(vals) if keys is None else list(map(sum,group(vals,keys).values()))
    assert 0<len(z)<=14
    target=abs(sum(z))
    return sum(abs(sum(v*s for v,s in zip(z,b)))>=target-1.e-9 for b in itertools.product([-1,1],repeat=len(z)))/2**len(z)
def paired(x,y,tests=False):
    z=np.asarray(x)-np.asarray(y)
    assert z.ndim==1 and z.size
    out=dict(n=len(x),x=mean(x),y=mean(y),gain=mean(z),median=np.median(z),
       wins=(z>0).sum(),ties=(z==0).sum(),losses=(z<0).sum())
    if tests:out['flip']=signflip(z)
    return out
def interval(values,names):
    # Sample tasks as blocks. Each selected task contributes all of its cells.
    d=list(group(values,names).values())
    rng=np.random.default_rng(333127)
    ids=rng.integers(len(d),size=(5000,len(d)))
    z=np.asarray(list(map(sum,d)))[ids].sum(1)/np.asarray(list(map(len,d)))[ids].sum(1)
    return np.quantile(z,[.025,.975]).tolist()
def lookup(q):return q['item']+'|'+q['level']
def cases(p):
    by=defaultdict(list)
    for q in p['cells']:by[q['item']].append(q)
    assert len(by)==145 and len({lookup(q) for q in p['cells']})==168
    buckets=defaultdict(list)
    for k,g in by.items():
        if len(g)==1:continue
        assert len(g)==2 and {t['level'] for t in g} in [{'full','weights'},{'internals','weights'}]
        high,low=sorted(g,key=lambda q:q['level']=='weights')
        target='attention' if high['level']=='internals' else high['group']
        buckets[target].append((high,low))
    assert {k:len(v) for k,v in buckets.items()}=={'edit':14,'read':5,'attention':4}
    return buckets
def edits(model,pairs,idx=0):
    def v(q):return model['scores'][lookup(q)][idx]
    out={}
    for name,zz in pairs.items():
        a,b=[v(i) for i,j in zz],[v(j) for i,j in zz]
        d=paired(a,b,True)
        if name=='edit':
            labels=[i['item'].split('_')[0] for i,j in zz]
            assert Counter(labels)=={'W4':5,'W4c':2,'W4m':2,'W4l':2,'W5':3}
            diff=np.subtract(a,b)
            d.update(cluster_flip=signflip(diff,labels),by_group={k:mean(y) for k,y in group(diff,labels).items()},
             family_gain=equal(diff,labels),
             leave_one_range=[(diff.sum()-f)/13 for f in [max(diff),min(diff)]])
        out[name]=d
    return out
def compare_runs(model,pairs):
    p=pairs['edit']
    def a(k,n):return np.array([model['scores'][lookup(z[k])][n] for z in p])
    u,v=a(0,0),a(1,0)
    x,y=a(0,1),a(1,1)
    f=np.sign(u-v);g=np.sign(x-y)
    return dict(first=mean(u-v),second=mean(x-y),reversed=sum(f*g<0),same_sign=sum(f==g),
       repeat_abs_full=mean(abs(x-u)),repeat_abs_weights=mean(abs(y-v)),difference_abs=mean(abs((u-v)-(x-y))))
def skill_study(model,cells):
    def v(q):return model['scores'][lookup(q)][0]
    items=[q for q in cells if q['group']=='skill']
    lookup0={(q['item'].split('__')[0],q['variant']):q for q in items}
    assert len(lookup0)==len(items)
    out={}
    for kind in sorted(set(q['variant'] for q in items)-{'main'}):
        origin=[k for k,v in lookup0 if v==kind]
        out[kind]=paired([v(lookup0[k,kind]) for k in origin],[v(lookup0[k,'main']) for k in origin])
    m=[q for q in items if q['variant']=='main']
    out.update(main_n=len(m),main=mean(map(v,m)),by_source={k:mean(h) for k,h in
           group(list(map(v,m)),[q['skill_group'] for q in m]).items()})
    return out
def profile(m,cells,pairs,l):
    scores=[m['scores'][lookup(c)][0] for c in cells]
    assert min(scores)>=-1.e-9 and max(scores)<=100+1.e-9
    val=mean(scores)
    assert abs(val-m['index'])<1.e-8
    multi=mean(mean(x for x in m['scores'][lookup(c)] if x is not None) for c in cells)
    assert abs(multi-m['mean_of_passes']['index'])<1.e-8
    residual=l['index']*l['coverage']/168-multi
    board=dict(index=l['index'],passes=l['passes'],multiple=multi,coverage=l['coverage'],
        refusals=l['refused'],first_diff=l['index']-val,adjusted_residual=residual)
    if abs(residual)>1.e-8:
        board['compatible_single_omitted_zero']=sum(len(v)==2 and None not in v and 0 in v and
           abs(sum(v)-336*residual)<1.e-7 for v in m['scores'].values())
    names=[q['item'] for q in cells]
    classes=[q['class'] for q in cells]
    gr=[q['group'] for q in cells]
    item=group(scores,names)
    parts={k:mean(v) for k,v in group(scores,gr).items()}
    for k,v in parts.items():
        assert abs(v-m['sub'][k]['index'])<1.e-8
    for k,v in group(scores,classes).items():assert abs(mean(v)-m['per_class'][k])<1.e-8
    z=dict(index=val,leaderboard=board,groups=parts,group_equal=mean(parts.values()),class_equal=equal(scores,classes),
           task_equal=equal(scores,names),cluster_ci=interval(scores,names),
           paired=edits(m,pairs),skills=skill_study(m,cells))
    if all(m['scores'][lookup(q)][1] is not None for q in cells):z.update(repeat=compare_runs(m,pairs))
    return z
def link(pairs,m):
    sys.path.insert(0,str(ROOT.parent/'fwsp_study'))
    import paired as table
    names=[q['item'] for q,_ in pairs['edit']]
    assert names==sorted(names) and names[0]=='W4_assoc_0' and names[-1]=='W5_phrase_2'
    raw=[m['scores'][lookup(q)][0] for q,_ in pairs['edit']]
    other=[m['scores'][lookup(q)][0] for _,q in pairs['edit']]
    assert list(np.round(raw,1))==SOL
    fwsp=[v+d[0]/100 for d,v in zip(table.DELTA,SOL,strict=True)]
    return dict(full=paired(fwsp,raw,True),weights_different_access=paired(fwsp,other),
       full_with_sparse=paired(fwsp+[5.13],raw+[m['scores']['W2_sparse_transplant|full'][0]]),
       largest_rounding_error=max(abs(np.subtract(raw,SOL))))
def audit(base):
    p=read(base,'paper_v8');l=read(base,'v8_leaderboard')
    board={m['id']:m for m in l['models']}
    assert p['core_cells']==l['core_cells']==168 and p['items']==l['items']==152
    assert {m['id'] for m in p['models']}==set(board)
    pairs=cases(p)
    agg={m['id']:profile(m,p['cells'],pairs,board[m['id']]) for m in p['models'] if m['complete']}
    omitted={m['id']:m['coverage'] for m in p['models'] if not m['complete']}
    assert len(agg)==14 and len(omitted)==1
    sol=next(m for m in p['models'] if m['id']=='gpt-6.1-sol')
    return stable(dict(rev=REV,inputs=HASHES,coverage=168*len(agg),models=agg,
           source=sha256(Path(__file__).read_bytes()).hexdigest(),incomplete=omitted,
           fwsp=link(pairs,sol)))
if __name__=='__main__':
    if not __debug__:raise ValueError('verification required')
    r=audit(Path(sys.argv[1]))
    data=(json.dumps(r,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    dest=ROOT/'report.json'
    if dest.exists():assert dest.read_bytes()==data
    else:
        with dest.open('xb') as f:f.write(data)
    print(len(data),sha256(data).hexdigest())
    print(r['fwsp']);print(r['models']['gpt-6.1-sol'])
