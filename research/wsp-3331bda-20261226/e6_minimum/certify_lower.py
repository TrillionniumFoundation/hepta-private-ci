"""Budget obstruction for changing at most five of the 4,128 hidden words.

The chosen nonnegative rays and neuron bounds are data. No call to minimize,
the direct editor or any action-value evaluator is used by this verifier.
"""
from core import (get,np,sys,HERE,digest,tag,check,BASE,CTX,H,O,R,F,json)
from pathlib import Path
import tempfile,subprocess,math

STATES=np.array([3,9,11,14,15,16,21,24,29,29])
TARGET=np.array([3,5,5,5,2,4,4,5,5,5])
RIVAL=np.array([5,0,0,3,4,0,0,3,1,2])


def verify_states(p,t,c):
    states,actions,labels=check(p,t)
    actions.update({k:4+int(q) for k,q in labels.items()})
    order=list(states)
    X=c.features[STATES]
    assert p['failure_probability']>0 and len(order)==30
    for l,(i,a,j) in enumerate(zip(STATES,TARGET,RIVAL,strict=True)):
        s=states[order[i]]
        assert a==actions[order[i]] and CTX.legal(p,s)[a] and CTX.legal(p,s)[j] and a!=j
        mass,bank,pub=BASE.represent(p,s)
        assert np.array_equal(X[l],np.r_[pub,mass,bank,1])
    assert np.max(abs(X))<=1 and np.max(abs(H))+R<=16
    assert max(np.linalg.norm(O,axis=1))+R<4 and np.max(abs(c.pre))<8
    assert np.array_equal(c.features[STATES],X)


def rays(far):
    # j=0 separates the two possibilities for the continuation REPAIR score.
    # The third row of O is REPAIR. Its fourth row is the Belief logit.
    if far:
        m=np.array([1.09767,5.44707,0,.77924,0,6.55876,0,.37082,0,0])*.75
        rhs=m[0]*.2445
        caps=np.tile([.053,.106,.159,.212,.265],(48,1))
    else:
        m=np.array([.98071,5.32298,.12716,.68438,0,5.50716,.07134,.36406,.01028,.01057])
        rhs=0.
        caps=np.tile([.0135,.027,.050,.068,.1028],(48,1))
        caps[31]=[.0334,.0478,.0637,.08,.1028]
        caps[14]=[.016,.0376,.053,.068,.1028]
        caps[6]=[.0165,.029,.050,.068,.1028]
    assert np.all(m>=0) and m[4]==0
    basis=np.array([[0.,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,-.5],[0,0,0,.5]])
    y=basis[TARGET]-basis[RIVAL]
    y[0,3]=0 if far else -.489
    assert y[0,2]==1
    return m[:,None]*y,rhs,caps


def omitted(X,Z,y,k):
    """Squared norm upper bounds for output change per unit column edit."""
    def diam(i,j):
        g=X[i]-X[j]
        return np.minimum(1,.77*(abs(Z[i]-Z[j])+R*np.linalg.norm(np.sort(abs(g))[-k:])))
    def grouped(i,j):
        a=y[i,:,None]*X[i]
        b=y[j,:,None]*X[j]
        lo=(a+b).clip(max=0)[None,:,:]-diam(i,j)[:,None,None]*np.minimum(abs(b),abs(a))[None,:,:]
        hi=(a+b).clip(min=0)[None,:,:]+diam(i,j)[:,None,None]*np.minimum(abs(b),abs(a))[None,:,:]
        return np.maximum(lo,(a.clip(max=0)+b.clip(max=0))[None,:,:]),np.minimum(hi,(a.clip(min=0)+b.clip(min=0))[None,:,:])
    lo,hi=grouped(1,5)
    for a,b in ((2,6),(8,9)):
        q,r=grouped(a,b)
        lo+=q
        hi+=r
    for j in (0,3,4,7):
        v=y[j,:,None]*X[j]
        lo+=v.clip(max=0)
        hi+=v.clip(min=0)
    return (np.maximum(abs(lo),abs(hi))**2).sum(1)


