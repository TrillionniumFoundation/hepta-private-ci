"""A finite superset for two bought bits without using the evaluation population."""
from dispatch_index import (clock,os,sys,Path,json,read,sha,require,torch,np,net_for,reader,bind,
                            decode,schedule,compress,FEES,compare,execute,match,free_column,build,
                            locate,extend,MODES)
from dispatch_table import directory
from itertools import permutations


def expand(x,t):
    if t<2:
        return x
    clean=x.copy()
    clean[:,2,12:14]=0
    _,prefix,_=directory(clean,t)
    y=np.repeat(prefix,4,axis=0)
    extend(y,np.tile(np.arange(4,dtype=np.uint8),len(prefix)))
    return y


def full_support(home,meta,models):
    n=meta["n"]
    x=np.zeros((n,4,15),np.int8)
    table=[]
    width=[]
    used=0
    for t in range(4):
        x[:,t]=free_column(home,meta,t)
        d=expand(x,t)
        rows=[build(net,d,t)for net in models]
        keys=rows[0][0]
        require(all(np.array_equal(u,keys)for u,_ in rows))
        arrays=tuple(np.stack(z)for z in zip(*(r[1]for r in rows)))
        table.append((keys,arrays))
        width.append(len(keys))
        used+=keys.nbytes+sum(v.nbytes for v in arrays)
    return table,width,used


def check_old(home,spec,models,sense,table):
    from dispatch_index import train
    original,width,used=train(home,spec,models,sense)
    prior=read("dispatch-index.json")
    require(prior["width"]==width and prior["bytes"]==used)
    checked=0
    for (codes,data),(new,expanded)in zip(original,table,strict=True):
        k=locate(new,codes)
        require((k>=0).all())
        for old,h in zip(data,expanded,strict=True):
            require(np.array_equal(old,h[:,k]))
            checked+=old.size
    return checked


@torch.no_grad()
def run(home,paid,path):
    torch.set_num_threads(1)
    out=Path("dispatch-closure.json")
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
    start=clock()
    table,width,size=full_support(home/"train",meta["panels"]["train"],models)
    prep=clock()-start
    require(width==[8,52,416,1024])
    for key,spec in meta["panels"].items():
        require(sha(home/key/"paid")==spec["files"]["paid"])
    parity=check_old(home/"train",meta["panels"]["train"],models,sense,table)
    print("expanded",width,size,prep,parity,flush=True)
    rows=[]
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
    names=["CLOSURE.md","dispatch_closure.py","dispatch_index.py","dispatch-index.json",
           "dispatch-memo.json","dispatch_cost.py","dispatch_table.py","dispatch-results.json"]
    with out.open("x")as f:
        json.dump(dict(sources={k:sha(k)for k in names},width=width,bytes=size,prep_ns=prep,
                       training_reads=0,control_reads=meta["panels"]["train"]["n"],checked=parity,
                       records=rows,seconds=(clock()-t0)/1.e9),f,indent=2,sort_keys=True,allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["TABLE_HOME"]),Path(sys.argv[1]),Path(sys.argv[2]))
