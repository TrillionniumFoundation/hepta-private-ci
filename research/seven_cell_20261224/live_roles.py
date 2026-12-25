"""Finite seven-role consumer. Runs two epochs and a cold check in fresh processes.

The Python owner is a research simulator. The effects are requests for pixel
views, with accounting and sequential rejects, never general system actions.
"""
import argparse
from collections import Counter
import ctypes as ct
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from writers import Exemplars, FULL, PRICE, SCALE, SHIFT, TRA, VIEWS, ensure, identity, load_data

HERE = Path(__file__).resolve().parent
RADIX = 1 << 21
MASK = (1 << 30)-1
ROLE = {"PERC":("vote_encoder","vote_encoder",1),"MEM":("gain_memory","gain_memory",2),
        "PRED":("gain_predict","gain_predict",1),"CTRL":("view_gate","view_gate",5),
        "ACT":("claim_read","claim_read",3),"VERIFY":("vote_loss","vote_loss",2),
        "LEARN":("credit","mem_credit_step",6)}


def pack_counts(counts):
    return np.asarray(
        [sum(int(k) << (4*i) for i,k in enumerate(np.repeat(np.arange(10),v))) for v in counts],
        dtype=np.int64)


def canonical(x):
    return json.dumps(x, separators=(",",":"),sort_keys=True,allow_nan=False).encode()


class Roles:
    def __init__(self,path):
        self.counts = Counter()
        self.digest = {}
        self.ops = {}
        for key,(name,symbol,arity) in ROLE.items():
            file = (path/(name+".so")).resolve(strict=True)
            self.digest[key] = sha256(file.read_bytes()).hexdigest()
            entry = getattr(ct.CDLL(str(file)),symbol)
            entry.argtypes = [ct.c_uint64]*arity
            entry.restype = ct.c_uint64
            self.ops[key] = entry

    def call(self,key,*values):
        self.counts[key] += 1
        return self.ops[key](*map(int,values))

    def perceive(self,counts):
        raw = [self.call("PERC",code) for code in pack_counts(counts)]
        hist = (counts*(1 << (3*np.arange(10)))).sum(axis=1)
        correct = hist + (counts.max(axis=1)<<30)
        ensure(np.array_equal(raw,correct),"bad histogram")
        return np.asarray(raw,dtype=np.int64)

    def score(self,word,truth):
        values = np.asarray([self.call("VERIFY",w,y) for w,y in zip(word,truth,strict=True)])
        bins = (word[:,None] >> (3*np.arange(10))) & 7
        ref = ((bins-7*np.eye(10,dtype=np.int64)[truth])**2).sum(axis=1)
        ensure(np.array_equal(values,ref),"wrong Brier numerator")
        return values

    def controller(self,table,views,top,coins=None):
        scores=table[views,top]
        logging = coins is not None
        rng = coins if logging else np.zeros(len(scores),dtype=np.int64)
        encoded = np.asarray([self.call("CTRL",SHIFT+s,PRICE,logging,r,0)
                              for s,r in zip(scores,rng,strict=True)])
        primary = scores>PRICE*SCALE
        mixed = (~primary)&logging
        ensure(np.array_equal(encoded,primary*59+mixed*(4+57*rng)),"gate")
        return encoded

    def advance(self, prior, decisions):
        cursor = int(prior)
        number, paid = divmod(cursor,8192)
        for i,gate in enumerate(decisions,number):
            cursor = self.call("ACT",cursor,i,gate)
            paid += int(gate&1)
            ensure(cursor==(i+1)*8192+paid,"effect counter")
        return cursor

    def remember(self,state,v,t,y):
        for j,k,gain in zip(v,t,y,strict=True):
            old = int(state[j,k])
            fresh = self.call("MEM",old,196+gain)
            ensure(fresh == old+RADIX+196+gain and fresh < 1 << 34,"memory")
            state[j,k] = fresh

    def candidate(self,state):
        table = np.zeros((4,8),dtype=np.int64)
        for t in range(1,8):
            total = int(state[:,t].sum())
            for v in range(4):
                own = int(state[v,t])
                other = total-own
                prior = self.call("PRED",other)
                ensure(prior <= 2*SHIFT,"prior")
                n,s = divmod(own,RADIX)
                if n:
                    shifted = n*SHIFT + (s-196*n)*SCALE
                    updated = self.call("LEARN",prior,n,shifted,0,16,2*SHIFT)
                    ensure(updated <= 2*SHIFT,"updated")
                else:
                    updated = prior
                table[v,t] = updated-SHIFT
        return table


