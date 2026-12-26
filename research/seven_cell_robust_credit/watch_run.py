"""Stepwise protocol for evidence-gated deployment with a separate vectorized reference."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

from panel_run import HERE,PHASES,check,digest,matrix,pin,tasks
from specialization import ARMS,proposals

LABELS = ARMS[:-1]+("leader","skip")
RUNS = ("admit","matched","single","same_limit","buy","full","leader","skip")
UNIT = 1<<24
FAMILY = 7*20*2048*UNIT
SINGLE = 20*2048*UNIT


def launch(exe,g):
    steps,n,_ = g.shape
    log = sha256()
    first = np.empty((steps,n,16),dtype=np.int8)
    next_ = np.empty_like(first)
    with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=exe.parent) as p:
        def reveal(blob):
            log.update(blob)
            check(p.stdin.write(blob)==len(blob),"send stage")
            p.stdin.flush()

        def read(size):
            blob = p.stdout.read(size)
            check(len(blob)==size,"short reply")
            log.update(blob)
            return blob

        try:
            reveal(struct.pack("<II",n,steps))
            for tick,signals in enumerate(g):
                a,b,c,d,e = signals.T
                reveal(np.array(a>0,dtype="<i2").tobytes())
                first[tick] = np.frombuffer(read(n*16),np.int8).reshape(n,16)
                reveal(np.stack((b>0,c),axis=1).astype("<i2").tobytes())
                next_[tick] = np.frombuffer(read(n*16),np.int8).reshape(n,16)
                reveal(np.stack((np.sign(d),e),axis=1).astype("<i2").tobytes())
            p.stdin.close()
            end = np.frombuffer(read(26*4*n),dtype="<i4").reshape(n,26)
            check(not p.stdout.read(1) and p.wait()==0,"final response")
        except BaseException:
            p.kill()
            raise
    reference(g,first,next_,end)
    return end,log.hexdigest()


def reference(g,first,next_,end):
    steps,n,_ = g.shape
    i = np.arange(n)
    hist = np.zeros((n,2,2,2,4),dtype=np.int64)
    leader = np.zeros(n,dtype=np.int32)
    scores = np.zeros((n,7),dtype=np.int64)
    when = np.full((n,3),-1,dtype=np.int64)
    chosen = np.tile([7,7,7,7,4,3,6,7],(n,1))
    funds = np.full((n,16),4096,dtype=np.int64)
    actions = np.zeros((n,16),dtype=np.int64)
    evidence = np.full((n,8),UNIT,dtype=np.int64)
    crossed = np.zeros(n,dtype=np.int64)
    timing = np.zeros((n,3),dtype=np.int64)
    index = np.arange(n)[:,None]
    leader_score = np.zeros(n,dtype=np.int64)
    for t,row in enumerate(g.astype(np.int32)):
        av,bv,m,d,e = row.T
        a,b,c = [(v>0).astype(np.int32) for v in (av,bv,m)]
        base = proposals(hist,a,b,c)
        raw = np.concatenate((base[:,:6],base[i,leader][:,None,:],base[:,6:7]),axis=1)
        plans = np.concatenate((raw,raw[index,chosen]),axis=1)
        funds[:,:8] = 4096
        p = plans[:,:,0]*(funds>=2176)
        u = p*b[:,None]
        mid = funds+u*m[:,None]
        q = np.where(u,plans[:,:,2],plans[:,:,1])*(mid>=1088)
        check(np.array_equal(first[t],p) and np.array_equal(next_[t],q),"staged actions")
        v = np.where((q-u)*d[:,None]>0,q,u)
        pay = u*m[:,None]+v*e[:,None]
        funds += pay
        check(np.all(mid>=1088*u) and np.all(funds>=0),"budget")
        actions += u+v
        active = when[:,0]>=0
        timing[:,0] += (~active)*pay[:,12]
        timing[:,1] += active*pay[:,12]
        timing[:,2] += active
        scores += pay[:,[0,1,2,3,4,5,7]]
        gains = pay[:,[0,1,2,3,4,5,6,4]]
        updated = evidence*(4096+gains)//4096
        limits = np.array([FAMILY]*7+[SINGLE])
        evidence = np.where(evidence==limits,limits,np.minimum(limits,updated))
        hit = evidence==limits
        fresh = (when<0)&np.stack((hit[:,:7].any(axis=1),hit[:,7],hit[:,4]),axis=1)
        when[fresh] = t+1
        # At the first family hit the tie breaker is cumulative score, then array order.
        leader_score += gains[:,6]
        merit = np.column_stack((scores[:,:6],leader_score))
        select = np.where(hit[:,:7],merit,-(1<<60)).argmax(axis=1)
        now = fresh[:,0]
        chosen[now,0] = select[now]
        chosen[now,1] = 4
        chosen[fresh[:,1],2] = 4
        chosen[fresh[:,2],3] = 4
        crossed[now] = hit[now,:7].sum(axis=1)
        best = scores.argmax(axis=1)
        leader = np.where(scores[i,best]>scores[i,leader],best,leader)
        hist[i,a,b,c,0] += m
        hist[i,a,b,c,2+np.sign(d)] += e
    expected = np.column_stack((funds[:,8:]-4096,actions[:,8:],when,chosen[:,0],crossed,
                                timing,scores[:,4],scores[:,3]))
    check(np.array_equal(expected,end),"deployment times, bills and identity")
    check(np.all((when[:,2]<0)|((when[:,1]>0)&(when[:,1]<=when[:,2]))),"levels")
    check(np.all((when[:,2]<0)|((when[:,0]>0)&(when[:,0]<=when[:,2]))),"family order")
    check(np.all(timing[:,0]+timing[:,1]==end[:,4]),"waiting")


def paired(delta):
    delta = np.sort(delta.astype(np.int64))
    return dict(net=int(delta.sum()),wins=int((delta>0).sum()),losses=int((delta<0).sum()),
        ties=int((delta==0).sum()),without_two=int(delta[:-2].sum()),minimum=int(delta[0]),
        maximum=int(delta[-1]))


def summarize(g,exe):
    result,transcript = launch(exe,g)
    when,alone,high,k,ties,wait,after,eligible,buy,full = result[:,16:].T
    by = {}
    for i,name in enumerate(RUNS):
        by[name] = dict(net=int(result[:,i].sum()),uses=int(result[:,i+8].sum()),
                        exhausted=int((result[:,i]<1088-4096).sum()))
    check(np.all(result[:,0]-result[:,4]==result[:,0]-result[:,1]+result[:,1]-after-wait),"attribution")
    return dict(trials=len(g)*g.shape[1],transcript=transcript,final_digest=pin(result.tobytes()),arms=by,
        pair={name:paired(result[:,0]-result[:,j]) for j,name in enumerate(RUNS) if j},
        entry=dict(admit=int((when>=0).sum()),single=int((alone>=0).sum()),same_limit=int((high>=0).sum()),
                   none=int((when<0).sum()),last=int((when==len(g)).sum()),remaining=int(eligible.sum()),
                   used=int((result[:,8]>0).sum()),simultaneous=int((ties>1).sum()),
                   choices=Counter(LABELS[x] for x in k)),
        decomposition=dict(wait=int(wait.sum()),after=int(after.sum()),
             cash=int(result[:,1].sum()-after.sum()),selection=int(result[:,0].sum()-result[:,1].sum())),
        without_reserve=dict(buy=int(buy.sum()),full=int(full.sum())))


def study(repo,phase,exe):
    ref = json.loads((HERE/f"panel_{phase}.json").read_bytes())
    spec = json.loads((HERE/f"specialization_{phase}.json").read_bytes())
    groups = {}
    for name in PHASES[phase]:
        g = tasks(matrix(repo,name)[0])
        meta = ref["groups"][name]
        check(pin(g.tobytes())==meta["tasks"],"same external records")
        result = summarize(g,exe)
        for arm in ("buy","both"):
            policy = result["arms"]["buy" if arm=="buy" else "full"]
            check(policy["net"]==spec["groups"][name]["static"][arm] and
                  policy["exhausted"]==spec["groups"][name]["unable"][arm],"standalone")
        groups[name] = result
    return dict(phase=phase,groups=groups,code={k:digest(HERE/k) for k in
        ("watch_run.py","watch_client.cpp","solvency_kernel.json","tandem_kernel.json",
         "specialization.py","panel_run.py",f"panel_{phase}.json",f"specialization_{phase}.json")})


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]).resolve()),
                     sort_keys=True,indent=2))
