"""Run separate offer and observe calls in native HIA with a caller-owned, zeroed stream state."""
import ctypes as ct
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from grow_trial import dump
from mode_scope import DOMAINS,MODES,original,sources,load_mode
from native_head import compile_head
from reserve_state import Online,require
from reserve_trial import HERE,ORDER,LOCK,boundaries,make
from roles_fit import run
from tele_data import TOPICS
from workflow_fit import AMOUNTS,PILOTS,TARGETS

PIN="aeeb070d3033beb7bfcd0f90fe2ed8c24818ff735342f068a036fafc5aa55369"
SIZE=116
GUARD=bytes([179])*8
LIMIT=65535
BEGIN=bytes(3)
END=bytes((3,0,0))
CLEAR=bytes((4,0,0))


def source(n):
    require(n==26,"two roles and thirteen names")
    return (HERE/"live.hepta").read_bytes()


class Machine:
    def __init__(self,op):
        self.op=op
        self.area=ct.create_string_buffer(bytes(SIZE)+GUARD,SIZE+8)
        self.output=ct.create_string_buffer(bytes([165])+GUARD,9)
        self.calls=0

    def state(self):
        return self.area.raw[:SIZE]

    def request(self,data,status=0,*,cap=1,storage=SIZE):
        require(cap in (0,1,2) and 0<=storage<=SIZE+1 and type(data) is bytes,"test buffer")
        self.output.raw=bytes([165])+GUARD
        src=ct.create_string_buffer(data)
        old=self.state() if status else None
        code=self.op.invoke(src,len(data),self.output,cap,self.area,storage)
        self.calls+=1
        require(code==status,"native status")
        require(src.raw[:-1]==data and self.output.raw[1:]==GUARD and self.area.raw[SIZE:]==GUARD,"guards")
        if status:
            require(self.state()==old and self.output.raw[0]==165,"commit on error")
        return self.output.raw[0]

    def ack(self,data):
        require(self.request(data)==0,"acknowledgement")


def session(machine,episodes):
    model=Online("both")
    serial=bytearray(SIZE)
    digest=sha256()
    before=machine.calls
    turns=0
    require(machine.state()==bytes(SIZE),"new stream")
    for episode in episodes:
        model.start()
        machine.ack(BEGIN)
        serial[0]=1
        struct.pack_into("<I",serial,4,2)
        require(machine.state()==serial,"begin")
        for item in episode:
            role,name=item.role,item.proposal
            frame=bytes((1,role,name))
            issued=machine.request(frame)
            expected=model.offer(role,name)
            index=13*role+name if name else 0
            serial[:4]=bytes((2,index,name,expected))
            require(issued==expected and machine.state()==serial,"offer")
            # The current label is accessed after the native decision was returned and checked.
            truth=item.truth
            machine.ack(bytes((2,truth,0)))
            model.observe(truth)
            turns+=1
            struct.pack_into("<4BII",serial,0,3,0,0,0,model.balance,turns)
            if name:
                k=(role,name)
                struct.pack_into("<HH",serial,8+index*4,model.calls[k],model.correct[k])
                require(5*model.correct[k]-model.calls[k]==model.table[k],"count interpretation")
            require(machine.state()==serial,"learning")
            digest.update(bytes((issued,)))
        model.end()
        machine.ack(END)
        serial[0]=0
        require(machine.state()==serial,"episode")
    machine.ack(CLEAR)
    require(machine.state()==bytes(SIZE),"stream erased")
    result=model.result()
    actual=machine.calls-before
    require(actual==2*turns+2*len(episodes)+1,"number of requests")
    return result,digest.digest(),actual