def source(roles,clf,x,y):
    state=np.zeros((4,8),dtype=np.int64)
    control=np.zeros_like(state)
    truth=y[800:1300]
    full=roles.perceive(clf.predict(x[800:1300],FULL))
    reference=roles.score(full,truth)
    for v,mask in enumerate(VIEWS):
        word=roles.perceive(clf.predict(x[800:1300],mask))
        top=word>>30
        gain=roles.score(word,truth)-reference
        cutoff=max(range(-1,8),key=lambda i:int((gain[top<=i]-PRICE).sum()))
        control[v]=(np.arange(8)<=cutoff)*(PRICE+1)*SCALE
        roles.remember(state,np.full(len(word),v),top,gain)
    return state,control


def block(roles,clf,x,y,mode,control,position,indices,view,coin):
    counts=np.zeros((len(view),10),dtype=np.int64)
    if mode=="writers":
        for v,mask in enumerate(VIEWS):
            where=view==v
            counts[where]=clf.predict(x[indices[where]],mask)
    else:
        counts[:,0]=7
    cheap=roles.perceive(counts)
    top=cheap>>30
    commands=roles.controller(control,view,top,coin)
    cursor=roles.advance(position,commands)
    # The simulated sensor is invoked only after the sequential claims.
    take=(commands&1)==1
    inv=1+((commands>>2)&1)
    if mode=="writers":
        observed=clf.predict(x[indices[take]],FULL)
        truth=y[indices]
    else:
        truth=np.ones(len(indices),dtype=np.int64) if mode=="correctable" else np.zeros(len(indices),dtype=np.int64)
        observed=np.eye(10,dtype=np.int64)[truth[take]]*7
    full=roles.perceive(observed)
    feedback=np.zeros(len(indices),dtype=np.int64)
    feedback[take]=(roles.score(cheap[take],truth[take])-roles.score(full,truth[take]))*inv[take]
    ledger=np.column_stack((indices,view,top,take,inv,take*PRICE,feedback)).astype("<i8").tobytes()
    return cursor,top,feedback,ledger


def save(file,body):
    raw=canonical(body)
    with file.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha256(raw).hexdigest()


def read(file,expected):
    raw=file.read_bytes()
    ensure(sha256(raw).hexdigest()==expected,"handoff mismatch")
    return json.loads(raw)


def epoch(args):
    roles=Roles(args.libs)
    case=args.case
    dev,answer=load_data()
    clf=Exemplars(dev,answer)
    buf=args.dataset.read_bytes()
    ensure(sha256(buf).hexdigest()==TRA,"target")
    raw=np.loadtxt(io.BytesIO(buf),delimiter=",",dtype=np.int64)
    x,y=raw[:,:64],raw[:,64]
    rng=np.random.default_rng(134215)
    ids=rng.permutation(len(y))
    views=rng.integers(0,4,len(y))
    coins=rng.integers(0,2,len(y))
    if args.stage==1:
        state,control=source(roles,clf,dev,answer)
        current=control.copy()
        cursor=0
        ensure(args.prior=="initial","initial")
    else:
        saved=read(args.root/"epoch1.json",args.prior)
        ensure(saved["case"]==case and saved["libraries"]==roles.digest,"owner identity")
        state,control,current=[np.asarray(saved[k],dtype=np.int64) for k in ("state","control","current")]
        cursor=saved["cursor"]
        ensure(cursor>>13==1536,"prefix")
        ensure(roles.call("ACT",cursor,1535,59)==1<<26,"duplicate not rejected")
    start=(args.stage-1)*1536
    train=slice(start,start+1024)
    check=slice(start+1024,start+1536)
    cursor,top,gain,log1=block(roles,clf,x,y,case,control,cursor,ids[train],views[train],coins[train])
    roles.remember(state,views[train],top,gain)
    candidate=roles.candidate(state)
    cursor,top,gain,log2=block(roles,clf,x,y,case,control,cursor,ids[check],views[check],coins[check])
    alt=roles.controller(candidate,views[check],top)&1
    inc=roles.controller(current,views[check],top)&1
    paired=(alt-inc)*(gain-PRICE)
    score=float(paired.mean())/98
    se=float(paired.std(ddof=1)/np.sqrt(len(paired)))/98
    accept=score>1.645*se
    before=identity(current)
    if accept:
        current=candidate
    body={"case":case,"prior":args.prior,"stage":args.stage,"libraries":roles.digest,
          "state":state.tolist(),"control":control.tolist(),"current":current.tolist(),"cursor":cursor,
          "feedback":sha256(log1+log2).hexdigest(),"counts":dict(roles.counts),"previous":before,
          "proposal":identity(candidate),"kept":identity(current),"gain":score,"se":se,
          "decision":"adopt" if accept else "hold"}
    with (args.root/f"ledger{args.stage}").open("xb") as f:
        f.write(log1+log2)
    print(save(args.root/f"epoch{args.stage}.json",body))


