"""Crash-restartable evidence for this public, offline SDK diagnostic only.

Single writer. No raw text, personal trace, identity assertion, or economic use.
Replays of a committed round never count as new live forwards.
"""
import asyncio
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from time import perf_counter_ns as clock

from massive_data import KEYS, N, ROOT, checked
from massive_live import live
from massive_online import PANEL, SECOND, TEXT, fixed, observe, rollback, shadow, streams
from massive_panel import body, digest, require

IMAGES = {
    "implementation/engine.so":"81ede3851966429a9c7130b2ecdafd4084a9984b3de432189184b002b2252a84",
    "biased.so":"b1c9fa56bb9768f5893b476eac54d9947359dd2dcf761c07b0052b937232bb0f",
}
SCHEMA = "public-offline-q4-observation-v1"


def commit(path, obj):
    with NamedTemporaryFile(dir=path.parent, prefix=".part-", delete=False) as f:
        f.write(body(obj)+b"\n")
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(f.name,path)
    finally:
        os.unlink(f.name)
    fd = os.open(path.parent, os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path):
    b = path.read_bytes()
    v = json.loads(b)
    require(body(v)+b"\n"==b, "noncanonical batch")
    return v


def start():
    return digest([SCHEMA, PANEL,SECOND,TEXT,KEYS,N,IMAGES])


def name(folder,pos):
    return folder/f"round-{pos:04}.json"


def counts(task, observations):
    single = sum(len(task.groups[s])==1 for i,s,a in observations)
    return [4,4-single,single]


def check_batch(task, cap, rows, k, pos, head, rec):
    require(isinstance(rec,dict) and set(rec)=={"schema","parent","source","position","rows",
            "predictions","calls","observation_ns","peak","events"},"format")
    require(rec["schema"]==SCHEMA and rec["source"]==k and type(rec["position"]) is int and
            rec["position"]==pos and rec["parent"]==head and body(rec["rows"])==body(list(rows)),"identity")
    events = rec["events"]
    require(len(events)==4 and all(len(entry)==3 and all(type(x) is int for x in entry)
            for entry in events) and sorted(i for i,s,a in events)==sorted(rows),"order")
    require(all(0<=a<60 and a==int(cap.choices[i,1]) and s==int(task.owner[a]) for i,s,a in events),
            "uncached action disagreement")
    require(body(rec["calls"])==body(counts(task, events)) and type(rec["peak"]) is int and rec["peak"]==4
            and type(rec["observation_ns"]) is int and rec["observation_ns"]>0, "model calls")
    return digest(rec)


class Student:
    def __init__(self, task, bank, state):
        self.task,self.bank,self.state = task,bank,state
        self.groups = streams(task)
        self.head = start()
        self.pos = 0
        self.summary = []
        self.traces = []

    def apply(self, record):
        j, step = divmod(self.pos,len(self.groups))
        require(j<len(KEYS),"episode overrun")
        source, who = KEYS[j], 1<<j
        rows = self.groups[step]
        new_head = check_batch(self.task,self.bank[source],rows,source,self.pos,self.head,record)
        guesses = shadow(self.state,rows)
        require(body(record["predictions"])==body(guesses),"state before observation")
        if step==0:
            self.state.grant(who,learn=True,steps=True)
            self.traces.append(sha256())
            self.summary.append(dict(key=source,source=who,edits=[0,0],status=Counter(),order=[],
                                     hits=[[0,0] for _ in range(4)],forwards=[0,0,0],max_error=0.,
                                     observation_ns=0,peak=4))
        rep = self.summary[-1]
        rep["observation_ns"] += record["observation_ns"]
        for z,n in enumerate(record["calls"]):
            rep["forwards"][z]+=n
        for i,s,a in record["events"]:
            guess = guesses[rows.index(i)]
            label = int(self.task.action[i])
            front = int(self.task.owner[label])==s
            leaf = label==a
            turn = self.state.begin(who,i)
            kind,r,l = self.state.deliver(turn,s,a,route_ok=front,complete=leaf)
            self.traces[-1].update(body([i,*guess,s,a,front,leaf,kind,r,l])+b"\n")
            rep["order"].append(i)
            rep["status"][kind]+=1
            rep["edits"][0]+=r
            rep["edits"][1]+=l
            for j,g in enumerate(guess):
                rep["hits"][int(self.task.peer[i])][j]+=int(g==label)
            if r or l:
                rep["max_error"] = max(rep["max_error"],*self.state.verify())
        require(not self.state.pending,"pending action")
        self.head = new_head
        self.pos+=1
        if step+1==len(self.groups):
            rep["events"] = self.traces[-1].hexdigest()

    def finish(self):
        require(self.pos==len(KEYS)*len(self.groups),"incomplete")
        self.state.verify()
        expected = [digest([l.bits.tolist(),l.target.tolist()]) for l in (self.state.route,self.state.leaf)]
        return dict(schema=SCHEMA, panel=PANEL, prior=SECOND, head=self.head, rounds=self.pos,
                    results=self.summary, states=expected, revoked=rollback(self.state))


