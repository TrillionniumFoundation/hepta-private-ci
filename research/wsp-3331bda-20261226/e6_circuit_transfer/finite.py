"""Known weights, new one-word biases and common finite transcripts."""
from native import *
from signatures import code
from itertools import product


def reach(f,w,m):
    result=set()
    c=Counter()
    actor=w.Policy(m)
    for i in range(128):
        k=f'{i:04d}'
        g,o,_=w.entries[k]
        a=f.e.DynamicActions('control',actor,o['public'],o['states'],o['masks'],w.legal,w.argmax,c)
        _,visited=f.verify.forward(g,a,c)
        result.update((k,j)for j in visited)
    return result


def eval_rows(w,m,keys):
    actor=w.Policy(m)
    Z=[];L=[];Y=[]
    for k,j in keys:
        o=w.entries[k][1]
        pub,s=o['public'],o['states'][j]
        out=actor.predict(pub,s)['q']
        # All continuation and terminal slots are provided on purpose,
        # including masked options. Stronger than the proposed observations.
        Y.append(np.asarray(out,dtype=float))
        mass,bank,meta=actor.represent(pub,s)
        Z.append(np.r_[meta,mass,bank,1.])
        a=np.zeros(6,bool);a[[0,4,5]]=True
        if s['tick']<6:
            a[1]=True
            if s['broken']:a[3]=True
            elif s['budget']>0 and not s['pending'] and s['tick']+pub['read_delay'][s['tick']]<=6:a[2]=True
        L.append(a)
    X=np.asarray(Z)
    H=np.c_[np.tanh(X@front(m).T),np.ones(len(keys))]
    return np.asarray(Y),H@head(m).T,np.asarray(L)


def choose(w,f,m):
    old=sorted(reach(f,w,m))
    Y,Z,L=eval_rows(w,m,old)
    assert np.max(abs(f.scores(Z)-Y))<1.e-11
    act=lambda s:np.argmax(np.where(L,s,-np.inf),axis=1)
    orig=act(Y)
    assert np.array_equal(orig,act(f.scores(Z)))
    for b in range(40,3,-1):
        for j,direction in product(range(4),(1,-1)):
            trial=Z.copy()
            trial[:,j]+=direction*2.**(-b)
            if np.array_equal(orig,act(f.scores(trial))):continue
            u=head(m);u[j,48]+=direction*2.**(-b)
            changed=merge(f.parent,front(m),u)
            assert np.count_nonzero(head(changed)!=head(m))==1
            now=eval_rows(w,changed,old)[0]
            n=int(np.sum(orig!=act(now)))
            if n:return old,changed,dict(exponent=b,column=j,direction=direction,flips=n)
    raise AssertionError('no single-word crossing')


def common(w,f,m,a,old):
    baseline=[]
    for key in f.keys:
        k,tag,j=key.split(':')
        baseline.append((k,int(j)))
    union=sorted(set(baseline)|set(old)|reach(f,w,a))
    Y,_,L=eval_rows(w,m,union)
    pred=eval_rows(w,a,union)[0]
    loc={p:i for i,p in enumerate(union)}
    same=np.array([loc[t]for t in baseline])
    assert np.array_equal(L[same],f.L)
    full=np.c_[Y,(Y*L).sum(1)]
    other=np.c_[pred,(pred*L).sum(1)]
    legal=np.c_[L,np.ones(len(L),bool)]
    report={}
    for b in range(8,37):
        x,y=code(full,b),code(other,b)
        mid=(x+y)//2
        diff=abs(x-y)
        both=int(np.max(diff))
        if both<=2:
            assert np.max(abs(x-mid))<=1 and np.max(abs(y-mid))<=1
        report[b]=[both,int(np.max(diff[legal])),int(np.max(diff[same][legal[same]])),
                   int(np.max(diff[:,[5,6]]))]
    return dict(positions=len(union),limit=[max((b for b,v in report.items()if v[k]<=2),default=-1)
                  for k in range(4)],at24=report[24],at30=report[30])


def diagnose(f,w):
    bench,base=validate(f,w)
    A=front(f.parent)
    print('charge nonzero',np.count_nonzero(A[:,3]),flush=True)
    summary={}
    for key,m in [('E6',f.parent),('Q46',f.q),('B17',f.b),('sum',combo(f))]:
        old,current,detail=choose(w,f,m)
        proof=common(w,f,m,current,old)
        ref=base[key]
        now=bench.run(current)
        val,_,mask=eval_rows(w,m,old)
        best=np.sort(np.where(mask,val,-np.inf),axis=1)[:,-2:]
        margin=float(np.min(best[:,1]-best[:,0]))
        precision=next(b for b in range(60)if 6*2.**(-b)<margin*.99999)
        item=dict(shift=detail,common=proof,same_pmf=now['pmf']==ref['pmf'],
                  candidate=now,minimum_margin=margin,sufficient_direct=precision,
                  gain=now['J']-ref['J'])
        summary[key]=item
        print(key,detail,proof,precision,item['gain'],now['worse'],now['changes'],
              item['same_pmf'],flush=True)
    return dict(versions=summary,charged_rows=int(np.count_nonzero(A[:,3])))


if __name__=='__main__':
    save('finite.json',diagnose(*open_train()))
