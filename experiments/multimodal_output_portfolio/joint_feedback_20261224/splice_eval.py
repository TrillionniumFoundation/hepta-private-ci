"""Reprice stored policies with the full recursive law and an explicit charge for the second path."""
from splice import (np,Price,BASE,U,V,read,require,Path,json,time,os,decode,prepare,bank,offers,
                    netvalue,FEES,references,METHODS,digest,surface,apply)
from grid_stream import panels
from tree_policy_eval import lookup
from tariff_eval import NAMES,weights,individual
from tree_policy import check_sources
from optional_motion import first


def policies(s,lock):
    link,lost=lookup(lock["codes"],s.codes)
    ids=[-1 if j is None else j for j in link[1]]
    blocks=[]
    for name in METHODS:
        x=decode(lock["orders"][name],len(lock["codes"][1]))
        fallback=np.zeros((12,3,1,16))
        fallback[:,:,:,0]=1.
        blocks.append(np.concatenate((x,fallback),2)[:,:,ids])
    return np.stack(blocks,1),list(map(len,lost))


def capped(p,y,plans):
    # Exact par pricing. Compress identical realized actions at each fine
    # prefix; each record still has all of its positive probability mass.
    r=p.r[2]
    last=p.r[3]
    paid=plans[:,r.g,:]
    j,i,a=np.nonzero(paid)
    amount=paid[j,i,a]
    u=y[a,i,2]-FEES[j]
    v=y[a,i,3]-FEES[j]
    active=a>0
    bit=p.b[i]
    size=p.g[2].size
    # Different lotteries have different conditional supports at date three.
    code=(j*16+a)*last.size+last.g[i]
    _,ix,pos=np.unique(code,return_index=True,return_inverse=True)
    w=p.w[i]
    weight=w/np.bincount(pos,weights=w)[pos]
    loc=j*size+p.g[2].g[i]
    scale=w*amount/p.g[2].prob[p.g[2].g[i]]
    def quote(k):
        cost=k*active
        e=U(v-cost,bit[:,3])*weight
        end=V(np.bincount(pos,weights=e),bit[ix,3])[pos]
        q=.5*scale*(U(u-cost,bit[:,2])+U(end,bit[:,2]))
        today=np.bincount(loc,weights=q,minlength=3*size).reshape(3,size)
        return U(p.root_value("gate",today),BASE).mean()
    return quote


def threshold(p,y,row,v,base):
    quote=capped(p,y,row)
    error=float(abs(quote(0.)-v))
    require(error<2.e-11,"price zero")
    if np.all(row[:,:,0]==1.):
        return dict(status="unchanged",error=error)
    if v<=base:
        return dict(status="no_surplus",error=error)
    small,large=0.,.01
    while quote(large)>base:
        large*=2.
        require(large<64.,"finite")
    for _ in range(23):
        z=(small+large)/2.
        if quote(z)>=base:
            small=z
        else:
            large=z
    require(quote(small)>=base and quote(large)<=base,"bracket")
    return dict(status="priced",lo=small,hi=large,error=error)


def panel(k,code,train,states,raw,group,ref,lock,ids):
    s,y,e,c,b,a,cash,err=bank(code,train,states,raw)
    plans,lost=policies(s,lock)
    w,individuals=weights(group)
    results=[]
    people=[]
    n=len(raw)
    for i,row in enumerate(plans):
        x=offers(b[i],a[i])
        z=netvalue(x,cash[i])
        def price(prob,extra=False):
            p=Price(s,y[:,24+i:25+i],prob,"recursive")
            high=Price(s,y[:,ids[i,3]:ids[i,3]+1],prob,"recursive")
            require((ids[i,3:]==ids[i,3]).all(),"bank")
            value=U(high.root_value("gate",high.close),BASE)[0]
            low=sum(apply(p,surface(p,z,fee),row[:,j])for j,fee in enumerate(FEES))/3.
            ce=V(.5*(low+value),BASE)
            if not extra:
                return ce
            charges=[threshold(p,z,r,v,low[0])for r,v in zip(row,low,strict=True)]
            return ce,charges
        ce,charges=price(w,True)
        people.append(np.stack([price(u)for u in individuals]))
        prior=ref["reports"][i]["top"]["2"]["static"]
        err=max(err,abs(float(ce[0])-prior[0]))
        joint=row.mean(1)[:,s.r[2]]
        # Average over all six prices. Upper three prices use the other model unchanged.
        loss=.5*(np.einsum("mna,anh,n->mh",joint,x.mean(2),w)+w@e[0,ids[i,3]])
        err=max(err,float(abs(loss[0]-prior[6:]).max()))
        require(np.allclose(loss[:5,3],loss[0,3],rtol=0.,atol=1.e-12),"shared movement")
        work=.5*((1.-joint[:,:,0])@w)
        reports={name:dict(ce=float(v),loss=l.tolist(),rate=float(t),charge=ch)
                 for name,v,l,t,ch in zip(METHODS,ce,loss,work,charges,strict=True)}
        results.append(reports)
    people=np.mean(people,0)
    contrasts={k+"_"+o:individual(people[:,j]-people[:,h])
               for j,k in enumerate(METHODS) for h,o in enumerate(METHODS) if j!=h}
    require(err<2.e-11 and ref["n"]==n,"control")
    return dict(n=n,groups=len(individuals),missing=lost,error=err,reports=results,people=contrasts)


def run(root):
    start=time.monotonic()
    dest=Path("splice-evaluation.json")
    require(not dest.exists(),"new")
    names=("splice_eval.py","splice-orders.json","tariff-evaluation.json","tree_policy_eval.py",
           "grid_stream.py","tree_exit_eval.py","tariff_eval.py")
    h={k:digest(k)for k in names}
    lock=read(names[1])
    ref=read(names[2])
    check_sources(lock)
    check_sources(ref)
    ids,_,_=references()
    code,train,states=prepare()
    split=panels(root)
    out={}
    for k in NAMES:
        v=panel(k,code,train,states,*split[k],ref["panels"][k],lock,ids)
        print(k,v["people"]["robust_base"],v["error"],time.monotonic()-start,flush=True)
        out[k]=v
    require(all(digest(k)==v for k,v in h.items()),"stable")
    with dest.open("x")as f:
        json.dump(dict(sources=h,panels=out,seconds=time.monotonic()-start),f,indent=2,sort_keys=True,
                  allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
