"""Target-informed sparse innovation packets. Used solely to bound required extra information."""
from latent import (np,Path,sys,json,m,c,augment,scale,scales,score_batch,checked,PARAM,
                    factors,local_mean,project_targets,encode,LEVEL,byte)

STOP=16383
WIDTH=14
RANK=379


def packet(mode,rank,v):
    if mode not in range(5) or rank not in range(RANK) or v not in {-3,-2,-1,1,2,3}:
        raise ValueError("invalid packet fields")
    return ((mode*RANK+rank)<<3)+(v+3)


def decode(word):
    if type(word)!=int or word<0 or word>STOP:
        raise ValueError("bad word")
    if word==STOP:return None
    index,value=divmod(word,8)
    mode,rank=divmod(index,RANK)
    if mode>4 or value in (3,7):
        raise ValueError("reserved word")
    return mode,rank,value-3


def apply(coeff,word):
    z=decode(word)
    if z is None:return
    channel,rank,value=z
    if channel==4:
        coeff[:,rank]+=value
    else:
        coeff[channel,rank]+=value


def render(basis,mu,coeff):
    vec,s,sigma=basis
    shift=((coeff*s)@vec)*sigma
    return [mu[0]]+[byte(z+d) for z,d in zip(mu[1:],np.split(shift,[960,1060],axis=2),strict=True)]


def next_words(residual,std):
    z=np.concatenate([residual,residual.mean(1,keepdims=True)],axis=1)
    q=encode(z)
    score=(2*z-q)*q*(std**2)
    score[:,4]*=4
    results=[]
    for row,vals in zip(score,q,strict=True):
        if np.max(row)<=0.:
            results.append(STOP)
        else:
            i,j=np.unravel_index(row.argmax(),row.shape)
            results.append(packet(int(i),int(j),int(vals[i,j])))
    return results


def experiment(bags,max_count=128):
    tr=bags[0]
    basis=factors(tr)
    assert len(basis[1])==RANK
    sc=scales(tr[2])
    w=scale(tr)
    a=np.concatenate([b[0] for b in bags[2:]])
    x=np.concatenate([b[1] for b in bags[2:]])
    y=[np.concatenate(col) for col in zip(*(b[2] for b in bags[2:]),strict=True)]
    mu=local_mean(tr,x,PARAM)
    z=project_targets(basis,mu,y)
    coeff=np.zeros_like(z)
    streams=[[] for _ in x]
    sizes=np.full(len(x),-1)
    values=np.zeros((len(x),2))
    certified=[]
    counts=[]
    for step in range(max_count+1):
        todo=np.flatnonzero(sizes<0)
        if not len(todo):break
        base=[q[todo] for q in mu]
        predicted=render(basis,base,coeff[todo])
        obs=[q[todo] for q in y]
        val=score_batch(predicted,obs,w)
        for i,(lo,hi) in enumerate(checked(predicted,obs,sc)):
            assert float(lo)<=val[i,0]<=float(hi)
            if hi<=LEVEL:
                row=todo[i]
                sizes[row]=step
                streams[row].append(STOP)
                certified.append(hi)
                values[row]=val[i]
        counts.append(int((sizes>=0).sum()))
        if step==max_count:break
        todo=np.flatnonzero(sizes<0)
        for i,word in zip(todo,next_words(z[todo]-coeff[todo],basis[1]),strict=True):
            if word!=STOP:
                streams[i].append(word)
                apply(coeff[i],word)
    replay=np.zeros_like(coeff)
    for i,line in enumerate(streams):
        for word in line:
            apply(replay[i],word)
        if sizes[i]>=0:assert line[-1]==STOP
    np.testing.assert_array_equal(replay,coeff)
    successful=[len(streams[i])*WIDTH for i in np.flatnonzero(sizes>=0)]
    out=dict(requests=len(x),covered=len(successful),curve=counts,
        bit_counts=np.quantile(successful,[0.,.5,.9,.95,1.],method="higher").astype(int).tolist(),
        average_bits=float(np.mean(successful)),upper=float(max(certified)))
    if len(successful)==len(x):
        row=c.average(values,a).mean(0)
        out.update(h=float(row[0]),risk=float(np.log(row[1])/m.ETA))
    return out


if __name__=="__main__":
    print(json.dumps(experiment(augment(*map(Path,sys.argv[1:]))),allow_nan=False))