def recover(root,expected):
    second=read(root/"epoch2.json",expected)
    first=read(root/"epoch1.json",second["prior"])
    ensure(first["prior"]=="initial" and first["case"]==second["case"],"identity")
    ensure(first["libraries"]==second["libraries"] and first["kept"]==second["previous"],"link")
    history=sha256()
    allids=set()
    totals=np.zeros((4,8),dtype=np.int64)
    paid=0
    for i,entry in enumerate((first,second),1):
        raw=(root/f"ledger{i}").read_bytes()
        ensure(entry["stage"]==i and sha256(raw).hexdigest()==entry["feedback"],"feedback")
        history.update(raw)
        rows=np.frombuffer(raw,dtype="<i8").reshape((1536,7))
        for idx,v,t,b,k,bill,g in rows:
            ensure(0<=idx<3823 and idx not in allids and 0<=v<4 and 1<=t<=7,"read identity")
            ensure(b in (0,1) and bill==PRICE*b and k in (1,2) and (k==2 or b==1),"price")
            ensure(abs(g)<=b*k*98,"observed return")
            paid+=int(b)
            allids.add(int(idx))
        for idx,v,t,b,k,bill,g in rows[:1024]:
            totals[v,t]+=RADIX+196+g
        ensure(entry["cursor"]==len(allids)*8192+paid,"cursor")
        ensure(entry["kept"]==identity(entry["current"]),"checkpoint")
        ensure(entry["kept"]==(entry["proposal"] if entry["decision"]=="adopt" else entry["previous"]),"selection")
        if i==1:
            initial=np.array(entry["state"])-totals
            ensure(int((initial>>21).sum())==2000,"fit records")
        else:
            ensure(np.array_equal(entry["state"],initial+totals),"memory continuity")
    return {"case":second["case"],"feedback":history.hexdigest(),"paid":paid,"final":second["kept"],
            "updates":[{k:entry[k] for k in ("decision","previous","proposal","kept","gain","se","counts")}
                       for entry in (first,second)]}


def run_cases(data,libs):
    experiment=json.loads((HERE/"writers.json").read_bytes())["common_stream"]
    results={}
    target={"correctable":["adopt","hold"],"null":["hold","hold"],"writers":["hold","hold"]}
    for case,expected in target.items():
        with tempfile.TemporaryDirectory(prefix="seven-roles-") as name:
            root=Path(name)
            digest="initial"
            for stage in (1,2):
                digest=subprocess.check_output([sys.executable,"-B",__file__,"--stage",str(stage),
                    "--case",case,"--prior",digest,"--root",root,"--dataset",data,"--libs",libs],
                    text=True,timeout=45).strip()
            def manifest():
                return {p.name:sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
            before=manifest()
            cold=json.loads(subprocess.check_output([sys.executable,"-B",__file__,"--stage","3",
                           "--root",root,"--prior",digest],timeout=25))
            ensure(before==manifest(),"cold mutated")
            ensure([v["decision"] for v in cold["updates"]]==expected,"unexpected control")
            if case=="writers":
                ensure(cold["feedback"]==experiment["feedback_log_digest"],"feedback mismatch")
                ensure(cold["paid"]==experiment["paid"],"bill mismatch")
                for epoch_row,ref in zip(cold["updates"],experiment["epochs"],strict=True):
                    for key in ("decision","proposal","previous"):
                        ensure(epoch_row[key]==ref[key],"reference")
                    ensure(epoch_row["kept"]==ref["current"] and epoch_row["gain"]==ref["paired_estimate"]
                           and epoch_row["se"]==ref["paired_se"],"threshold")
            if case=="correctable":
                ensure(cold["updates"][0]["kept"]!=cold["updates"][0]["previous"],"no change")
                ensure(cold["updates"][1]["previous"]==cold["updates"][0]["proposal"],"next use")
            cold.update(cold_files=before, change_rejected=True)
            results[case]=cold
            # Independent mutation control after the read-only cold check.
            journal=root/"ledger2"
            buf=bytearray(journal.read_bytes())
            buf[-1]^=1
            journal.write_bytes(buf)
            try:
                recover(root,digest)
            except ValueError as err:
                ensure(str(err)=="feedback","wrong corruption check")
            else:
                raise AssertionError("accepted mutation")
    return {"cases":results, "native":Roles(libs).digest,
            "scope":"sequential research simulator, feedback replay and synthetic controls"}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--dataset",type=Path)
    parser.add_argument("--libs",type=Path)
    parser.add_argument("--stage",type=int,choices=[1,2,3])
    parser.add_argument("--root",type=Path)
    parser.add_argument("--case",choices=["writers","correctable","null"])
    parser.add_argument("--prior")
    args=parser.parse_args()
    if args.stage in (1,2):
        epoch(args)
    elif args.stage==3:
        print(json.dumps(recover(args.root,args.prior)))
    else:
        print(json.dumps(run_cases(args.dataset,args.libs),indent=2,sort_keys=True,allow_nan=False))
