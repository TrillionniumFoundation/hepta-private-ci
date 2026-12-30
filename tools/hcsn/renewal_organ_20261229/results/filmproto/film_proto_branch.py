"""Sparse old-winner-dependent corrections for a causal sequence of insertions.
All operations are on observable candidate costs and public prototype identities."""
from pathlib import Path
import sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_joint import *
from film_proto_stream import compare_prediction


def start(cols):
    return [(cols.copy(),np.zeros(len(cols),dtype='i8'),{})]


def address_key(keys,i,j):
    return keys(i,j) if callable(keys) else keys[j]


def advance(state,A,rank,ids,version,keys,availability=None):
    cols,drive,gate=version
    where=np.ix_(ids,cols)
    frame=A[where]
    if availability is not None:frame=np.where(availability[:,cols],frame,INF)
    changed=np.where(frame<INF,frame-drive,INF)
    if state is not None and gate:
        for i,j in enumerate(state[0]):
            for k,b in gate.get(address_key(keys,ids[i],j),()):
                if frame[i,k]<INF:changed[i,k]=frame[i,k]-b
    value=changed.min(axis=1)
    tied=changed==value[:,None]
    raw=np.where(tied,frame,INF).min(axis=1)
    address=cols[np.where(tied&(frame==raw[:,None]),rank[where],INF).argmin(axis=1)]
    if state is None:
        check(np.all(value<INF),'initial bank incomplete')
        return address,value
    old,price=state
    pick=value<price
    return np.where(pick,address,old),np.where(pick,value,price)


def run(history,A,rank,ids,keys,availability=None):
    state=None
    for version in history:
        state=advance(state,A,rank,ids,version,keys,availability)
    return state


def new_version(history,A,rank,previous,added,template,keys,desired):
    """Only the unedited previous response addresses are used to form keys.
    A key selects a sparse row of threshold corrections, never a target label."""
    check(set(template[previous]).isdisjoint(set(template[added])),'whole-template batch')
    snapshots=[]
    rows=np.arange(len(template))
    for mask in (None,rows[None,:]!=previous[:,None],template[rows][None,:]!=template[previous,None]):
        snapshots.append(run(history,A,rank,previous,keys,mask))
    caps={}
    fresh=A[np.ix_(previous,added)]
    for addresses,cost in snapshots:
        for i,j in enumerate(addresses):
            k=address_key(keys,previous[i],j)
            limit=caps.setdefault(k,desired.copy())
            np.minimum(limit,np.where(fresh[i]<INF,fresh[i]-cost[i],INF),out=limit)
    table={k:[(int(i),int(row[i])) for i in np.flatnonzero(row<desired)]
           for k,row in caps.items() if np.any(row<desired)}
    version=added.copy(),desired.copy(),table
    stats=Counter(written_pairs=sum(map(len,table.values())),keys=len(table),fresh=len(added),
         table_capacity=len(caps)*len(added),checked_cells=3*len(previous)*len(added))
    for s in snapshots:
        out,cost=advance(s,A,rank,previous,version,keys)
        check(np.array_equal(s[0],out) and np.array_equal(s[1],cost),'state changed')
        unprotected=advance(s,A,rank,previous,(added,desired,{}),keys)
        stats['protected']+=len(out)
        stats['blocked_switches']+=int((s[0]!=unprotected[0]).sum())
    # Tightness certificates. Every stored cell has at least one exact tie.
    for k,row in table.items():
        hit=np.zeros(len(row),bool)
        positions=[i for i,v in row]
        for addr,value in snapshots:
            match=np.array([address_key(keys,previous[i],j)==k for i,j in enumerate(addr)])
            if np.any(match):
                delta=fresh[match][:,positions]-value[match,None]
                hit|=np.any(delta==[v for i,v in row],axis=0)
        check(np.all(hit),'non-tight entry')
        stats['tight']+=int(hit.sum())
    return version,stats


def stream(pack,data,ordered,drive):
    A,rank,x=pack
    sub,tmp,roles,dom,graph=data
    blocks=[np.flatnonzero(np.isin(tmp,z)) for z in np.array_split(ordered,5)]
    records={}
    for level,keys in [('one',[0]*len(tmp)),('head',[q[0] for q in roles]),
                       ('route',list(roles)),('prototype',list(range(len(tmp))))]:
        index=blocks[0]
        history=start(index)
        saves=[];totals=Counter();details=[]
        for cols in blocks[1:]:
            # Score the next group before revealing its new prototype columns.
            base=index[decide(A[np.ix_(cols,index)],rank[np.ix_(cols,index)])]
            pred,_=run(history,A,rank,cols,keys)
            metrics=compare_prediction(base,pred,roles,sub,x,cols)
            saves.append((index.copy(),run(history,A,rank,index,keys)))
            larger=np.r_[index,cols]
            target=np.zeros(len(cols),dtype='i8')
            if drive:target=density(A[np.ix_(larger,larger)],tmp[larger],
                          sub[larger],roles[larger])[len(index):]
            step,receipt=new_version(history,A,rank,index,cols,tmp,keys,target)
            history.append(step)
            index=larger
            totals.update(metrics);totals.update(receipt)
            details.append(dict(scores=metrics,edits=receipt))
        for previous,want in reversed(saves):
            history.pop()
            got=run(history,A,rank,previous,keys)
            check(all(np.array_equal(a,b) for a,b in zip(got,want)),'rollback')
            totals['rollback']+=1
        records[level]=dict(total=totals,epochs=details)
    return records


def audit(book,utter,rules,dictionary,evidence):
    data=load(book,utter,rules,dictionary)
    sub,tmp,y,dom,g=data
    cand,ctx=bind(evidence,'mixed')
    pack=reduce(cand,ctx,dom,y)
    ordered=list(dict.fromkeys(tmp.tolist()))
    return {tag:{'zero':stream(pack,data,keys,False),'density':stream(pack,data,keys,True)}
            for tag,keys in [('forward',ordered),('reverse',ordered[::-1])]} 


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),indent=2,sort_keys=True))
