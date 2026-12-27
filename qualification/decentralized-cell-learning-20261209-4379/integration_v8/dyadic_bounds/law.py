"""Real-number rollout from initial weights, or conditional on recorded matrices and writer preactivations."""
from intervals import *
from types import SimpleNamespace
def initialization(config):
    assert (config['bins'],config['stages'],config['upper_mode'],config['content_size'])==(4,2,'absorbing',2)
    assert config['extent']==2. and config['transport_precision']=='float64'
    centers=[Q(2*i+1,4) for i in range(4)]
    w=[max(Q(0),1-abs(q-Q(config['reset_margin']))*2) for q in centers]
    x=empty(3,7)
    x[0,:4]=[val(v/sum(w)) for v in w]
    return x

def remap(delta):
    # Unit rows distribute mass into four bins, first refractory slot and upper account.
    half=Q(1,2)
    m=empty(7,7)
    for a in range(4):
        lo=a*half;hi=lo+half
        for b in range(4):
            u=b*half+delta
            m[a,b]=val(max(0,min(hi,u+half)-max(lo,u))/half)
        m[a,4]=val(min(1,max(0,delta-lo)/half))
        m[a,6]=val(min(1,max(0,hi-delta-2)/half))
    m[4:,4:]=eye(3)
    assert all(t.lo>=0 for t in m.flat)
    assert all(t.lo==t.hi==S for t in m.sum(1))
    return m

def operator(z,i,c,generate=None):
    prior=0 if i%8==0 else int(z['clock'][i-1,0])
    micros=int(z['clock'][i,0])-prior
    assert micros>0
    dt=point(micros/1_000_000)
    last=Q(0) if i%8==0 else Q(float(z['boundary'][i-1,0]))
    boundary=Q(float(z['boundary'][i,0]))
    P=remap(boundary-last)
    if generate is None:
        A=z['augmented'][i].reshape(9,9)
        B=z['spatial'][i].reshape(6,6)
        assert not A[7:].any() and not B[4:].any()
        T=expm(A)[:7]
        h=expm(B)[:4,4]
        G=arr(A[:7,:7])*dt.inv()
        e=arr(A[:7,7])*dt.inv()
        marks=[tanh_float(x) for x in z['writer_raw'][i]]
        A=arr(A);B=arr(B)
    else:
        dt=ratio(micros,1_000_000)
        A,B,G,e,marks=generate(i,dt)
        T=expm_range(A)[:7]
        h=expm_range(B)[:4,4]
    centers=np.array([val(Q(2*j+1,4)) for j in range(4)],dtype=object)
    reward=empty(7,1)[:,0]
    reward[:4]=(centers+val(boundary))*point(c['gain'])-point(c['maintenance'])
    reward-=e*point(c['spike_cost'])
    H=eye(7)*point(c['discount'])-G
    v=inverse(H)@reward
    f=point(c['write_fraction'])
    coef=np.array([x*f for x in marks],dtype=object)
    return SimpleNamespace(A=A,B=B,P=P,T=T,h=h,dt_inv=dt.inv(),v=v,coef=coef,retention=U-f,margin=centers*val(.5))
def step(x,op,absolute=False):
    M=lambda a:np.abs(a) if absolute else a
    remapped=x@op.P
    jump=x[:,:4]@op.P[:4,4]
    W=remapped.copy()
    W[1:,:4]=remapped[1:,:4]*op.retention + remapped[:1,:4]*M(op.coef)[:,None]
    result=W@M(op.T)
    y=result[:,:7]
    inc=result[:,7:]
    hit=jump+inc[:,0]
    risk=jump[0]+remapped[0,:4]@M(op.h)
    margin=y[0,:4]@op.margin
    occupation=inc[0,1]*op.dt_inv
    call=y[0]@M(op.v)
    feats=np.array([*hit,risk,margin,occupation,call],dtype=object)
    return y,feats,W
def build(z,c,generate=None):
    x0=initialization(c)
    ops=[]
    ys=[]
    fs=[]
    ws=[]
    for i in range(264):
        o=operator(z,i,c,generate)
        y,f,w=step(x0 if i%8==0 else ys[-1],o)
        ops.append(o);ys.append(y);fs.append(f);ws.append(w)
    return x0,ops,np.array(ys),np.array(fs),np.array(ws)
def pathwise(a,x0,ops,cache):
    # A posteriori defect at observed previous state and absolute linear propagation.
    local=[]
    global_bounds=[]
    for ep in range(33):
        ix=slice(8*ep,8*ep+8)
        key=(ep,a['density'][ix].tobytes(),a['features'][ix].tobytes())
        if key not in cache:
            prev=x0
            radius=empty(3,7)
            l=[];g=[]
            for i in range(8*ep,8*ep+8):
                y=arr(a['density'][i].reshape(3,7))
                f=arr(a['features'][i])
                reference,pred,_=step(prev,ops[i])
                dy=cap(np.abs(y-reference))
                df=cap(np.abs(f-pred))
                propagation,fp,_=step(radius,ops[i],True)
                radius=cap(dy+propagation)
                total=cap(df+fp)
                l.append((dy,df))
                g.append((radius,total))
                prev=y
            cache[key]=l,g
        l,g=cache[key]
        local.extend(l);global_bounds.extend(g)
    y,f=zip(*local)
    dy,df=zip(*global_bounds)
    return np.array(y),np.array(f),np.array(dy),np.array(df)
