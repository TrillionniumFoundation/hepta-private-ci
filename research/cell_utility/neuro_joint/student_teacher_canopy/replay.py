"""Reconstruct all old model inputs from live socket payloads, in both placement orders."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import cost as c,host

p,w,t,check,clock,f=c.p,c.w,c.t,c.check,c.clock,c.f


def expected(mask,commands,fees,batch,epoch,last):
    parents,kids,paths,groups=f.tree(mask)
    frames=Counter()
    edits=0
    for op,version,src,slot,donor,dest,fault in commands:
        if dest:
            i,fee=batch[edits]
            check(i==dest)
            edits+=1
        for j in paths[dest] if dest else p.IDS:
            i=parents[j]
            cost=fee if dest else fees[groups[j],src]
            frames[i,op,version,j,1,w.HEADER.size]+=1
            frames[j,op,version,i,0,cost-w.HEADER.size]+=1
    check(edits==len(batch))
    for j in p.IDS:
        i=parents[j]
        if last:
            frames[i,0,0,j,1,w.HEADER.size]+=1
        else:
            frames[i,f.MOVE,epoch+1,j,1,w.HEADER.size+p.WORD.size]+=1
            frames[j,f.MOVE,epoch+1,i,0,w.HEADER.size]+=1
    return frames


def verify(logs,sequence,commands,fees,batch,rows):
    check(set(logs)==set(p.ALL) and all(len(logs[i])==len(sequence) for i in p.ALL))
    summary=[]
    for epoch,mask in enumerate(sequence):
        last=epoch+1==len(sequence)
        predicted=expected(mask,commands,fees,batch,epoch,last)
        actual=Counter((k,*entry) for k in p.ALL for entry in logs[k][epoch])
        check(actual==predicted and max(predicted.values())==1)
        count=sum(event[-1] for event in actual)
        charge=w.HEADER.size*w.DEVICES if last else c.m.MOVE
        check(count==rows[mask]["base"]+rows[mask]["edits"]+charge)
        per_node=Counter()
        for i,op,v,j,down,size in actual:
            if op==w.CACHED:
                per_node[i]+=size
                per_node[j]+=size
        check(sum(per_node.values())==2*(count-charge))
        summary.append(dict(mode=mask,bytes=count,control=charge,frames=len(actual),
                            root_in_out=per_node[0],peak_worker=max(per_node[i] for i in p.IDS)))
    return summary


def rebuild(raw,commands):
    digests=[]
    for block,cmd in zip(raw,commands,strict=True):
        vals=w.GRAM.unpack(block)
        if cmd[5]:
            vals=w.add(base,vals)
        else:
            base=vals
        digests.append(c.m.old.digest(vals))
    return digests


def run(repo):
    start=clock.now()
    blocks,workers,slots,batch,selection,stamp=c.material(repo)
    rows,fees=c.charges(workers,batch)
    c.archive(rows)
    commands=c.requests(slots)
    (_,truth,_),_=t.prior.s.load(repo)
    prep=clock.timing(start)
    masks=selection["physical"]
    sequences={"forward":[0,*masks,0],"reverse":[0,*reversed(masks),0],"star":[0,f.STAR,0]}
    timing={}
    checks={}
    reference=None
    for label,sequence in sequences.items():
        tick=clock.now()
        answers,events,times=host.transaction(sequence,blocks,commands)
        live=clock.timing(tick)
        tick=clock.now()
        if reference is None:
            reference=answers[0]
            check(rebuild(reference,commands)==truth)
        check(len(answers)==len(sequence) and all(a==reference for a in answers))
        stats=verify(events,sequence,commands,fees,batch,rows)
        checks[label]=dict(steps=stats,wire=sum(row["bytes"] for row in stats),
                           frames=sum(row["frames"] for row in stats),
                           versions=len(commands)*len(sequence),bootstrap=sum(map(len,blocks.values()))+p.N)
        timing[label]=dict(**times,live=live,verify=clock.timing(tick))
        del answers,events
    return dict(selection=stamp,targets=t.root(truth),costs=t.root(rows),
                raw=sha256(b"".join(reference)).hexdigest(),replays=checks),dict(
                material=prep,passes=timing,total=clock.timing(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
