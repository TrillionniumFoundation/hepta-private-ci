"""Offline role dispatch, advisory proposals and one-shot feedback. No external effects."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import argparse
import ctypes as ct
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
from generate import source

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BASE=HERE.with_name("causal_stem_20261229")
RELEASE="29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
DATA="commit_trial/commits.json"
TAG=0x00010203050406
Q=1<<24
GAP=(4*Q+99)//100
NAMES=("PERC","MEM","PRED","CTRL","ACT","VERIFY","LEARN")
PHYSICAL=("PERC","MEM","PRED","CTRL","VERIFY","ACT","LEARN")
ROLES=("Representation","MemoryRead","Predictor","Value","Decision","Planner",
       "Router","ActionProposal","Evaluator","Plasticity","Communication")
SPECIAL={"Representation":"PERC","MemoryRead":"MEM","Predictor":"PRED","Value":"CTRL",
         "Decision":"CTRL","Planner":"CTRL","Router":"CTRL","ActionProposal":"ACT",
         "Evaluator":"VERIFY","Plasticity":"LEARN"}
SIZES=("compact","0.1B","0.5B","1B")
LABELS=("fix","feat","docs","test")


def require(condition,why):
    if not condition:
        raise ValueError(why)


def sha(b):
    return sha256(b).hexdigest()


def encoded(words, signed_at=None):
    signed_at = len(words) if signed_at is None else signed_at
    require(all(type(w) is int and 0<=w<1<<64 for w in words[:signed_at]) and
            all(type(w) is int and -(1<<63)<=w<1<<63 for w in words[signed_at:]),"integer wire")
    return struct.pack("<"+"Q"*signed_at+"q"*(len(words)-signed_at),*words)


def answer(words):
    return encoded(words[:3])+encoded(words[3:7],0)+encoded(words[7:])


def parse(raw):
    return struct.unpack("<"+"q"*(len(raw)//8),raw)


def inputs(sizes):
    manifest=(BASE/"RELEASE.json").read_bytes()
    require(sha(manifest)==RELEASE,"bad source pin")
    table=json.loads(manifest)["files"]
    paths=[DATA,"stem.py","infer.py","shadow.py","native.py","program.py","protected.py",
           "q24_renewal.hepta"]
    for size in sizes:
        paths.extend(f"results/{size}/{n}" for n in ("weights.npz","build.json"))
    for path in paths:
        raw=(BASE/path).read_bytes()
        require(table[path]==[len(raw),sha(raw)],path)
    records=json.loads((BASE/DATA).read_bytes())
    require(len(records)==130 and sum(len(r["events"]) for r in records)==1042,"fixture")
    x=np.zeros((len(records),2,32),dtype=np.float32)
    for i,row in enumerate(records):
        events=np.array(row["events"])
        require(events.shape[1]==4 and len(events)>=2 and np.isin(events,(0,.5,1)).all(),"event")
        mid=len(events)//2
        # Two chronological chunks. A suffix never enters the prefix.
        for t,chunk in enumerate((events[:mid],events[mid:])):
            values=chunk.max(axis=0)
            x[i,t,:4]=values
            x[i,t,4:8]=(values>0)
            x[i,t,16:20]=events[:mid if t==0 else len(events)].max(axis=0)>0
            x[i,t,20:24]=values
            x[i,t,28:32]=.5
    return x,[LABELS.index(r["class"]) for r in records],table[DATA][1]


def oracle(frame,req):
    family,role,legal,avail,now,expiry,budget,*cost=req[7:]
    raw=frame[8:]
    valid=(all(frame[:3]) and any(frame[3:7]) and frame[7]==TAG and 0<=legal<16 and
           0<=avail<16 and all(-8*Q<=w<=8*Q for w in raw))
    binding=(0<=family<7 and 0<=role<11 and
             (ROLES[role]=="Communication" or SPECIAL[ROLES[role]]==NAMES[family]))
    rejected=(0,0,7,0,0,0,0,0,4)
    if not valid or req[:7]!=frame[:7] or now>expiry or not binding:
        why=7 if not valid else 2 if req[:7]!=frame[:7] else 3 if now>expiry else 1
        return (*rejected,why,0,*([0]*7))
    slot=PHYSICAL.index(NAMES[family])
    result=[0,1,slot,*raw[4*slot:4*slot+4]]
    mask=0
    pick,why=4,4
    if ROLES[role]=="ActionProposal":
        candidates=[]
        for i in range(4):
            if (legal&avail&(1<<i)) and cost[i]<=budget and raw[4*4+i]>0:
                candidates.append((raw[5*4+i],i))
                mask|=1<<i
        candidates.sort(key=lambda p:(-p[0],p[1]))
        why=5
        if candidates:
            next_best=max(0,candidates[1][0] if len(candidates)>1 else 0)
            margin=candidates[0][0]-next_best
            if margin*100>=4*Q:
                pick,why=candidates[0][1],0
            else:
                why=6
    pending=pick<4
    return (*result,mask,pick,why,int(pending),*(frame[:7] if pending else [0]*7))


class Control:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        program=(HERE/"control.hepta").read_bytes()
        require(program==source(),"generator drift")
        artifact=Path(tmp)/"control.so"
        built=build_core(assemble_program(program),artifact,kind="shared",backend="native",
                         foreign_buffer_exports=(("route",288),("settle",144)))
        require(built["ok"] and sha(artifact.read_bytes())==built["artifact_sha256"],"build")
        self.info={k:built[k] for k in ("artifact_sha256","core_sha256","target",
                                      "machine_text_bytes","artifact_bytes","implementation_sha256")}
        self.info["source_sha256"]=sha(program)
        self.lib=ct.CDLL(str(artifact.resolve()))
        self.dispatch=self.lib.route
        self.consume=self.lib.settle
        for fn,n in ((self.dispatch,3),(self.consume,4)):
            fn.argtypes=(ct.c_void_p,ct.c_uint64)*n
            fn.restype=ct.c_uint64
        self.routes=self.feedback=self.ns=0

    def route(self,frame,req):
        a,b=encoded(frame,8),encoded(req)
        require(len(a)==288 and len(b)==144,"wire shape")
        out=ct.create_string_buffer(144)
        t=perf_counter_ns()
        status=self.dispatch(a,len(a),b,len(b),out,144)
        self.ns+=perf_counter_ns()-t
        self.routes+=1
        require(status==0 and out.raw==answer(oracle(frame,req)),"dispatch mismatch")
        require(parse(out.raw)[0]==0,"authority")
        return out

    def settle(self,ticket,current,feedback,expected):
        old=ticket.raw
        out=ct.create_string_buffer(32)
        x,y=encoded(current),encoded(feedback)
        require(len(x)==56 and len(y)==72,"feedback shape")
        t=perf_counter_ns()
        status=self.consume(ticket,144,x,56,y,72,out,32)
        self.ns+=perf_counter_ns()-t
        self.feedback+=1
        if expected:
            require(status==0 and parse(out.raw)==(0,1,feedback[-1],feedback[-2]),"acceptance")
            require(ticket.raw==old[:80]+bytes(8)+old[88:],"ticket changed")
        else:
            require(status==1 and parse(out.raw)==(0,0,0,4) and ticket.raw==old,"rejection")


def replaced(row,i,value):
    return (*row[:i],value,*row[i+1:])


def request(scope,family=4,role=7,legal=15,available=15,now=10,expiry=10,
            budget=3,cost=(1,1,1,1)):
    return (*scope,family,role,legal,available,now,expiry,budget,*cost)


def settle_cases(k,ticket,scope,outcome):
    candidate=parse(ticket.raw)[8]
    require(candidate<4,"no candidate")
    fb=(*scope,candidate,outcome)
    before=k.feedback
    # Different live state and different observed state are independently refused.
    for j in range(7):
        k.settle(ticket,replaced(scope,j,scope[j]^1),fb,False)
        k.settle(ticket,scope,replaced(fb,j,scope[j]^1),False)
    k.settle(ticket,scope,replaced(fb,7,(candidate+1)%4),False)
    k.settle(ticket,scope,replaced(fb,8,2),False)
    k.settle(ticket,scope,fb,True)
    k.settle(ticket,scope,fb,False)
    require(k.feedback-before==18,"settle coverage")


def boundaries(k):
    scope=(11,17,23,31,41,43,47)
    def fixture(actions,verify=(1,1,1,1)):
        return (*scope,TAG,*([0]*16),*verify,*actions,*([0]*4))
    a=fixture((GAP,0,-1,0))
    b=fixture((2*Q,Q,0,0))
    cases=[
      ("exact margin",a,request(scope),0,0),
      ("one unit short",fixture((GAP-1,0,0,0)),request(scope),4,6),
      ("runner exact",fixture((Q+GAP,Q,0,0)),request(scope),0,0),
      ("tie",fixture((Q,Q,0,0)),request(scope),4,6),
      ("all negative",fixture((-1,-2,-3,-4)),request(scope),4,6),
      ("signed extremes",fixture((-8*Q,8*Q,-1,0)),request(scope),1,0),
      ("no availability",b,request(scope,available=0),4,5),
      ("no legal",b,request(scope,legal=0),4,5),
      ("unavailable best",b,request(scope,available=14),1,0),
      ("forbidden best",b,request(scope,legal=14),1,0),
      ("all costly",b,request(scope,budget=0),4,5),
      ("expensive best",b,request(scope,cost=(4,3,1,1)),1,0),
      ("zero verify",fixture((2*Q,Q,0,0),(0,1,1,1)),request(scope),1,0),
      ("verify veto",fixture((2*Q,Q,0,0),(-1,1,1,1)),request(scope),1,0),
      ("verify is no ACT",b,request(scope,family=5,role=8),4,4),
      ("communication only",b,request(scope,role=10),4,4),
      ("wrong role",b,request(scope,role=8),4,1),
      ("unknown family",b,request(scope,family=7),4,1),
      ("unknown role",b,request(scope,role=11),4,1),
      ("late",b,request(scope,now=11),4,3),
      ("invalid mask",b,request(scope,legal=16),4,7),
      ("layout",replaced(b,7,0x00010203040506),request(scope),4,7),
      ("range",replaced(b,28,8*Q+1),request(scope),4,7),
      ("i64 minimum",replaced(b,28,-(1<<63)),request(scope),4,7),
      ("empty identity",(*scope[:3],0,0,0,0,*b[7:]),request(scope),4,7)]
    for j in range(7):
        cases.append((f"stale field {j}",b,request(replaced(scope,j,scope[j]+1)),4,2))
    for name,frame,q,pick,reason in cases:
        ticket=k.route(frame,q)
        require(parse(ticket.raw)[8:10]==(pick,reason),name)
        if pick<4:
            settle_cases(k,ticket,scope,0)
        else:
            k.settle(ticket,scope,(*scope,0,1),False)
    # All legal/availability combinations, with both ACT and VERIFY axes perturbed.
    count=0
    for j in range(4):
        actions=[Q]*4
        actions[j]=2*Q
        for veto in (False,True):
            signs=[1]*4
            signs[j]=-1 if veto else 1
            for legal in range(16):
                for available in range(16):
                    k.route(fixture(actions,signs),request(scope,legal=legal,available=available))
                    count+=1
    short=ct.create_string_buffer(144)
    require(k.dispatch(encoded(a,8),287,encoded(request(scope)),144,short,144)==2,"short frame")
    require(k.consume(short,144,encoded(scope),56,bytes(72),71,ct.create_string_buffer(32),32)==2,"short feedback")
    ticket=k.route(b,request(scope))
    for value in (True,-1,(1<<64)+scope[0]):
        try:
            k.settle(ticket,replaced(scope,0,value),(*scope,0,0),False)
        except ValueError as error:
            require(str(error)=="integer wire","unexpected type error")
        else:
            raise AssertionError("noncanonical state admitted")
    k.settle(ticket,scope,(*scope,0,0),True)
    # A forged shape with an edited authority or candidate must not consume a ticket.
    for i,v in ((0,1),(2,4),(7,0),(8,3),(9,5),(10,0)):
        t=k.route(b,request(scope))
        t.raw=t.raw[:8*i]+encoded([v])+t.raw[8*(i+1):]
        k.settle(t,scope,(*scope,0,0),False)
    return dict(integer_alias_rejections=3,altered_ticket_rejections=6,
                named_cases=[x[0] for x in cases],mask_combinations=count,
                wrong_size_rejected=2,calls=k.routes,settle_calls=k.feedback)


def evaluate(preset,tmp,k,x,labels):
    sys.path.insert(0,str(BASE))
    from infer import verified_model
    from native import Native
    from shadow import Readout
    from stem import digest,HEADS
    from program import pick
    require(HEADS==PHYSICAL,"physical layout")
    model=verified_model(preset)
    op=Native(tmp)
    readout=Readout(tmp)
    state=None
    by_index=[]
    # Run a batch of independent streams. Read the actual state after each tick.
    head_sha=digest(model.head)
    for t in range(2):
        keys,state=model.run(x[:,t:t+1],state=state,native=op)
        scores=readout(keys[:,0],model.head)
        for i,row in enumerate(scores):
            ctx=(bytes.fromhex(RELEASE)+preset.encode()+bytes.fromhex(head_sha)+encoded([i+1,1,t+1,TAG])+
                 x[i,:t+1].tobytes()+state[:,:,i].tobytes()+row.astype("<i8").tobytes())
            scope=(i+1,1,t+1,*struct.unpack("<4Q",sha256(ctx).digest()))
            frame=(*scope,TAG,*row.reshape(-1).tolist())
            available=sum(1<<j for j,b in enumerate(x[i,t,16:20]) if b)
            by_index.append((scope,frame,available))
    terminal=digest(state)
    require(op.report["pairs"]==model.d*model.layers*len(by_index),"shared recurrence")
    accepted=denied=0
    counters=Counter()
    tickets=[]
    decisions=[]
    host_pick=[]
    begin=(k.routes,k.feedback,k.ns)
    cumulative=sha256()
    for scope,frame,available in by_index:
        for family in range(7):
            for role in range(11):
                q=request(scope,family,role,available=available)
                result=k.route(frame,q)
                values=parse(result.raw)
                cumulative.update(result.raw)
                accepted+=values[1]
                denied+=1-values[1]
                if (family,role)==(4,7):
                    counters[values[9]]+=1
                    decisions.append(values[8])
                    tickets.append(result)
                    # Compare the pre-existing proposal rule on the same four raw scores.
                    mask=np.array([bool(available&(1<<j)) for j in range(4)])
                    verified=mask&(np.array(frame[24:28])>0)
                    logits=np.array(frame[28:32])/Q
                    host_pick.append(int(pick(logits,mask)))
                    require(int(pick(logits,verified))==values[8],"compared host pick")
    require(accepted==17*len(by_index) and denied==60*len(by_index),"binding counts")
    require(digest(state)==terminal and digest(model.head)==head_sha,"unexpected update")
    # Labels are read only after every proposal has been fixed. No model is re-invoked.
    consumed=failed=0
    for idx,(ticket,proposal) in enumerate(zip(tickets,decisions,strict=True)):
        scope=by_index[idx][0]
        neighbour=by_index[(idx+len(x))%len(by_index)][0]
        if proposal<4:
            outcome=int(labels[idx%len(x)]==proposal)
            k.settle(ticket,neighbour,(*scope,proposal,outcome),False)
            settle_cases(k,ticket,scope,outcome)
            consumed+=1
            failed+=18
        else:
            k.settle(ticket,scope,(*scope,0,0),False)
            failed+=1
    require(k.feedback-begin[1]==failed+consumed,"feedback accounting")
    finals=decisions[len(x):]
    return dict(preset=preset,streams=len(x),frames=len(by_index),admitted=accepted,
                denied=denied,aggregate_route_sha256=cumulative.hexdigest(),terminal_sha256=terminal,
                model_head_sha256=head_sha,recurrence=op.report,readout=readout.report,
                calls=k.routes-begin[0],settle_calls=k.feedback-begin[1],ffi_ns=k.ns-begin[2],
                proposals=sum(d<4 for d in decisions),reason_counts=dict(counters),
                differences_from_pick_without_verify=sum(a!=b for a,b in zip(decisions,host_pick)),
                feedback_consumed_once=consumed,feedback_rejections=failed,
                prefix_predictions=decisions[:len(x)],final_predictions=finals,
                final_proposals=sum(d<4 for d in finals),final_abstentions=finals.count(4),
                final_correct=sum(a==b for a,b in zip(finals,labels,strict=True)))


def run(sizes):
    x,labels,source_sha=inputs(sizes)
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        k=Control(tmp)
        checks=boundaries(k)
        results={}
        for size in sizes:
            local=tmp/size
            local.mkdir()
            results[size]=evaluate(size,local,k,x,labels)
        return dict(release=RELEASE,events_sha256=source_sha,authority="DENY_ALL",executed=0,
                    families=NAMES,physical_order=PHYSICAL,roles=ROLES,margin_q24=GAP,
                    source={n:sha((HERE/n).read_bytes()) for n in ("run.py","generate.py","control.hepta")},
                    kernel=k.info,boundaries=checks,results=results)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--sizes",choices=SIZES,nargs="+",default=SIZES)
    print(json.dumps(run(parser.parse_args().sizes),indent=2,sort_keys=True,allow_nan=False))
