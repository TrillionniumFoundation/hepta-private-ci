"""Symmetric paid precomputation. The table key includes only observations released to date."""
from types import SimpleNamespace
from dispatch_memo import (clock,os,sys,json,Path,torch,np,read,sha,require,bind,reader,
    net_for,free_column,offer,gate,prefix,locate,compare,FEES,decode,compress,schedule,resolve,alternate)
from dispatch_table import add

MODES=("live","single","pair")


def codes(x,t):
    z=x[:,0,:4].argmax(1).astype(np.int64)
    for j in range(t+1):
        z=z*512+add(x,j)
    return z


def build(net,x,t):
    code=codes(x,t)
    u,h,back=np.unique(code,return_index=True,return_inverse=True)
    require(np.array_equal(x[h,:t+1][back],x[:,:t+1]))
    current=offer(net,x[h],t)
    rows=tuple(current[k][current["link"]] for k in ("order","text","physical"))
    return u,rows


def extend(x,r):
    x[:,2,12]=(r//2).astype(np.int8)*2-1
    x[:,2,13]=(r%2).astype(np.int8)*2-1


def activate(d):
    path=prefix(d)
    allow={int(v):True for v in np.unique(path)}
    return path,(allow,{})


def train(home,spec,models,sense):
    n=spec["n"]
    x=np.zeros((n,4,15),np.int8)
    table=[]
    width=[]
    used=0
    for t in range(4):
        x[:,t]=free_column(home,spec,t)
        if t==2:
            c,pay=activate(x)
            with (home/"paid").open("rb")as f:
                num,r,states,paid=gate(sense,f.fileno(),c,pay,0)
                require(num==n and paid.all() and (states==1792).all())
            extend(x,r)
        rows=[build(net,x,t)for net in models]
        require(all(np.array_equal(u,rows[0][0])for u,_ in rows))
        keys=rows[0][0]
        tables=tuple(np.stack(z)for z in zip(*(r[1]for r in rows)))
        used+=keys.nbytes+sum(a.nbytes for a in tables)
        table.append((keys,tables))
        width.append(len(keys))
    return table,width,used


def cold(net,x,t):
    # Keep at least four history slots per lane when there is only one new prefix.
    u,h,back=np.unique(codes(x,t),return_index=True,return_inverse=True)
    k=len(u)
    width=max(4,(k+3)//4)
    a=np.zeros((4*width,4,15),np.float32)
    a[:k,:t+1]=x[h,:t+1]
    batch=torch.from_numpy(a.reshape(4,width,4,15))
    original=net.encode
    def chosen(view):
        require(view.shape==batch.shape)
        return original(batch)
    net.encode=chosen
    try:
        q,z,p=net.deliver(SimpleNamespace(features=batch[0]),True,"on")
    finally:
        net.encode=original
    def expand(y):
        return y[:,:,t].flatten(0,1)[:k].numpy()[back]
    return (expand(q)*2**24).astype(np.uint32),expand(z),expand(p)


def execute(home,spec,fee,sense,fn,net,m,table,blind,rule,mode):
    t0=clock()
    n=spec["n"]
    x=np.zeros((n,4,15),np.int8)
    answer=[]
    jobs=[0]
    lost=[0]*4
    mask=np.zeros(n,np.uint8)
    for t in range(4):
        x[:,t]=free_column(home,spec,t)
        if t==2:
            c,pay=activate(x)
            with (home/"paid").open("rb")as f:
                j,r,states,paid=gate(sense,f.fileno(),c,pay,fee)
            require(j==n and paid.all() and (states==1792-fee).all())
            if mode=="pair":
                mask=resolve(states,4*c+r,rule,fn,jobs)
            extend(x,r)
        if mode=="live":
            z=offer(net,x,t)
            values=tuple(z[k][z["link"]]for k in ("order","text","physical"))
        else:
            keys,stock=table[t]
            loc=locate(keys,codes(x,t))
            missing=loc<0
            values=tuple(v[m,loc]for v in stock)
            if missing.any():
                lost[t]=int(missing.sum())
                for v,a in zip(values,cold(net,x[missing],t),strict=True):
                    v[missing]=a
        if t>=2 and mode=="pair":
            use=mask!=0
            f=x[use].copy()
            f[:,2,12:14]=0
            keys,source=blind[t]
            row=locate(keys,codes(f,t))
            if (row<0).any():
                fresh=alternate(net,f,t,blind[t])
            else:
                fresh=source[row]
            words=(mask&1)>0
            values[1][words]=fresh[words[use],:43]
            values[2][use,0]=fresh[:,43]
        answer.append(values)
    ns=clock()-t0
    return ns,(states,mask,answer),lost,jobs[0]


def match(folder,spec,net,single,masked):
    states,mask,answers=masked
    x=np.zeros((spec["n"],4,15),np.int8)
    reference=[]
    for t,(q,z,p) in enumerate(single[2]):
        x[:,t]=free_column(folder,spec,t)
        z,p=z.copy(),p.copy()
        if t>=2:
            v=alternate(net,x,t,None)
            text=(mask&1)>0
            z[text]=v[text,:43]
            p[mask!=0,0]=v[mask!=0,43]
        reference.append((q,z,p))
    compare(single,(states,mask,reference),masked)


@torch.no_grad()
def run(home,paid,path):
    torch.set_num_threads(1)
    out=Path("dispatch-index.json")
    require(not out.exists())
    t0=clock()
    meta=read(home/"index.json")
    require(meta["weights"]==sha(home/"weights.pt")==read("motion-training.json")["checkpoint"] and
            meta["book"]==sha(home/"book.npz") and meta["lock"]==sha("splice-orders.json"))
    w=torch.load(home/"weights.pt",weights_only=True,map_location="cpu")
    models=[net_for(i//2*4+2+i%2,w,meta)for i in range(12)]
    for net in models:
        net.blind=False
    with np.load(home/"book.npz",allow_pickle=False)as f:
        orig=dict(f)
    sense=reader(paid)
    fn=bind(path)
    masks=decode(meta)["fixed"]
    laws=[[schedule(dict(zip(meta["codes"],map(compress,row))))for row in block]for block in masks]
    for key,spec in meta["panels"].items():
        require(sha(home/key/"paid")==spec["files"]["paid"])
    start=clock()
    table,width,size=train(home/"train",meta["panels"]["train"],models,sense)
    prep=clock()-start
    print("trained",width,size,prep,flush=True)
    rows=[]
    from itertools import permutations
    for key in ("train","dev","train_more","dev_more"):
        spec=meta["panels"][key]
        for m,net in enumerate(models):
            blind={t:(orig[str(t)],orig["alternate"+str(t)][m])for t in (2,3)}
            for j,fee in enumerate(FEES):
                got={}
                order=list(permutations(MODES))[(m+j)%6]
                for mode in order:
                    got[mode]=execute(home/key,spec,fee,sense,fn,net,m,table,blind,laws[m][j],mode)
                live=got["live"][1]
                compare(live,live,got["single"][1])
                match(home/key,spec,net,live,got["pair"][1])
                require(got["pair"][2]==got["single"][2])
                rows.append(dict(panel=key,match=m,fee=fee,order=order,ns={k:b[0]for k,b in got.items()},
                           misses=got["pair"][2],calls=spec["n"],decisions=got["pair"][3],
                           active=int(np.count_nonzero(got["pair"][1][1]))))
        print(key,len(rows),(clock()-t0)/1.e9,flush=True)
    names=["INDEX.md","dispatch_index.py","dispatch_memo.py","dispatch-memo.json","dispatch_cost.py",
           "dispatch_miss.py","dispatch_table.py","dispatch-results.json"]
    with out.open("x")as f:
        json.dump(dict(sources={k:sha(k)for k in names},width=width,bytes=size,prep_ns=prep,
                       training_reads=meta["panels"]["train"]["n"],records=rows,
                       seconds=(clock()-t0)/1.e9),f,indent=2,sort_keys=True,allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["TABLE_HOME"]),Path(sys.argv[1]),Path(sys.argv[2]))