def qualify(op):
    machine=Machine(op)
    for data in (b"",bytes(1),bytes(2),bytes(4)):
        machine.request(data,101)
    for cap in (0,2):
        machine.request(BEGIN,101,cap=cap)
    for storage in (0,1,115,117):
        machine.request(BEGIN,101,storage=storage)
    for code in range(5,256):
        machine.request(bytes((code,0,0)),102)
    bad_start=(END,bytes((1,0,0)),bytes((2,0,0)),bytes((0,1,0)),bytes((4,0,1)))
    for data in bad_start:
        machine.request(data,102)
    machine.ack(BEGIN)
    for data in (BEGIN,END,CLEAR,bytes((2,0,0))):
        machine.request(data,102)
    for role in range(256):
        for name in range(256):
            if role>=2 or name>13:
                machine.request(bytes((1,role,name)),102)
    machine.ack(bytes((1,1,13)))
    for data in (BEGIN,END,CLEAR,bytes((1,0,1)),bytes((2,1,1))):
        machine.request(data,102)
    for answer in range(15,256):
        machine.request(bytes((2,answer,0)),102)
    machine.ack(bytes((2,13,0)))
    machine.ack(END)
    machine.ack(CLEAR)
    require(machine.state()==bytes(SIZE),"after qualification")
    rejected=machine.calls-5
    for role,name,truth in product(range(2),range(14),range(15)):
        machine.ack(BEGIN)
        frame=bytes((1,role,name))
        update=bytes((2,truth,0))
        machine.ack(frame)
        machine.ack(update)
        require(machine.request(frame)==(name if name==truth else 0),"positive after observation")
        machine.ack(update)
        machine.ack(END)
        machine.ack(CLEAR)
    for label in (0,13):
        machine.ack(BEGIN)
        frame=bytes((1,1,13))
        update=bytes((2,label,0))
        for i in range(LIMIT):
            expected=13 if i and label==13 else 0
            require(machine.request(frame)==expected,"edge prediction")
            machine.ack(update)
        balance,rows=struct.unpack_from("<II",machine.state(),4)
        require((balance,rows)==(2+4*(LIMIT-1 if label else 0),LIMIT),"capacity balance")
        last=struct.unpack_from("<HH",machine.state(),112)
        require(last==(LIMIT,LIMIT if label else 0),"capacity counts")
        machine.request(frame,102)
        machine.ack(END)
        machine.request(BEGIN,102)
        machine.ack(CLEAR)
    return dict(bad_requests=rejected+4,triples=2*14*15,limits=2*LIMIT,requests=machine.calls)


def replay(op,tele,wf,folder):
    raw=(HERE/"reserve_score.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"reserve")
    manifest=json.loads(raw)
    for name,pin in manifest["code"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==pin,"state")
    trained,_,_,lock=run(tele)
    require(sha256(lock).hexdigest()==LOCK,"frozen")
    catalog=sources()
    previous=original(tele,wf)
    panels={}
    for domain,mode in product(DOMAINS,MODES):
        studies,obs,_=load_mode(catalog,previous,folder,domain,mode)
        bounds={t:boundaries(folder,catalog[domain,mode,t]) for t in TARGETS}
        for amount in AMOUNTS:
            tag=domain+"_"+mode+"_"+amount
            name="reserve_"+tag+".json"
            data=(HERE/name).read_bytes()
            require(sha256(data).hexdigest()==manifest["files"][name],"fold")
            frozen=json.loads(data)
            counts={}
            for order in ORDER:
                machine=Machine(op)
                digest=sha256()
                n=episodes=streams=updates=earnings=0
                for topic,who in product(TOPICS,TARGETS):
                    fold=topic+"_"+who
                    totals=[]
                    for p in PILOTS:
                        batches=make(studies[topic],who,obs,bounds[who],trained[topic,p,amount][0])
                        for episodes_here in batches:
                            ordered=episodes_here if order=="forward" else episodes_here[::-1]
                            v,trace,_=session(machine,ordered)
                            totals.append(v)
                            digest.update(trace)
                            n+=v["n"]
                            episodes+=v["episodes"]
                            streams+=1
                            updates+=v["updates"]
                            earnings+=v["fifths"]
                    for k,total in frozen[order]["folds"][fold]["both"].items():
                        require((min if k=="floor" else sum)(v[k] for v in totals)==total,"control")
                require(2*n+2*episodes+streams==machine.calls and streams==48,"requests")
                counts[order]=dict(n=n,episodes=episodes,streams=streams,updates=updates,
                         fifths=earnings,requests=machine.calls,ordered_decisions=digest.hexdigest())
            panels[tag]=counts
    return panels


def main(root,compiler,tele,wf,folder,out):
    with TemporaryDirectory() as scratch:
        op,identity=compile_head(root,compiler,Path(scratch),26,generator=source)
        checked=qualify(op)
        result=replay(op,tele,wf,folder)
        totals={k:sum(v[o][k] for v in result.values() for o in ORDER)
                for k in ("n","episodes","streams","updates","requests")}
        report=dict(previous=PIN,implementation=sha256((HERE/"live_check.py").read_bytes()).hexdigest(),
                    identity=identity,qualification=checked,panels=result,totals=totals)
        with out.open("xb") as fh:
            fh.write(dump(report))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