def resume(folder):
    student = Student(*fixed(ROOT, True))
    entries = sorted(folder.glob("round-*"))
    require(len(entries)<=len(KEYS)*len(student.groups),"oversize")
    for pos,path in enumerate(entries):
        require(path==name(folder,pos) and path.is_file() and not path.is_symlink(),"round gap")
        student.apply(read(path))
    return student


async def capture(student, f, texts, policy, counter):
    j, step = divmod(student.pos,len(student.groups))
    k = KEYS[j]
    rows = student.groups[step]
    guesses = shadow(student.state,rows)
    observations = []
    pending,peak = 0,0

    async def probe(i):
        nonlocal pending,peak
        pending+=1
        peak=max(peak,pending)
        try:
            service,action = await observe(f,student.task.groups,texts[i],policy)
            observations.append([i,service,action])
        finally:
            pending-=1

    begin = clock()
    prior = list(counter)
    await asyncio.gather(*(probe(i) for i in rows))
    duration = clock()-begin
    require(pending==0,"hook cleanup")
    return dict(schema=SCHEMA,parent=student.head,source=k,position=student.pos,rows=list(rows),
                predictions=guesses,calls=[v-u for u,v in zip(prior,counter,strict=True)],
                observation_ns=duration,peak=peak,events=observations)


async def run(home, folder, key, limit):
    from open_teacher import import_fixture
    from desk_capture import load_bank
    folder.mkdir(mode=0o700,exist_ok=True)
    require(key in tuple(KEYS) and 1<=limit<=N//4, "launch range")
    j = KEYS.index(key)
    state = resume(folder)
    offset = state.pos-j*len(state.groups)
    require(0<=offset<len(state.groups), "model order")
    f = import_fixture()
    texts = checked(home/"panel"/"local_text93.json",TEXT)
    root = home/("m80" if key=="m" else key)
    image = "biased.so" if key=="m" else "implementation/engine.so"
    lib = home/image
    require(sha256(lib.read_bytes()).hexdigest()==IMAGES[image],"device engine")
    model,device,_,pin = load_bank(key,str(root))
    cap = state.bank[key]
    require(cap.record["source"]==pin,"model version")
    with device(str(lib),model.shape,model) as engine:
        policy,counter = live(model,engine,state.task,cap.domain[:N],cap.action[:N])
        for i in range(offset,min(offset+limit,len(state.groups))):
            packet = await capture(state,f,texts,policy,counter)
            path = name(folder,state.pos)
            state.apply(packet)
            commit(path,packet)
            if i%10==0 or i+1==len(state.groups):
                print(key,i+1,counter,state.head,flush=True)
    cold = resume(folder)
    require(cold.head==state.head and cold.summary==state.summary,"restart")
    if state.pos==len(KEYS)*len(state.groups):
        finalize(folder)


def finalize(folder):
    cold = resume(folder)
    result = cold.finish()
    dest = folder/"complete.json"
    if dest.exists():
        prior = read(dest)
        for old,new in zip(prior["revoked"],result["revoked"],strict=True):
            require(old[-1]>0 and new[-1]>0, "withdrawal time")
            new[-1] = old[-1]
        require(body(prior)==body(result),"completion mismatch")
    else:
        commit(dest,result)
    print("complete",cold.pos,digest(result))


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="finalize":
        finalize(Path(sys.argv[2]).resolve())
    else:
        asyncio.run(run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3],int(sys.argv[4])))
