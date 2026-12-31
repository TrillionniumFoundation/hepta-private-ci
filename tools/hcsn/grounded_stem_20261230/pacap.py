"""Joint edits under a fixed radius, old speaker folds only. No BP."""
from pathlib import Path
import sys,json,itertools
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pmetric as prior
import pacoustic_data as d
import pacoustic_field as f
import numpy as np
from pacoustic_data import need
Q=f.Q
# Entire hard budget is for two opposite rows. Reserve worst-case Q12 rounding.
RAD=1/np.sqrt(2)-np.sqrt(32)/(2*Q)-1e-9

def orth(A,C,b):
    """Minimize z'Az/2 under Cz >= b. Return a numerically checked KKT pair."""
    D=np.linalg.solve(A,C.T)
    gram=C@D
    n=len(b)
    for j in range(n+1):
        for active in itertools.combinations(range(n),j):
            m=np.zeros(n)
            I=list(active)
            if I:
                m[I]=np.linalg.solve(gram[np.ix_(I,I)],b[I])
            if m.min() < -1e-10:
                continue
            z=D@m
            g=C@z-b
            if g.min()>=-1e-10:
                need(abs(m@g)<1e-9 and np.linalg.norm(A@z-C.T@m)<1e-9,'KKT')
                return z,m
    raise ValueError('KKT unresolved')

def lens(A,C,b,near):
    """Trust region. Use monotone secular equation, not model fitting by gradient."""
    I=np.eye(len(A))
    z,m=orth(A,C,b)
    mu=0.
    if np.linalg.norm(z)>RAD:
        need(np.linalg.norm(near)<RAD,'no bracket')
        lo,hi=0.,1.
        while np.linalg.norm(orth(A+hi*I,C,b)[0])>RAD:
            hi*=2.
            need(hi<=2**30,'bracket')
        for _ in range(48):
            mid=(lo+hi)/2
            if np.linalg.norm(orth(A+mid*I,C,b)[0])>RAD:
                lo=mid
            else:
                hi=mid
        mu=hi
        z,m=orth(A+mu*I,C,b)
    primal=float(z@A@z/2)
    dual=float(m@b-mu*RAD**2/2-(C.T@m)@z/2)
    need(np.linalg.norm(z)<=RAD and abs(primal-dual)<1e-9,'dual residual')
    return z,dict(mu=mu,cost=primal,dual=dual,multiplier=m.tolist())

