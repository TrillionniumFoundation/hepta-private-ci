"""Frozen confirmation. Same assignment on both prior-book slots and new authors."""
from select2 import *
import math
from math import comb

METHODS=('edited','wrong','absent','frozen','initial_mix','initial_unit','root','direct','conservative','near_curve')
QUERIES=(0,32,128,256)
STOPS=(256.,64.,8.,4.,2.)
check(tuple(CURVES[2])==STOPS,'the selected curve')


def score(p,analytic,byte_only,obs):
    common=probability(p,obs,STOPS,None,0)
    correct=probability(p,obs,STOPS,EDITABLE[0],1)
    wrong=probability(p,obs,STOPS,EDITABLE[0],2)
    old=trajectory(np.stack([p,analytic]),obs)[0][0]
    root=probability(byte_only,obs,STOPS,EDITABLE[0],1)
    direct=probability(analytic,obs,STOPS,EDITABLE[0],1)
    v=probability(p,obs,STOPS,EDITABLE[1],1)
    near=probability(p,obs,CURVES[1],EDITABLE[0],1)
    loss=np.stack([-np.log(correct),-np.log(wrong),-np.log(common),-np.log(p),
                   old[...,0],old[...,3],-np.log(root),-np.log(direct),-np.log(v),-np.log(near)],axis=-1)
    check(np.isfinite(loss).all() and loss.min()>=0,'loss')
    return np.stack([loss[:,j:j+64,:].mean(axis=1) for j in QUERIES]+[loss.mean(axis=1)],axis=1)


def book(b,folder,third,models):
    data=(folder/b['file']).read_bytes()
    check(sha(data)==b['sha256'] and len(data)==b['bytes'],'identity')
    rows=[data[k:k+WIDTH] for k in offsets(b,third)]
    n=128 if third else 48
    check(len(rows)==n and all(len(row)==WIDTH for row in rows),'shape')
    pe=[Prefix(row[:64]) for row in rows]
    x=[row[64:] for row in rows]
    obs=np.stack([evidence((pe[i],pe[i-1]),q) for i,q in enumerate(x)]).astype('d')
    t=np.array([list(s[1:]) for s in x],dtype='u1')
    raw=np.array([list(s[:-1]) for s in x],dtype='u1')
    scores=[]
    for f,physical,direct,_ in models:
        keys=np.stack([f.encode(a[:-1]) for a in x])
        scores.append(score(physical[keys,t],direct[keys,t],physical[raw,t],obs))
    return np.stack(scores),dict(id=b['id'],positions=offsets(b,third),
              same_prefixes=sum(r[:64]==rows[i-1][:64] for i,r in enumerate(rows)),
              unique=len(set(rows)))


def paired(x,y):
    d=y-x
    n=len(d)
    wins=int((d>0).sum())
    losses=int((d<0).sum())
    min_loo=float(((d.sum()-d)/(n-1)).min())
    sig=min(1.,2*sum(comb(wins+losses,k) for k in range(min(wins,losses)+1))/2**(wins+losses))
    return dict(mean=float(y.mean()),gain=float(d.mean()),wins=wins,losses=losses,
                p=sig,lowest_loo=min_loo,
                passed=bool(wins>=math.ceil(.75*n) and min_loo>0 and d.mean()>.0001))


def describe(a):
    check(a.ndim==5 and 15<=a.shape[0]<=21 and a.shape[1]==3 and a.shape[2] in (48,128)
          and a.shape[3:]==(5,len(METHODS)) and np.all(np.isfinite(a)) and a.min()>=0,'panel')
    scores=a.mean(axis=2)
    report={}
    for i,size in enumerate(SIZES):
        report[size]={}
        for j,k in enumerate(['0','32','128','256','all']):
            v=scores[:,i,j,:]
            report[size][k]={m:paired(v[:,0],v[:,c]) for c,m in enumerate(METHODS)}
    result=report['0.1B']
    main=all(result['256'][arm]['passed'] for arm in ('frozen','wrong','absent','initial_unit'))
    whole=all(result['all'][arm]['passed'] for arm in ('frozen','initial_mix','initial_unit'))
    return dict(primary=main,whole=whole,arms=report)


def evaluate(entries,folder,out,third):
    check(15<=len(entries)<=21 and len({d['id'] for d in entries})==len(entries),'roster')
    dev=BOOKS+json.loads((ROOT.parent/'causal_books_20261229/SOURCES.json').read_bytes())['books']
    if third:
        for k in ('author','id','sha256'):
            check(not {b[k] for b in dev}&{b[k] for b in entries},'previous author or work')
    else:
        check(entries==BOOKS and json.loads((HERE/'positions.json').read_bytes())==
              {b['id']:offsets(b,False) for b in entries},'selection')
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        models=[parent(size,op) for size in SIZES]
    panel=[]
    records=[]
    for b in entries:
        v,r=book(b,folder,third,models)
        panel.append(v)
        records.append(r)
        print(len(records),flush=True,file=sys.stderr)
    a=np.stack(panel)
    n=(len(entries)+2)//3
    for j in range(n):
        with (out/f'loss-{j:02}.npz').open('xb') as f:np.savez_compressed(f,loss=a[j*3:j*3+3])
    report=dict(**describe(a),native=op.report,third=third,methods=METHODS,sizes=SIZES,
                records=records,shape=a.shape,parts=n,loss=digest(a),actions=0,
                models=[m[-1] for m in models])
    with (out/'report.json').open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
    print(report['primary'],report['whole'],report['arms']['0.1B']['256'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--third-roster',type=Path)
    a=p.parse_args()
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,name=line.split()
        check(sha((HERE/name).read_bytes())==h,name)
    roster=BOOKS if not a.third_roster else json.loads(a.third_roster.read_bytes())['books']
    evaluate(roster,a.folder,a.output,bool(a.third_roster))
