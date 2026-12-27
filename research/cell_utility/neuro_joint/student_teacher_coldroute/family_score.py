"""Rebuild one-byte gate traffic independently, then score the complete frozen panel."""
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from struct import pack
from time import perf_counter_ns,process_time_ns
import json
import sys
import zlib

import numpy as np
from .bridge import prepare
from .commit import compress,elapsed,pins
from .family import GATES,extra_pins
from .routes import HERE,CASES,SIZES,PERMITS,encode,valid
from .orders import draws,seed_for,FRESH
from .judge import FIELDS,restore,route


def flags(choices,shares):
    if not choices:
        return 0
    panels=[choices[t][size] for t,size in enumerate(shares) if size]
    # Derive the inequalities as total utility rather than positive counts.
    gains=[sum((4 if b else -1) for b in block[2::5]) for block in panels]
    present=sum(gains)
    codes=[True,present>0,max(gains)>0,min(gains)>0,present>5,present==4*sum(shares)]
    return sum(1<<j for j,v in enumerate(codes) if v)


def reconstruct(stream,code,initial):
    q,k=divmod(code,12)
    shares=SIZES[q]
    seal=sha256()
    cursor=0
    replies=bytearray()
    for j,(choices,keys,bindings) in enumerate(stream):
        if j<=initial:
            seal.update(bytes([int(bool(choices))]))
            if choices:
                seal.update(pack("<H",q+(32768 if k>=4 else 0)))
        packet=b"".join(choices[t][i] for t,i in enumerate(shares)) if choices else b""
        seal.update(bytes([len(packet)//5])+packet)
        seal.update(keys)
        seal.update(b"\xff\xff")
        n=len(keys)//2
        selector=flags(choices,shares)
        yield (n,selector,seal,replies)
        cursor+=n
        if choices and k>=4:
            seal.update(bindings)
    seal.update(b"\xff")
    valid(cursor==len(replies))
    yield seal.digest(),replies


def score(groups,stream,arm_table,truth,case,original,frozen):
    _,_,col,num,den,mode,limit,*_=CASES[case]
    records=[]
    account=sha256()
    wire_size=0
    for arm,old in zip(PERMITS[:-1],original,strict=True):
        code,initial=route(arm_table[arm],stream,mode,limit)
        valid(old[0]==code and old[12]==(2 if len(arm_table[arm])==1 else 7))
        q,k=divmod(code,12)
        base=(truth[q]>>k)&1
        offset=0
        iterator=reconstruct(stream,code,initial)
        for _ in groups:
            n,mask,seal,replies=next(iterator)
            data=(base[offset:offset+n].astype(np.uint8)*mask).tobytes()
            seal.update(data)
            replies.extend(data)
            offset+=n
        digest,output=next(iterator)
        account.update(digest)
        account.update(output)
        values=np.frombuffer(output,dtype=np.uint8)
        valid(len(values)==len(base)==offset and np.array_equal(values&1,base))
        bill=old[6:]
        wire_size+=sum(int(bill[j]) for j in (1,2,7,8,9,10,11,12))
        records.append((values,bill))
    valid([account.hexdigest(),wire_size]==frozen)
    # All replies have now been bound. Only this pass matches current labels.
    events=np.asarray([entry for block in groups for entry in block],dtype=np.int64)
    unit=np.r_[0,np.nonzero(np.diff(events[:,2]))[0]+1]
    weight=events[:,3]*5-1
    valid(len(unit)==len(set(events[:,2])))
    out=[]
    for (values,bill),old in zip(records,original,strict=True):
        channels=(values[:,None]>>np.arange(len(GATES)))&1
        profit=np.add.reduceat(channels*weight[:,None],unit,axis=0)
        gross=profit.sum(axis=0)
        harm=(profit<0).sum(axis=0)
        calls=channels.sum(axis=0)
        hits=channels.T@events[:,3]
        valid(np.array_equal(gross,5*hits-calls))
        entry=[]
        for j in range(len(GATES)):
            charge=list(map(int,bill))
            charge[6]+=int(j!=0)
            fee=charge[0] if col==2 else charge[5]+charge[6]
            entry.append([int(old[0]),int(gross[j]),int(harm[j]),int(calls[j]),int(hits[j]),
                          int(gross[j])*den-num*fee,*charge])
        valid(entry[0]==old.tolist())
        out.append(entry)
    return out


def run(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    seed=seed_for("fresh")
    parent=(HERE/"fresh_actions.json").read_bytes()
    old=json.loads(parent)
    actions=(HERE/"family_actions.json").read_bytes()
    trace=json.loads(actions)
    prior=(HERE/"fresh_scores.json").read_bytes()
    fees=json.loads(prior)
    valid(trace["scripts"]==extra_pins() and trace["parent"]==fees["actions"]==sha256(parent).hexdigest())
    valid(old["programs"]==pins() and old["seed"]==sha256(seed).hexdigest())
    valid(trace["arms"]==list(PERMITS[:-1])==fees["arms"][:len(PERMITS)-1])
    valid(trace["gates"]==list(GATES) and fees["fields"]==list(FIELDS))
    prices={}
    for name,(digest,encoded) in fees["pages"].items():
        raw=zlib.decompress(b64decode(encoded,validate=True))
        valid(sha256(raw).hexdigest()==digest)
        prices[name]=np.frombuffer(raw,dtype="<i4").reshape(FRESH,-1,len(FIELDS))
    selected=json.loads((HERE/"choices.json").read_bytes())["routes"]
    pages={name:[] for name in CASES}
    from .native import native,executable
    binary=out/"family_rebuild"
    executable(binary)
    for topic,archive in sorted(restore(repo).items()):
        n,blocks=old["cases"][topic]
        valid(n==len(archive) and len(blocks)==FRESH)
        for j,((key,retry),ref) in enumerate(zip(draws(n,topic,"fresh",seed),blocks,strict=True)):
            valid(ref[:2]==[sha256(bytes(key)).hexdigest(),retry])
            groups=[archive[i] for i in key]
            digest,batch=native(binary,groups)
            valid(digest==ref[2])
            stream=prepare(groups)
            for name,meta in CASES.items():
                if topic==meta[0]:
                    original=prices[name][j,:len(PERMITS)-1,:]
                    page=score(groups,stream,selected[name],batch["mask"],name,original,
                               trace["cases"][name][j])
                    pages[name].append(page)
            if j%8==7:
                print(topic,j+1,flush=True)
    result={k:compress(np.asarray(v,dtype="<i4").tobytes()) for k,v in pages.items()}
    body=dict(actions=sha256(actions).hexdigest(),prior=sha256(prior).hexdigest(),fields=FIELDS,
              arms=PERMITS[:-1],gates=GATES,pages=result)
    with (out/"family_scores.json").open("xb") as f:
        f.write(encode(body))
    with (out/"family_judge_runtime.json").open("xb") as f:
        f.write(encode(elapsed(start,cpu)))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
