"""Independent Cartesian check of the shared-table maxima on two branch subpanels."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import sys
import json

import numpy as np

from .routes import HERE,SIZES,CASES,valid,encode
from .native import inventory,native,executable
from .orders import draws,seed_for,FRESH
from .family_report import tables,baselines
from .commit import elapsed

M=len(SIZES)*12


def cartesian(groups,limit=40):
    """Each group yields (net vector, strict-win vector), one per side, after joint prices."""
    max_total=max_count=count_total=0
    joint=None
    cardinality=0
    for sides in groups:
        if len(sides)==1:
            y=np.array([0])
            z=np.array([0])
        else:
            y,z=sides[1]
        sums,wins=sides[0]
        valid(len(sums)>0 and len(y)>0)
        for start in range(0,len(sums),256):
            # Bounding each slab avoids keeping the full pair matrix in memory.
            sx=sums[start:start+256,None]+y
            wx=wins[start:start+256,None]+z
            cardinality+=sx.size
            maximum=int(sx.max())
            most=int(wx.max())
            score=int(sx[wx==most].max())
            max_total=max(max_total,maximum)
            max_count,count_total=max((max_count,count_total),(most,score))
            if most>=limit:
                value=int(sx[wx>=limit].max())
                joint=value if joint is None else max(joint,value)
    return (max_total,max_count,count_total,joint),cardinality


def matrices(blocks,tab):
    # Compute unit-level gross and family minima from a different archive parser.
    batches=[len(b) for b in blocks]
    edges=np.cumsum([0,*batches[:-1]])
    ordered=[e for b in blocks for e in b]
    truth=np.array([4 if y else -1 for _,_,_,y in ordered])
    customer=np.array([s for _,_,s,_ in ordered])
    events=np.where(np.r_[True,customer[1:]!=customer[:-1]])[0]
    starts=np.flatnonzero(np.isin(events,edges))
    valid(len(starts)==len(batches))
    gains=[]
    bad=[]
    for model in range(12):
        reward=((tab["mask"] & (1<<model))!=0)*truth
        g=np.add.reduceat(reward,edges,axis=1)
        worst=np.minimum.reduceat(np.add.reduceat(reward,events,axis=1),starts,axis=1)
        valid(np.max(np.abs(g))<32768)
        gains.append(g.astype("<i2"))
        bad.append(worst<0)
    n=len(blocks)
    return (np.stack(gains,axis=1).reshape(M,n),np.stack(bad,axis=1).reshape(M,n))


def keys(blocks):
    # Explicit per-lane odd-quantile sampling. A fixed base 13 encodes all positive counts.
    lanes=[[],[],[]]
    folded=[]
    separate=[]
    wait=events=0
    sizes=np.asarray(SIZES)
    for family in blocks:
        digits=[]
        if any(len(x)<24 for x in lanes):
            wait+=1
            events+=len(family)
            digits=[np.zeros(len(sizes),dtype=int)]*3
        else:
            for t,old in enumerate(lanes):
                out=[0]
                for n in range(1,13):
                    out.append(sum(old[len(old)*j//(2*n)] for j in range(1,2*n,2)))
                digits.append(np.take(out,sizes[:,t]))
        folded.append(sum(digits))
        separate.append(digits[0]*169+digits[1]*13+digits[2])
        for _,t,_,yes in family:
            lanes[t].append(yes)
    return (np.asarray(folded,dtype="<u2").T,np.asarray(separate,dtype="<u2").T,wait,events)


def reduce_orders(profits,losses,code):
    # Different indexing from the optimizer. Temporarily keep per-order eligible
    # reward and mark a physical class as locally useful only after its own veto.
    n,m,g=profits.shape
    valid(m==M and code.shape==(n,len(SIZES),g))
    local=np.zeros((n,m),dtype=np.int64)
    keep=np.zeros((n,m),dtype=np.int64)
    count=np.zeros(m,dtype=np.int64)
    for q in range(len(SIZES)):
        keys=code[:,q,:]
        distinct,inverse=np.unique(keys.ravel(),return_inverse=True)
        local_keys=inverse.reshape(n,g)
        slots=slice(q*12,q*12+12)
        matrix=profits[:,slots,:]
        failed=losses[:,slots,:]
        totals=np.zeros((n,12,len(distinct)),dtype=np.int64)
        excluded=np.zeros_like(totals,dtype=bool)
        row=np.arange(n)[:,None,None]
        leg=np.arange(12)[None,:,None]
        cursor=(row,leg,local_keys[:,None,:])
        np.add.at(totals,cursor,matrix)
        np.logical_or.at(excluded,cursor,failed)
        totals[excluded]=0
        valid(totals.min()>=0)
        local[:,slots]=totals.sum(axis=2)
        veto=excluded.any(axis=0)
        count[slots]=((totals.sum(axis=0)>0)&veto).sum(axis=1)
        totals[:,veto]=0
        keep[:,slots]=totals.sum(axis=2)
    return keep,local,count


def audit_grid(parts,visible,scale,unit,prior,records,mode,groups,selector):
    # parts store one net matrix per branch. All prices are paid on every order.
    cells=0
    for bidx,tag in enumerate(("frozen","expanded")):
        target=prior[bidx]
        summed=int(target.sum())
        for paid,price in enumerate(("free","paid")):
            entry=records[selector+"/"+tag+"/"+price]
            valid(entry["benchmark"]==summed)
            tariff=unit*paid
            def bills():
                selected=np.r_[np.flatnonzero(visible),-1]
                sz=np.r_[scale,0]
                widths=np.unique(sz[selected]) if tariff else [0]
                choices={s:selected[sz[selected]==s] if tariff else selected for s in widths}
                from itertools import product
                for pair in product(widths,repeat=len(parts)):
                    fee=tariff*(sum(pair)+(3 if len(parts)==1 else 8))
                    views=[]
                    for k,(block,indices) in enumerate(zip(parts,groups,strict=True)):
                        matrix=block[:,choices[pair[k]]]-fee
                        views.append((matrix.sum(axis=0),(matrix>target[indices,None]).sum(axis=0)))
                    yield views
            if paid==0 or tariff:
                (best,wins,wins_net,joint),volume=cartesian(bills())
                cells+=volume
            valid(entry["best"][0]==best and entry["most"][:2]==[wins_net,wins])
            valid((joint is None)==(entry["joint"] is None))
            if joint is not None:
                valid(joint==entry["joint"][0])
            valid(entry["passes"]==(joint is not None and joint>summed))
            for item in ("best","most","joint"):
                chosen=entry[item]
                if chosen is None:
                    continue
                codes=chosen[2:-1]
                valid(len(codes)==len(parts) and all(c==-1 or visible[c] for c in codes))
                cost=0 if max(codes)==-1 else tariff*((3 if len(codes)==1 else 8)+sum(
                     scale[c] for c in codes if c!=-1))
                valid(cost==chosen[-1])
                got=won=0
                for code,values,ix in zip(codes,parts,groups,strict=True):
                    v=values[:,code]-cost
                    got+=int(v.sum())
                    won+=int((v>target[ix]).sum())
                valid([got,won]==chosen[:2])
    return cells


def check_endpoints(candidates,scope,profit,failed,key,retained):
    # Independently rebuild retained gross per order, using plain dictionaries.
    for head in candidates:
        blocked=set()
        for order in scope:
            for family,loss in enumerate(failed[order,head]):
                if loss:
                    blocked.add(int(key[order,head//12,family]))
        for row,order in enumerate(scope):
            value=0
            for family,gross in enumerate(profit[order,head]):
                if int(key[order,head//12,family]) not in blocked:
                    valid(not failed[order,head,family])
                    value+=int(gross)
            valid(value==retained[row,head])


def audit_topic(topic,archive,old,results,targets,binary):
    n,orders=old["cases"][topic]
    valid(n==len(archive) and len(orders)==FRESH)
    packed=[]
    for (keys_row,retry),ref in zip(draws(n,topic,"fresh",seed_for("fresh")),orders,strict=True):
        valid(ref[:2]==[sha256(bytes(keys_row)).hexdigest(),retry])
        blocks=[archive[j] for j in keys_row]
        token,table=native(binary,blocks)
        valid(ref[2]==token)
        packed.append((*matrices(blocks,table),*keys(blocks),table["fees"]))
    gain,bad,pooled,split,wait,events,fees=map(np.stack,zip(*packed))
    del packed
    sizes=np.repeat(np.asarray(SIZES),12,axis=0)
    sources=(sizes>0).sum(axis=1)
    length=sizes.sum(axis=1)
    widths=[np.zeros(M,dtype=int),(length+8)//8,((sizes+1).prod(axis=1)+7)//8]
    checks=0
    endpoints=0
    cells=0
    chosen={k:m for k,m in CASES.items() if m[0]==topic}
    (rule,)={x[5] for x in chosen.values()}
    yes={"short":wait==1,"long":wait>1,"count":events>117}[rule]
    for p,indices in (("static",[np.arange(FRESH)]),("switched",[np.flatnonzero(yes),np.flatnonzero(~yes)])):
        for index,(key,labels) in enumerate((("original",pooled*0),("pooled",pooled),("split",split))):
            data=[reduce_orders(gain[v],bad[v],labels[v]) for v in indices]
            for side,orders in enumerate(indices):
                witnesses=set()
                for name in chosen:
                    for section,row in results[name]["bounds"].items():
                        if section.startswith(p+"/"+key+"/"):
                            for term in ("best","most","joint"):
                                candidate=row[term]
                                if candidate is not None and candidate[2+side]>=0:
                                    witnesses.add(candidate[2+side])
                check_endpoints(witnesses,orders,gain,bad,labels,data[side][0])
                endpoints+=len(witnesses)
            for name,(_,exact,col,price,den,*_) in chosen.items():
                old_record=results[name]
                cost=np.repeat(fees[:,:,1].astype(np.int64),12,axis=1) if col==2 else np.repeat(
                       fees[:,:,10:16].astype(np.int64),2,axis=2).reshape(FRESH,M)
                parts=[np.column_stack([kept*den-price*cost[ix],np.zeros(len(ix),dtype=np.int64)])
                       for (kept,_,_),ix in zip(data,indices,strict=True)]
                for scope in ("bound","basic"):
                    for label,mask in (("single",sources==1),("double",sources==2),
                                       ("fewer",sources<=2),("triple",sources==3)):
                        visible=mask&((length==12) if exact else True)
                        if scope=="basic":
                            visible&=np.arange(M)%12<4
                        tag="/".join((p,key,scope,label))
                        for side,(kept,local,counts) in enumerate(data):
                            stats=old_record["conflicts"][tag][side]
                            valid(stats==dict(orders=len(kept),heads=int(visible.sum()),
                                blocked_heads=int((counts[visible]>0).sum()),
                                conflict_keys=int(counts[visible].sum()),
                                lost=int((local[:,visible]-kept[:,visible]).sum())))
                        cells+=audit_grid(parts,visible,widths[index],price if col==7 else 0,
                                         targets[name],old_record["bounds"],key,indices,tag)
                        checks+=4
    return dict(groups=checks,cells=cells,first=int(yes.sum()),witnesses=endpoints)


def check(repo,out):
    raw=(HERE/"shared.json").read_bytes()
    proof=json.loads(raw)
    for file,digest in proof["digests"].items():
        valid(sha256((HERE/file).read_bytes()).hexdigest()==digest)
    old=json.loads((HERE/"fresh_actions.json").read_bytes())
    targets={case:baselines(page)[:2] for case,page in tables()}
    binary=out/"sharedcheck"
    executable(binary)
    audits={}
    for topic,archive in inventory(repo).items():
        audits[topic]=audit_topic(topic,archive,old,proof["work"],targets,binary)
        print(topic,audits[topic],flush=True)
    return dict(source=sha256(raw).hexdigest(),verified=audits)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    folder=Path(sys.argv[2])
    result=check(Path(sys.argv[1]),folder)
    result["time"]=elapsed(start,cpu)
    with (folder/"shared_checked.json").open("xb") as f:
        f.write(encode(result))
