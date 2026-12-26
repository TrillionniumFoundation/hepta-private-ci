"""A paused local peer per producer. Separate audit reports are read only after sealing."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
from time import perf_counter_ns

from .protocol import (Round,M,B,PREFIX,HERE,pins,GROUPS,OBS,WAIT,one,check)
from ..trial.train import read,dump,seed_at
from ..trial.account import curve,SCALE

MODES=("adaptive","straight","reverse","alternating")


def messages(procs,group):
    ledger=Round(group)
    seen=[[] for _ in procs]
    def collect():
        for j,child in enumerate(procs):
            frame=child.stdout.read(OBS.size)
            ledger.receive(j,frame)
            seen[j].append(frame.hex())
    def send(flag):
        for child in procs:
            child.stdin.write(b"1" if flag else b"0")
            child.stdin.flush()
    collect()
    flag=ledger.seal()
    if flag:
        send(True)
        collect()
    decision=ledger.use(ledger.decide())
    send(False)
    for child in procs:
        check(not child.stdout.read(1))
        check(child.wait()==0)
    return seen,decision


def producer_group(src,model,folder,group):
    procs=[]
    try:
        for j in range(M):
            procs.append(sp.Popen([sys.executable,"-B","-m","budget159.service.collect.worker",
                                   str(src),str(model),str(folder),group,str(j)],
                                  stdin=sp.PIPE,stdout=sp.PIPE))
        return messages(procs,group)
    finally:
        for child in procs:
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stdin.close()
            child.stdout.close()


def summarize(mass,extra):
    vec=curve(mass,extra)
    n=sum(mass.values())
    check(mass[0]*2>=n)
    return dict(tasks=n,at_zero=vec[0],max_total=max(vec),tick=vec.index(max(vec)),
                per_task=max(vec)/(n*SCALE),total_mean_800=-sum(x*y for x,y in mass.items()))


def metrics(docs):
    counts=Counter()
    combined={k:Counter() for k in MODES}
    individuals=[]
    for j,a in enumerate(docs):
        q=a["meter"]
        m=Counter()
        size=done=good=flipped=paid=won=0
        for c,s,t,v,w in a["atoms"]:
            check(type(w) is int and w>0 and (c==0 or 14<=c<=240))
            check(s in (-1,0,1) and abs(s)==abs(t)==abs(v) and (not s or c>0))
            for k,r in zip(MODES,(s,t,-t,v),strict=True):
                combined[k][c-800*r]+=w
            m[c-800*s]+=w
            size+=w
            paid+=c*w
            done+=w*(s!=0)
            won+=w*(s==1)
            good+=w*(t==1)
            flipped+=w*(t!=s)
        check(good==a["hits"] and done==a["n"] and size==q["arrivals"] and a["j"]==j)
        check(paid==q["fee_units"] and flipped==q["reversed"] and won==q["successes"])
        check(done+q.get("failed",0)==q["attempts"]==size-m[0])
        counts.update(q)
        individuals.append(summarize(m,6*q["attempts"]))
    counts["extra_calls"]=6*counts["attempts"]
    counts["total_calls"]=counts["extra_calls"]+counts["arrivals"]
    scores={k:summarize(v,counts["extra_calls"]) for k,v in combined.items()}
    check(sum(r["at_zero"] for r in individuals)==scores["adaptive"]["at_zero"])
    return dict(meter=dict(counts),members=individuals,scores=scores)


def reconstruct(frames,group):
    check(len(frames)==M)
    def load():
        live=Round(group)
        for j,line in enumerate(frames):
            live.receive(j,bytes.fromhex(line[0]))
        more=live.seal()
        check(all(len(z)==1+more for z in frames))
        if more:
            for j,line in enumerate(frames):
                live.receive(j,bytes.fromhex(line[1]))
        return live
    pool=load()
    act=pool.use(pool.decide())
    arms=dict(primary=act,stop=0,same=4)
    if pool.advance:
        arms["majority"]=4 if 2*sum(pool.counts.values())>=B*M else -4
    else:
        arms["majority"]=4 if 2*sum(pool.early.values())>=PREFIX*M else -4
    for j in range(M):
        arms["single_"+str(j)]=one(pool.counts[j])*4 if pool.advance else 0
        shadow=load()
        old=shadow.decide()
        shadow.revoke(j)
        try:
            shadow.use(old)
        except ValueError:
            pass
        else:
            raise ValueError("stale release")
        arms["without_"+str(j)]=shadow.use(shadow.decide())
    return pool,arms


def run(src,model,folder):
    seed=seed_at(HERE/"history.txt")
    frozen=pins()
    hashes=set()
    data=dict(seed=seed,pins=frozen,production=False,network=False,payment=False)
    timing={}
    for group in GROUPS:
        start=perf_counter_ns()
        frames,act=producer_group(src,model,folder,group)
        pool,arms=reconstruct(frames,group)
        check(act==arms["primary"])
        docs=[]
        for j in range(M):
            d=read(folder,group+"-"+str(j)+".json")
            check(d["group"]==group and d["tasks"] not in hashes)
            hashes.add(d["tasks"])
            check(d["pilot"]==pool.early[j] and d["hits"]==pool.counts.get(j,d["pilot"]))
            check(d["n"]==(B if pool.advance else PREFIX))
            docs.append(d)
        obj=metrics(docs)
        obj.update(frames=frames,arms=arms,advance=pool.advance,
                   digests=[[d["tasks"],d["actions"]] for d in docs],
                   pipe_bytes=M*(OBS.size+1)*(1+pool.advance))
        data[group]=obj
        timing[group]=perf_counter_ns()-start
        print(group,pool.advance,act,flush=True)
    check(pins()==frozen)
    dump(folder/"history.json",data)
    dump(folder/"time.json",timing)
    print(sha256((folder/"history.json").read_bytes()).hexdigest())


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
