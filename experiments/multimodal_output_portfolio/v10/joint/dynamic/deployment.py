"""Causal NumPy execution. Only the chosen rows enter the intermediate/final heads."""
from control import np,g,WIDTH,IND,ACT,MAC


def observe(prep,words,a,v,k):
    n=len(words)
    assert k in (0,1,2)
    frames=(1,3,5)[k]
    assert a.shape==(n,frames*4,40) and v.shape==(n,frames,10,10)
    prompt=np.eye(4)[[{"DFA":0,"TIE":1,"IOM":2}.get(w,3) for w in words]]
    bands=a.reshape(n,4*frames,10,4).mean(3)
    temporal=a.mean(2)
    motion=v[:,-1]-v[:,0]
    compact=np.column_stack([prompt,bands.mean(1),bands.std(1),bands[:,-4:].mean(1),
               np.abs(np.diff(bands,axis=1)).mean(1),temporal.mean(1),temporal.std(1),
               temporal.min(1),temporal.max(1),temporal[:,-1]-temporal[:,0],
               a.std((1,2)),v[:,-1].mean((1,2)),v[:,-1].std((1,2)),
               motion.mean((1,2)),motion.std((1,2))])
    z=(compact-prep["mu"+str(k)])/(prep["sd"+str(k)]*54**.5)
    image=v[:,-1].reshape(n,100)
    summary=None
    if k:
        begin=np.c_[prompt,v[:,0].reshape(n,100),a[:,:4].mean(1)]
        end=np.c_[prompt,image,a[:,-4:].mean(1)]
        aux=g.side([begin,None,end])
        mu,sd=("mid_mu","mid_sd") if k==1 else ("mu3","sd3")
        summary=(aux-prep[mu])/(prep[sd]*24**.5)
    return z,image,summary


def advance(p,mode,k,h,adapt,z):
    v=.7*h+z@p["w"+str(k)]+p["b"+str(k)]
    theta=.20+np.logaddexp(0.,p["threshold"])+.15*adapt
    if mode=="event":
        release=np.sign(v)*np.maximum(abs(v)-theta,0.)
    elif mode=="linear":
        release=v/(1+theta)
    elif mode=="smooth":
        release=v-theta*np.tanh(v/theta)
    else:
        raise ValueError(mode)
    return v-.75*release,.8*adapt+abs(release) if mode!="linear" else adapt


def execute(p,prep,mode,clock,words,a,v):
    n=len(words)
    words=np.array(words)
    if a.shape!=(n,20,40) or v.shape!=(n,5,10,10):
        raise ValueError("only the permitted prefixes are allowed")
    if clock not in ("feedback","committed"):
        raise ValueError(clock)
    units=len(p["threshold"])
    assert units==32
    mac=np.zeros(n,dtype=int)
    h=np.zeros((n,units))
    adapt=np.zeros_like(h)
    z,image,_=observe(prep,words,a[:,:4],v[:,:1],0)
    h,adapt=advance(p,mode,0,h,adapt,z)
    outputs=[g.raw(p,prep,h,image,j) for j in range(4)]
    mac+=54*units+units*sum(WIDTH)
    z,image,summary=observe(prep,words,a[:,:12],v[:,:3],1)
    h,adapt=advance(p,mode,1,h,adapt,z)
    decision=np.c_[h/units**.5,summary]
    first=(decision@p["first"]+p["prior"]).argmax(1)
    mac+=54*units+decision.shape[1]*5
    rows=np.flatnonzero(first)
    second=np.zeros(n,dtype=int)

    def revise(indices,hidden,picture,actions):
        for j in range(4):
            mask=actions==j+1
            if mask.any():
                outputs[j][indices[mask]]=g.raw(p,prep,hidden[mask],picture[mask],j)
                mac[indices[mask]]+=units*WIDTH[j]

    def choose(obs):
        logits=obs@p["second"]+p["bias"][first[rows]-1]
        logits[~ACT[first[rows]-1]]=-np.inf
        mac[rows]+=obs.shape[1]*5
        second[rows]=logits.argmax(1)

    if len(rows):
        revise(rows,h[rows],image[rows],first[rows])
        if clock=="committed":
            choose(decision[rows])
        z,image,summary=observe(prep,words[rows],a[rows],v[rows],2)
        h,adapt=advance(p,mode,2,h[rows],adapt[rows],z)
        mac[rows]+=54*units
        if clock=="feedback":
            choose(np.c_[h/units**.5,summary])
        revise(rows,h,image,second[rows])
    for j in range(1,4):
        outputs[j]=np.rint(outputs[j].clip(0.,1.)*255.)/255.
    paths=IND[first,second]
    assert np.all(paths>=0)
    np.testing.assert_array_equal(mac,MAC[paths])
    return outputs,paths,mac