def search(A,X,orig,jobs,anchors):
    w=orig/Q
    F=X/Q
    qset=[]
    history=[]
    for mask in range(15,0,-1):
        ids=[j for k,j in enumerate(jobs) if mask>>k&1]
        C=np.vstack((-F[ids],F[anchors]))
        need(np.linalg.matrix_rank(C)==len(C),'rank')
        # Target reject difference after storage >=1/8, protected accept >=1 tick.
        t=np.array([1/16]*len(ids)+[1/Q**2]*len(anchors))
        b=t+abs(C).sum(1)/(2*Q)-C@w+1e-9
        near,m=orth(np.eye(32),C,b)
        p=dict(mask=mask,minimum=float(np.sqrt(2)*np.linalg.norm(near)),
                            lower=float(2*m@b-np.linalg.norm(C.T@m)**2))
        history.append(p)
        if np.linalg.norm(near)>=RAD:
            need(p['lower']>RAD**2,'radius ambiguity')
            continue
        z,proof=lens(A,C,b,near)
        q=np.rint((w+z)*Q).astype(np.int64)
        spent2=int(2*np.sum((q-orig)**2))
        need(spent2<=Q**2 and np.max(abs(q))<=65536,'stored norm')
        need(np.all(X[ids]@q<=-Q**2//16) and np.all(X[anchors]@q>=1),'stored margins')
        p.update(spent2=spent2,metric=proof['cost'])
        qset.append(((-len(ids),proof['cost'],mask),q,proof,z,near))
    need(qset,'no feasible joint repair')
    key,q,proof,z,near=min(qset,key=lambda z:z[0])
    euc=np.rint((w+near)*Q).astype(np.int64)
    need(np.max(abs(euc))<=65536 and 2*np.sum((euc-orig)**2)<=Q**2,'euclidean comparator')
    return q,euc,dict(subsets=history,best=key[2],proof=proof,continuous=z.tolist(),
        originals=len(jobs),resolved=int(np.sum(X[jobs]@q<=-Q**2//16)),
        maximum_anchor_drift=int(max(abs(X[anchors]@(q-orig)))),q12_l1=int(sum(abs(q-orig))))

def cuts(s,raw,p,labels,repair,anchors):
    # Descending tenth percentile from the positive side. Preserve at least 90%.
    result=[]
    for k in range(10):
        I=[i for i in repair if p[i]==k and labels[i] and raw[i]>=1]
        order=sorted((int(s[i]) for i in I),reverse=True)
        rank=(9*len(I)+9)//10
        t=order[rank-1]
        # If not enough are positive, keep all positives and count the deficit.
        cap=[int(s[i]) for i in anchors if p[i]==k]
        result.append(max(1,min([t]+cap)))
    return result

def fit(pf0,pf,rows,path,trial):
    b,y=d.split(path,rows,stage='fit')
    Z,X=f.design(rows)
    F=X/Q
    p=np.array([r['old'][0] for r in rows])
    usable=(p>=0)&(Z[:,0]==Q)
    b=np.array(b)
    train=np.flatnonzero(usable&(b>=2))
    repair=np.flatnonzero(usable&(b==1))
    need((len(train),len(repair))==(5654,2549),'training split')
    lab=np.array([i in y and y[i]==p[i] for i in range(len(rows))])
    initial,_=f.recover(f.bind(pf0),Z,lab,train,trial['coordinate']+'/base',{'initial':[]})
    w=initial['initial']
    orig=f.quant(w)
    need(orig.tolist()==trial['arms']['initial'][0],'rebuild')
    jobs,anchors=prior.target_set(F,w,repair,lab,p)
    coord=d.sha(d.encode([prior.PINS,trial['coordinate'],orig.tolist(),train.tolist()]))
    mr,mm=prior.bind(pf)
    H=F[train]/np.sqrt(len(train))
    summary=mm.feature_only_summary(H,train.tolist(),coord)
    A=summary.r.T@summary.r+np.eye(32)*f.LAMBDA
    need(abs(A-H.T@H-np.eye(32)*f.LAMBDA).max()<1e-12,'retention')
    q,euc,proof=search(A,X,orig,jobs,anchors)
    raw=X@orig
    models={}
    diag={}
    for label,tensor in [('guard',q),('calibration',orig),('euclidean',euc)]:
        u=X@tensor
        t=cuts(u,raw,p,lab,repair,anchors)
        models[label]=[tensor.tolist(),t]
        good=(raw>=1)&(u>=np.asarray(t)[np.maximum(0,p)])
        need(good[anchors].all(),'protected')
        r=[]
        for k in range(10):
            ids=[i for i in repair if p[i]==k and lab[i] and raw[i]>=1]
            r.append([len(ids),int(good[ids].sum())])
        diag[label]=dict(fixed=int((~good[jobs]).sum()),per_class=r,
            cost=float(np.linalg.norm(H@((tensor-orig)/Q))),
            norm=float(np.sqrt(2)*np.linalg.norm(tensor-orig)/Q))
    models['metric']=[q.tolist(),[1]*10]
    return dict(models=models,diag=diag,coord=coord,proof=proof,
                initial=orig.tolist(),pins=prior.PINS),b

TRIAL=prior.TRIAL
CACHE=prior.CACHE

def run(vm,pf0,pf,path,cache,pin,old,receipt,out):
    need(d.file_sha(pin)==CACHE and d.file_sha(receipt)==TRIAL,'seals')
    panels=d.load(cache,pin)
    trial=d.checked(old/'model.json',json.loads(receipt.read_bytes())['model'])
    model,b=fit(pf0,pf,panels['valid'],path,trial)
    source=d.SourceSet(vm)
    source.bind()
    from hia_action import choose_receipt
    stream=sha256()
    count=steps=0
    program=None
    evidence={}
    for key,records in panels.items():
        rows=[r for i,r in enumerate(records) if key!='valid' or b[i]==0]
        X=f.design(rows)[1]
        result=[]
        for row,x in zip(rows,X,strict=True):
            p=row['old'][0]
            state={}
            for head,(weights,cuts) in model['models'].items():
                t=cuts[max(0,p)]
                if head=='guard':
                    bits=[]
                    for w,c in ((model['initial'],1),(weights,t)):
                        r=choose_receipt([x.tolist(),(-x).tolist()],w,c,1)
                        a=int(x@w)
                        expected=0 if a>=c else 1 if a<=-c else -1
                        need(r['status']=='returned' and r['word_bits']==64 and
                             r['values']==[expected,a,-a] and program in (None,r['program_sha256']),'gate')
                        count+=1
                        steps+=r['steps']
                        program=r['program_sha256']
                        stream.update(bytes.fromhex(r['input_sha256']))
                        bits.append(r['values'][0]==0)
                    state['guard']=p if all(bits) else -1
                else:
                    state[head]=p if x@weights>=t and (head=='metric' or x@model['initial']>=1) else -1
            base=int(x@model['initial'])>=1
            state['intersection']=state['metric'] if base else -1
            need(base or max(state[k] for k in ['guard','intersection','calibration'])<0,'expansion')
            result.append([row['id'],row['pcm'],state])
        evidence[key]=result
    need(count==4090,'panel')
    out.mkdir(mode=0o700,exist_ok=False)
    return dict(model=d.save(out/'field.json',model),predictions=d.save(out/'out.json',evidence),
                vm=dict(program=program,calls=count,steps=steps,inputs=stream.hexdigest(),
                        loaded=len(source.check())),trial=TRIAL,cache=CACHE,
                fit=d.file_sha(Path(__file__)))

if __name__=='__main__':
    print(d.encode(run(*map(Path,sys.argv[1:]))).decode(),end='')
