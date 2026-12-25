"""Reuse only pure fixed HIA selections and distinct paid neural histories."""
from itertools import permutations
from time import perf_counter_ns as clock

from dispatch_cost import (np,torch,os,sys,Path,json,FEES,free_column,prefix,net_for,gate,
                           read,sha,reader,bind,decode,compress,require,forecast,full,compare,
                           offer,choose,alternate)
from dispatch_table import keys,locate

Q=1<<24
MODES=("paid","table","memo")
ORDERS=list(permutations(MODES))


def resolve(states,code,lookup,fn,counter):
    # A single block has one paid state. Validate every state and every action
    # row. An unseen fine prefix falls back to paid, even if all other rows agree.
    v=int(states[0])
    require((states==v).all() and 1536<=v<=1792)
    words,which=lookup
    pos=locate(words,code)
    choices=np.r_[which,np.uint8(0)][pos]
    result=np.zeros(8,np.uint8)
    for k in np.unique(choices):
        out,n=choose(fn,v,((int(k),Q),),0)
        counter[0]+=n
        result[k]=out
    return result[choices]


def schedule(policy):
    words=np.array(sorted(policy))
    rows=[policy[k]for k in words]
    require(all(len(r)==1 and r[0][1]==Q and r[0][0] in (2,3)for r in rows))
    return words,np.array([r[0][0]for r in rows],np.uint8)


def memo(folder,spec,net,fee,sense,fn,book,policy):
    before=clock()
    n=spec["n"]
    x=np.zeros((n,4,15),np.int8)
    answer=[]
    meter=[0,0,0]
    for t in range(3):
        x[:,t]=free_column(folder,spec,t)
        if t<2:
            answer.append(forecast(net,x,t))
    c=prefix(x)
    allow={int(v):True for v in np.unique(c)}
    with (folder/"paid").open("rb")as f:
        count,r,states,bought=gate(sense,f.fileno(),c,(allow,{}),fee)
    require(count==n and bought.all() and (states==1792-fee).all())
    mask=resolve(states,4*c+r,policy,fn,meter)
    for t in (2,3):
        if t==3:
            x[:,t]=free_column(folder,spec,t)
        d=x.copy()
        d[:,2,12]=(r//2).astype(np.int8)*2-1
        d[:,2,13]=(r%2).astype(np.int8)*2-1
        z=offer(net,d,t)
        link=z["link"]
        ix=np.empty(len(z["order"]),np.int64)
        ix[link]=np.arange(n)
        require(np.array_equal(mask[ix[link]],mask))
        m=mask[ix]
        selected=m!=0
        rows=x[ix[selected]]
        if len(rows):
            u,v=book[t]
            loc=locate(u,keys(rows,t))
            missing=loc<0
            a=v[loc].copy()
            if missing.any():
                a[missing]=alternate(net,rows[missing],t,book[t])
            meter[1]+=len(loc)
            meter[2]+=int(missing.sum())
            word=(m&1)>0
            z["text"][word]=a[word[selected],:43]
            z["physical"][selected,0]=a[:,43]
        answer.append(tuple(z[k][link]for k in ("order","text","physical")))
    elapsed=clock()-before
    return elapsed,(states,mask,answer),meter


@torch.no_grad()
def run(home,paid,target):
    torch.set_num_threads(1)
    out=Path("dispatch-memo.json")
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
    compact=[[schedule(v)for v in row]for row in maps]
    rejects=0
    for test in (lambda:schedule({1:((2,1),(3,Q))}),lambda:schedule({0:((8,Q),)}),
                 lambda:resolve(np.array([1792,1791]),np.array([0,1]),compact[0][0],fn,[0]),
                 lambda:resolve(np.array([1024]),np.array([0]),compact[0][0],fn,[0])):
        try:
            test()
        except ValueError:
            rejects+=1
    require(rejects==4)
    prep=clock()-t0
    records=[]
    for name in ("train","dev","train_more","dev_more"):
        folder=home/name
        spec=meta["panels"][name]
        require(sha(folder/"paid")==spec["files"]["paid"])
        for i,net in enumerate(models):
            net.blind=False
            book={t:(table[str(t)],table["alternate"+str(t)][i])for t in (2,3)}
            for j,fee in enumerate(FEES):
                order=ORDERS[(i+j)%6]
                got={}
                for mode in order:
                    args=folder,spec,net,fee,f,fn
                    if mode=="memo":
                        got[mode]=memo(*args,book,compact[i][j])
                    else:
                        got[mode]=full(*args,mode,book,maps[i][j])
                compare(*(got[m][1]for m in MODES))
                records.append(dict(panel=name,match=i,fee=fee,order=order,counts=got["memo"][2],
                                    ns={m:got[m][0]for m in MODES},calls=spec["n"],
                                    active=int(np.count_nonzero(got["memo"][1][1]))))
        print(name,len(records),round((clock()-t0)*1.e-9,2),flush=True)
    names=["MEMO.md","dispatch_memo.py","dispatch-cost.json","dispatch_cost.py","dispatch-results.json",
           "dispatch_run.py","dispatch_table.py","native_dispatch.py","dispatch_miss.py"]
    with out.open("x")as h:
        json.dump(dict(sources={k:sha(k)for k in names},prep_ns=prep,refused=rejects,records=records,
                       seconds=(clock()-t0)*1.e-9),h,indent=2,sort_keys=True,allow_nan=False)
        print(file=h)


if __name__=="__main__":
    run(Path(os.environ["TABLE_HOME"]),Path(sys.argv[1]),Path(sys.argv[2]))
