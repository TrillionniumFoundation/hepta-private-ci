"""Issue the frozen three-way decision and all controls before the next disclosure."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys

from branching import Program
from branch_menu import Policy,context
from branch_parent import Preserving
from evidence_compare import LOCK as GATE
from pending import Span
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump
from stack_live import Stack
from station_controller import Machine
from station_data import Column,LOCK,ROW,STACK,START
from station_fit import ARMS
from station_online import B,issue_features
from station_validate import Model
from traffic_policy import OFFER,Owner,WIRE

PLAN = "04ec3e85eca4cb3c32c420b18ed8fdfbc2eb81a66942aa9b02ab2520309e67c6"
ARCS = ("plain","risk","wide","agree")
MODES = ("keep","move_first","keep_paid")
# Every record also has the original, unchanged traffic control vector.
# Pending span, then for each structure four actions, four demands and mixed probability.
DETAIL = struct.Struct("<H"+"8BH"*len(MODES))


def stream(train,api,h,gate,cost,n,decision,radius):
    cut = n*2//5
    check(450<=n<=30000 and digest(HERE/"BRANCH_TRANSFER_PLAN.md")==PLAN,"study")
    check(digest(HERE/"station_validate.json")==B and api.lock==STACK,"frozen")
    spec = json.loads((HERE/"station_validate.json").read_bytes())
    models = {name:Model(api,train/"fit",name) for name in ARMS[2:]}
    check(all(m.ticket==spec["report"][k]["ticket"] for k,m in models.items()),"immutable models")
    received,emitted,states,decisions = (sha256() for _ in range(4))
    inp,output = sys.stdin.buffer,sys.stdout.buffer
    def read():
        raw = inp.read(OFFER.size)
        check(len(raw)==OFFER.size,"synchronous input")
        received.update(raw)
        return OFFER.unpack(raw)[0]

    col = Column([read() for _ in range(START)],api,cost)
    owner = Owner(api,h,gate)
    policies = {"keep":Preserving(decision,(1,0,2),1088,0,False),
                "move_first":Policy(decision,(1,0,2),1088),
                "keep_paid":Preserving(decision,(1,0,2),1088,1088,False)}
    check(tuple(policies)==MODES,"menu")
    def feature(k,state,mask,parent):
        return state if k=="move_first" else (state,mask,parent)
    def mature(t,gain):
        owner.settle(t-cut,gain)
        for obj in policies.values():
            obj.settle(gain)
    history = []
    for t in range(START,n-1):
        check(len(col.x)==t and len(col.credits)==t-1,"incoming time")
        if t==cut:
            check(len(history)==cut-START-1,"prefix length")
            for j in range(8):
                owner.parents[j] = sum((m>>j&1)*col.credits[i] for i,_,m in history)
            owner.elect(len(history))
            for i,z,m in history:
                b = m>>owner.reference&1
                for k,obj in policies.items():
                    obj.seed(feature(k,z,m,b),col.credits[i])
            history.clear()
        raw = col.snapshot()
        states.update(ROW.pack(0,t,0,0,*raw))
        features = issue_features(raw,t)
        bits = (0,1)+tuple(m.tree.evaluate(features[k])[1] for k,m in models.items())
        mask = sum(v<<j for j,v in enumerate(bits))
        delta = abs(col.x[-1]-col.x[-2])
        state = context(mask,delta,col.s,col.credits[-1])
        if t<cut:
            if t<cut-1:
                history.append((t,state,mask))
            base = WIRE.pack(mask,*([0]*12))
            detail = bytes(DETAIL.size)
        else:
            base = WIRE.pack(mask,*owner.propose(t-cut,bits))
            parent = bits[owner.reference]
            span = radius(delta,col.s)
            payload = [span]
            for k,obj in policies.items():
                actual,want,prob = obj.propose(feature(k,state,mask,parent),parent,span)
                payload.extend(row[a] for row in (actual,want) for a in ARCS)
                payload.append(prob)
            detail = DETAIL.pack(*payload)
        emitted.update(base)
        decisions.update(detail)
        output.write(base+detail)
        output.flush()
        gain = col.advance(read())
        if t>cut:
            mature(t-1,gain)
    mature(n-2,col.advance(read()))
    check(not inp.read(1) and not owner.queue and owner.received==n-cut-1,"all paid")
    for model in models.values():
        model.tree.verify()
    proof = owner.original.report()
    return dict(n=n,cut=cut,init=owner.parents,parent=ARMS[owner.reference],source=received.hexdigest(),
                states=states.hexdigest(),issued=emitted.hexdigest(),settled=owner.received,arms=owner.totals,
                relative=owner.pay,worst=owner.worst,changes=owner.changes,blocks=owner.blocks,
                original=proof["actual"],detail=decisions.hexdigest(),
                decisions={k:obj.finish() for k,obj in policies.items()})


def run(stack,credit,controller,threshold,train,branch,pending,n):
    owned = []
    api,h,p,r = Stack(stack),Machine(controller),Program(branch),Span(pending)
    try:
        fn = mapped(credit,LOCK,"year",owned)["year_credit"]
        gate = mapped(threshold,GATE,"evidence",owned)["evidence_select"]
        item = stream(train,api,h,gate,fn,n,p,r)
        sys.stdout.buffer.write(dump(item))
    finally:
        for obj in (api,h,p,r):
            obj.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:8]),int(sys.argv[8]))