def only_one_neuron(c):
    """A separate pairwise bound for the partition 5 alone in one row."""
    X=c.features
    diameter=np.linalg.norm(np.sort(abs(X[9]-X[16]))[-5:])
    answer=[]
    for i in range(48):
        values=[]
        for b in (2.8,3.,3.2):
            a=1.003*b
            v=a*c.hidden[9]-b*c.hidden[16]
            root=R**2+v@(v+2*O[3])
            w=O[3,i]
            diff=c.pre[9,i]-c.pre[16,i]
            upper=0.
            for sign in (-1,1):
                intercept=sign*w+a-b+b*sign*diff
                h=b*diameter
                assert 0<h<.95
                best=max(0.,sign*w+a-b)**2
                for d in (0,R,np.clip(intercept*h/(1-h*h),0,R)):
                    best=max(best,max(0,intercept+h*d)**2-d*d)
                upper=max(upper,best)
            values.append(root+upper-(w+v[i])**2)
        answer.append(min(values))
    return np.array(answer)


def maxsum(caps):
    optimum=[0.]*6
    for i in range(48):
        updated=optimum.copy()
        for j in range(1,6):
            for k in range(1,j+1):
                updated[j]=max(updated[j],optimum[j-k]+caps[i,k-1])
        optimum=updated
    return np.array(optimum)


def tasks(c,far):
    X=c.features[STATES]
    Z=c.pre[STATES]
    y,rhs,caps=rays(far)
    V=y.T@c.hidden[STATES]
    root=R**2+np.sum(V*(V+2*O))-2*rhs
    best=maxsum(caps)
    assert np.all(root+best < -1.e-4)
    v0=((O+V)**2).sum(0)[:48]
    singled=only_one_neuron(c)
    variable=np.flatnonzero(np.ptp(X,axis=0)>0)
    assert all(j<85 for j in variable)
    planned=[]
    for k in range(1,6):
        A=omitted(X,Z,y,k)
        low=np.zeros(48) if k==1 else caps[:,k-2]
        cap=caps[:,k-1]
        skip=A*((v0+cap+R*R)[:,None]) < (cap-low-1.e-5)[:,None]
        for i in range(48):
            if k==5 and singled[i]<-1.e-4:
                continue
            ids=[int(j) for j in variable if not skip[i,j]]
            planned.append((i,k,float(cap[i]),ids))
    return (X,Z,O[:,:48],y),planned,dict(base=float(root),gain=best.tolist(),
        ceilings=(root+best).tolist(),separately_certified=int(np.sum(singled< -1.e-4)),
        separately_largest=float(np.max(singled[singled< -1.e-4])))


def execute(c,far,exe):
    matrices,planned,report=tasks(c,far)
    inputs=[' '.join(' '.join(map(str,a.ravel())) for a in matrices)]
    for i,k,b,ids in planned:
        inputs.append(f'{i} {k} {b} {len(ids)} '+' '.join(map(str,ids)))
    text='\n'.join(inputs)+'\n'
    out=subprocess.run([str(exe)],text=True,input=text,capture_output=True,check=True)
    checked=[]
    for line,(i,k,b,ids) in zip(out.stdout.splitlines(),planned,strict=True):
        if line.startswith(('failed','violation')):
            raise ArithmeticError(line)
        row,cost,passed,count,boxes,peak,depth=map(int,line.split())
        assert (row,cost,passed)==(i,k,1)
        assert count==sum(math.comb(len(ids),d) for d in range(min(len(ids),k)+1))
        assert peak<=boxes and depth<=60
        checked.append((i,k,count,boxes,peak,depth))
    details={}
    for k in range(1,6):
        rows=[r for r in checked if r[1]==k]
        details[str(k)]=dict(neurons=len(rows),supports=sum(x[2] for x in rows),
                             boxes=sum(x[3] for x in rows),max_boxes=max(x[4] for x in rows),
                             max_depth=max(x[5] for x in rows))
    return dict(**report,cost=details,inputs=tag(text),counts=tag(checked))


def main():
    p,t,c=get()
    verify_states(p,t,c)
    reports={}
    flags=['-std=c++17','-O3','-ffp-contract=off','-fno-fast-math']
    with tempfile.TemporaryDirectory(dir=HERE) as generated:
        exe=Path(generated)/'bound'
        subprocess.run(['g++',*flags,str(HERE/'bound.cpp'),'-o',str(exe)],check=True)
        for label,far in [('large',True),('small',False)]:
            reports[label]=execute(c,far,exe)
            print(label,reports[label]['cost'],file=sys.stderr,flush=True)
    return dict(excluded_through=5,case='cheap 627',branches=reports,flags=flags,
                source={k:digest(HERE/k) for k in ('certify_lower.py','bound.cpp','core.py',
                                                '../e6_multiread/rescue.py','../e6_multiread/misses.json')})


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
