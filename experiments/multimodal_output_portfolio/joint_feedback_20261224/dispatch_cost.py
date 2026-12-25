"""Paid-only versus two equivalent fixed delivery implementations. All arguments from offline staging."""
from dispatch_miss import padded
from itertools import permutations
from time import perf_counter_ns as clock
from dispatch_run import (np,torch,Path,os,sys,json,FEES,prefix,free_column,gate,net_for,pack,offer,
                          bind,reader,check,require,decode,compress,choose,locate,directory,
                          sha,read)

MODES=("paid","live","table")
ORDERS=list(permutations(MODES))


def forecast(net,x,t):
    out=offer(net,x,t)
    return tuple(out[name][out["link"]]for name in ("order","text","physical"))


def alternate(net,x,t,book):
    net.blind=True
    try:
        if book is None:
            return pack(net,x,t)
        u,v,back=directory(x,t)
        loc=locate(book[0],u)
        values=book[1][loc].copy()
        missing=loc<0
        if missing.any():
            values[missing]=padded(net,v[missing],t,4)
        return values[back]
    finally:
        net.blind=False


def full(folder,meta,net,fee,sense,fn,method,book,policy):
    before=clock()
    n=meta["n"]
    x=np.zeros((n,4,15),np.int8)
    answer=[]
    for t in range(3):
        x[:,t]=free_column(folder,meta,t)
        if t<2:
            answer.append(forecast(net,x,t))
    c=prefix(x)
    allow={int(v):True for v in np.unique(c)}
    with (folder/"paid").open("rb")as f:
        count,r,states,bought=gate(sense,f.fileno(),c,(allow,{}),fee)
    require(count==n and bought.all())
    if method=="paid":
        mask=np.zeros(n,np.uint8)
    else:
        # Every frozen fixed row is degenerate. Draw zero is sufficient.
        mask=np.fromiter((choose(fn,int(st),policy.get(int(i),((0,1<<24),)),0)[0]
                         for i,st in zip(4*c+r,states)),dtype=np.uint8,count=n)
    selected=mask!=0
    for t in (2,3):
        if t==3:
            x[:,t]=free_column(folder,meta,t)
        d=x.copy()
        d[:,2,12]=(r//2).astype(np.int8)*2-1
        d[:,2,13]=(r%2).astype(np.int8)*2-1
        q,z,s=forecast(net,d,t)
        if selected.any():
            alt=alternate(net,x[selected],t,None if method=="live" else book[t])
            k=(mask&1)>0
            z[k]=alt[k[selected],:43]
            u=(mask&2)>0
            s[u,0]=alt[u[selected],43]
        answer.append((q,z,s))
    elapsed=clock()-before
    return elapsed,(states,mask,answer)


def compare(p,l,b):
    require(np.array_equal(l[0],p[0]) and np.array_equal(b[0],p[0]) and np.array_equal(b[1],l[1]))
    require(set(np.unique(l[1]).tolist())<={0,2,3})
    for t,(paid,x,y) in enumerate(zip(p[2],l[2],b[2],strict=True)):
        require(all(np.array_equal(a,b)for a,b in zip(x,y,strict=True)))
        require(np.array_equal(x[0],paid[0]) and np.array_equal(x[2][:,1:],paid[2][:,1:]))
        text=((l[1]&1)==0)|(t<2)
        light=((l[1]&2)==0)|(t<2)
        require(np.array_equal(x[1][text],paid[1][text])and np.array_equal(x[2][light],paid[2][light]))


@torch.no_grad()
def run(home,paid,target):
    torch.set_num_threads(1)
    out=Path("dispatch-cost.json")
    require(not out.exists())
    t0=clock()
    meta=read(home/"index.json")
    old=read("dispatch-results.json")
    require(meta["weights"]==sha(home/"weights.pt")==read("motion-training.json")["checkpoint"] and
            meta["book"]==old["table"]["book"]==sha(home/"book.npz")and meta["lock"]==sha("splice-orders.json"))
    weights=torch.load(home/"weights.pt",weights_only=True,map_location="cpu")
    with np.load(home/"book.npz",allow_pickle=False)as d:
        table=dict(d)
    models=[net_for(i//2*4+2+i%2,weights,meta)for i in range(12)]
    f=reader(paid)
    fn=bind(target)
    masks=decode(meta)["fixed"]
    require((masks.max(-1)==(1<<24)).all())
    maps=[[dict(zip(meta["codes"],map(compress,row)))for row in block]for block in masks]
    prep=clock()-t0
    records=[]
    probes=0
    for name in ("train","dev","train_more","dev_more"):
        folder=home/name
        source=meta["panels"][name]
        require(sha(folder/"paid")==source["files"]["paid"])
        x=np.zeros((source["n"],4,15),np.int8)
        for t in range(4):
            x[:,t]=free_column(folder,source,t)
        for i,net in enumerate(models):
            net.blind=False
            book={t:(table[str(t)],table["alternate"+str(t)][i])for t in (2,3)}
            for t in (2,3):
                u,v,_=directory(x,t)
                codes,bank=book[t]
                take=locate(codes,u)
                require((take>=0).all())
                keep=np.arange(len(codes))!=take[0]
                probe=(codes[keep],bank[keep])
                expected=alternate(net,v,t,None)
                require(np.array_equal(alternate(net,v,t,probe),expected))
                probes+=1
            for j,fee in enumerate(FEES):
                order=ORDERS[(i+j)%6]
                got={}
                for mode in order:
                    got[mode]=full(folder,source,net,fee,f,fn,mode,book,maps[i][j])
                compare(*(got[m][1]for m in MODES))
                records.append(dict(panel=name,match=i,fee=fee,order=order,
                                    ns={m:got[m][0]for m in MODES},calls=source["n"],
                                    active=int(np.count_nonzero(got["live"][1][1]))))
        print(name,len(records),round((clock()-t0)*1.e-9,2),flush=True)
    names=["DISPATCH_COST.md","dispatch_cost.py","dispatch_miss.py","dispatch-miss.json","dispatch-results.json","dispatch_run.py",
           "dispatch_table.py","dispatch-build.json","sense-build.json","native_dispatch.py","sense_batch.py"]
    with out.open("x")as h:
        json.dump(dict(sources={k:sha(k)for k in names},prep_ns=prep,probes=probes,records=records,
                       seconds=(clock()-t0)*1.e-9),h,indent=2,sort_keys=True,allow_nan=False)
        print(file=h)


if __name__=="__main__":
    run(Path(os.environ["TABLE_HOME"]),Path(sys.argv[1]),Path(sys.argv[2]))
