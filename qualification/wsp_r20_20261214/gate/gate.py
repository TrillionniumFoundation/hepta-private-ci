"""Fixed PRICE readouts, only fitting inputs can affect gate parameters and Bellman law."""
import json,csv,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'price'),str(HERE.parent/'utility')]
from route import Circuit, SCALE, np, softmax, Pairs
import law,replay

VEC=np.array([-4,-4,-2,0,2,4,4],float)
MID=np.array([0,0,1,1,1,0,0],float)
SOLVERS=('frozen','zero','refit')
def setup(path):
    d=law.load(path/'R13/control/sample.npz')
    c=Circuit(path)
    a=c.a
    assert np.array_equal(d['Y_t'][d['Y_ix']]//law.DAY,a.day)
    np.testing.assert_allclose(d['Y_z'],a.z0,atol=1e-6,rtol=0)
    t=(HERE.parent/'price/results/comparison.csv').read_bytes()
    assert hashlib.sha256(t).hexdigest()=='64ee49495ea7dbe7c14ae0044422c582bc64b330f258d7021eec3669d6fc63c2'
    pins={row['arm']:row['hash'] for row in csv.DictReader(t.decode().splitlines())}
    s,v=c.proposal(7,True)
    images=dict(parent=a.zp,source=a.z0,quarter=a.z0/4,eighth=a.z0/8)
    for name,b in [('keep8',v),('keep8_adam_pair',c.adam(s,True,'pair'))]:
        z,meta=c.physical(SCALE,s,b)
        assert meta['hash']==pins[name] and meta['words']==8
        images[name]=z
    assert c.nundo==2
    assert c.fit.sum()==79 and c.dev.sum()==37 and c.tst.sum()==232
    assert np.array_equal(c.fit,d['Y_ix']<80)
    assert np.max(abs(d['M'].clip(-4,4)-VEC))==0
    assert np.array_equal(np.unique(d['Y_t']//law.DAY),a.days)
    assert np.array_equal(d['Y_t']//law.DAY,np.repeat(a.days,40))
    assert np.isfinite(d['Y_cost']).all() and not np.isinf(d['Y_pay']).any()
    return d,c,images

def table(prob,cost,v):
    # v shape [3], [n,3] or [1,3], use the direct seven-class definition
    y=np.broadcast_to(v,(len(cost),3))*law.G
    scores=[y[:,1:]]
    for sign in (1,-1):
        u=(sign*np.array([-13.,-6,-2,0,2,6,13])-cost[:,None,None]+y[:,:2,None]).clip(-4,4)
        scores.append(np.einsum('ibj,ij->ib',u,prob))
    return np.stack(scores,axis=2)

def solve(p,x):
    # continuation immediately AFTER the current decision
    v=np.zeros((4,3))
    for t in (2,1,0):
        v[t,1:]=table(p,x,v[t+1]).max(2).mean(0)
    assert (np.diff(v,axis=1)>=-1.e-12).all() and np.min(v)>=0
    return v

def decisions(p,cost,ix,v,n):
    assert len(ix)==len(cost)==len(p)
    sc=table(p,cost,v[ix%4])
    idx=sc.argmax(2)
    action=np.zeros(n,dtype=int)
    tab=np.zeros((n,3),int)
    tab[ix,1:]=np.array([0,1,-1])[idx]
    b=np.full(n//4,2)
    for j in range(4):
        a=tab[np.arange(j,n,4),b]
        action[j::4]=a
        b-=abs(a)
    assert np.min(b)>=0
    return action,tab

def center(b,p,a):
    # keep central probability fixed, move tail mass to centre expected direction
    D=-(a*(p@VEC).mean()+b@VEC)/8
    def change(j,k):
        b[j]-=k*b[j]/sum(b[j])
    src,dst=(np.array([0,1]),5) if D>=0 else (np.array([5,6]),1)
    if abs(D)>=sum(b[src]):return None
    change(src,abs(D))
    b[dst]+=abs(D)
    assert min(b)>=0 and abs(b@VEC+a*(p@VEC).mean())<1e-12
    return b

def menu(p,x,ix,b0,a0,prior,v):
    anchor=b0/b0.sum()
    sym=(anchor+anchor[::-1])/2
    yield 'v8',b0,a0
    yield 'mirror',b0[::-1],a0
    yield 'sym',sym*(1-a0),a0
    for a in (.125,.25,.5):
        for tag,b in [('orig',anchor),('sym',sym),('early',prior)]:
            yield tag+str(a),b*(1-a),a
    yield 'pure',np.zeros(7),1.
    for j in range(1,257):
        a=j/256
        beta=center((1-a)*anchor,p,a)
        if beta is None:continue
        decision=decisions(beta+a*p,x,ix,v,80)[0]
        if np.sum(decision>0)>=2 and np.sum(decision<0)>=2:
            yield 'first_both',beta,a
            break

def payoff(A,d):
    daily=np.array([[replay.score(a,y,l,f) for l,f in replay.SC] for a,y in
                zip(A.reshape(-1,40),d['Y_pay'].reshape(-1,40,3,2),strict=True)])
    assert np.isfinite(daily).all()
    out={}
    for tag,k in zip(('C','F'),(3,6)):
        g=daily[k:k+3]
        s=g.sum(0)
        u=s[None]-g
        good=lambda z,i: (z[...,4]==0)&(z[...,0]>1.e-10)&(z[...,i]>1.e-10)
        row=dict(call=int(s[5,5]),put=int(s[5,6]),cash=s[5,0],day=s[5,1],hour=s[5,3],
                 max_missing=int(s[:,4].max()),days=int((g[:,5,5:].sum(1)>0).sum()))
        for label,col in [('D',1),('H',3)]:
            ok=good(s,col)
            row[label]=int(ok.sum())
            row[label+'del']=int((ok&good(u,col).all(0)).sum())
        out.update({tag+'_'+name:v for name,v in row.items()})
    return out

def tally(c,d,z,b,a,name,kind):
    p=softmax(z,axis=1)
    q=p*a+b
    assert np.max(abs(q.sum(1)-1))<1e-12 and np.min(q)>0
    x=d['Y_cost']+.1
    i=d['Y_ix']
    r=c.fit
    v={'zero':np.zeros((4,3)),'frozen':d['V'],'refit':solve(q[r],x[r])}[kind]
    A,tab=decisions(q,x,i,v,360)
    idx=c.tst&(c.a.y>=0)
    z1=q[idx]
    y=c.a.y[idx]
    row=dict(method=name,q=kind,alpha=float(a),L=float(b@MID),D=float(b@VEC),maxV=float(v.max()),
             nll=-np.log(z1[np.arange(len(y)),y]).mean(),pair=c.panel.pairs.loss(np.log(z1)),
             hits=int((z1.argmax(1)==y).sum()))
    for group,u in [('fit',A[:80]),('dev',A[80:120])]:
        row[group+'C']=int((u>0).sum())
        row[group+'P']=int((u<0).sum())
    row.update(payoff(A,d))
    # table entries by budget and input in C,F, before enforcing reachable usage
    row['canCall']=int((tab[120:]>0).sum())
    row['canPut']=int((tab[120:]<0).sum())
    return row,A

def score(root):
    d,c,images=setup(root)
    rows=[]
    acts={}
    formulas={}
    controls={}
    for key,z in images.items():
        t=c.fit
        m=list(menu(softmax(z[t],axis=1),d['Y_cost'][t]+.1,d['Y_ix'][t],
                    d['beta'],d['alpha'],c.hist,d['V']))
        formulas[key]=[k for k,_,_ in m]
        for k,b,a in m:
            for kind in SOLVERS:
                r,A=tally(c,d,z,b,a,k,kind)
                acts[key,k,kind]=A
                controls[key,k,kind]=r
    for kind in SOLVERS:
        key='source','static',kind
        row,A=tally(c,d,images['source'],c.hist,0.,'static',kind)
        controls[key]=row
        acts[key]=A
    flags=[]
    def same(i,j):return int(np.count_nonzero(acts[i][120:]!=acts[j][120:]))
    for idx,r in controls.items():
        key,k,kind=idx
        row=dict(image=key,**r,changed_vs_source=same(idx,('source',k,kind)) if ('source',k,kind) in acts else None,
                  changed_vs_v8=same(idx,('source','v8','frozen')))
        rows.append(row)
    def meets(r,j):
        return all(r[phase+'_'+j]==12 for phase in ('C','F'))
    def both(r):
        return all(r[phase+'_'+direction]>0 for phase in ('C','F') for direction in ('call','put'))
    def count(q):
        return {k:sum(int(f(r)) for r in q) for k,f in [
            ('arms',lambda r:True),('both_in_each',both),
            ('D',lambda r:meets(r,'D')),('H',lambda r:meets(r,'H')),
            ('Ddel',lambda r:meets(r,'Ddel')),('Hdel',lambda r:meets(r,'Hdel'))]}
    return rows,dict(total=count(rows),byQ={k:count([r for r in rows if r['q']==k]) for k in SOLVERS},
          paths=len(set(a[120:].astype('i1').tobytes() for a in acts.values())),
          adam_differences={k+'_'+g:same(('keep8',k,g),('keep8_adam_pair',k,g))
                 for k in formulas['keep8'] if k in formulas['keep8_adam_pair'] for g in SOLVERS},
          first_both=[k for k in formulas if 'first_both' in formulas[k]])

def prepare(root,folder):
    rows,s=score(root)
    with (folder/'arms.csv').open('w') as f:
        out=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
    (folder/'summary.json').write_text(json.dumps(s,indent=1,allow_nan=False)+'\n')

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
