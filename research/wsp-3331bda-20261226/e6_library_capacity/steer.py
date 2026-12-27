"""Active-constraint steering of all four readout rows."""
from source import *
from native import solve as cholesky

def system4(t):
    A,b=system(t,'Q')
    H=[]
    nominal=[]
    sign=[]
    desired=[]
    for y,legal,h,q,z in t.states:
        for j in legal:
            if j==y:
                continue
            H.append(h)
            alpha=lambda a:2*a-9 if a>=4 else 0
            a=alpha(y)-alpha(j)
            sign.append(a)
            desired.append(y>=4)
            nominal.append(z)
    H=np.array(H)
    sign=np.array(sign)
    initial=np.array(nominal)
    rhs=b+sign*np.tanh(initial*.5)
    return A,rhs,H,initial,sign,np.array(desired)

def concat(blocks,ids):
    return tuple(np.concatenate([blocks[i][j] for i in ids]) for j in range(6))

def deficit(x,p,linear=False):
    A,b,H,z,c,terminal=p
    arg=z+H@x[147:]
    # Stop constraints are a hypograph on the correct half-line.
    value=np.tanh(arg*.5)
    if linear:
        value=np.where(terminal,value,arg*.5)
    return b+GAP-A@x[:147]-c*value

def solve4(p,linear=False,extra=1.,limit=190,conflict=None):
    A,b,H,z,c,terminal=p
    x=np.zeros(196)
    mat=[]
    rhs=[]
    target=b+GAP*(1+extra)
    for k in range(limit):
        arg=z+H@x[147:]
        y=np.tanh(.5*arg)
        # Wrong-sign stopping logits are cut at zero.
        cut=np.where(terminal&(arg*c<0),0.,arg)
        y=np.where(terminal&(arg*c<0),0.,y)
        if linear:
            cut=np.where(terminal,cut,0.)
            y=np.where(terminal,y,0.)
        slope=.5*(1-y*y)
        offset=y-slope*cut
        v=target-A@x[:147]-c*(slope*arg+offset)
        i=int(v.argmax())
        if v[i]<=GAP*extra*.5 and np.max(deficit(x,p))<0.:
            return x,k
        direction=np.r_[A[i],c[i]*slope[i]*H[i]]
        length=np.linalg.norm(direction)
        if length<1e-14:
            return None,k
        if conflict is not None:
            conflict.append(i)
        mat.append(direction/length)
        rhs.append((target[i]-c[i]*(offset[i]+slope[i]*z[i]))/length)
        try:
            x,_=cholesky(np.stack(mat),np.array(rhs),'direct')
        except (RuntimeError,np.linalg.LinAlgError):
            return None,k
        if np.linalg.norm(x)>=R:
            return None,k
    return None,k

def pack(B,ids,k,lin=False):
    slots=[[] for _ in range(k)]
    pos=[np.zeros(196) for _ in range(k)]
    bad=[]
    for j in ids:
        choices=[]
        for i,g in enumerate(slots):
            d=pos[i]
            if max(deficit(d,B[j]))<0:
                choices.append((0.,i,d))
                break
            x,r=solve4(concat(B,g+[j]),lin)
            if x is not None:
                choices.append((x@x-d@d,i,x))
            if not g:
                break
        if not choices:
            bad.append(j)
            continue
        val,idx,x=min(choices,key=lambda row:row[0])
        slots[idx].append(j)
        pos[idx]=x
    return slots,pos,bad

def greedy(tasks,B,k,lin=False):
    start=clock()
    initial=[]
    for i,p in enumerate(B):
        q,v=solve4(p,lin)
        initial.append((q@q if q is not None else 1.,i))
    order=[i for w,i in sorted(initial,reverse=True)]
    groups,d,bad=pack(B,order,k,lin)
    print(k,lin,len(bad),[len(g) for g in groups],[round(float(x@x),4) for x in d],
                       (clock()-start)*1e-9,flush=True)
    if not bad:
        for g,x in zip(groups,d,strict=True):
            actor,cert=reload_actor(x.reshape(4,49))
            failed=sum(physical(tasks[i].p,actor,tasks[i].tree) is None for i in g)
            print('readback',len(g),failed,cert['l2'],flush=True)

if __name__=='__main__':
    tasks,_=data()
    seq=[system4(t) for t in tasks]
    for k in (2,3,4):
        greedy(tasks,seq,k,False)
