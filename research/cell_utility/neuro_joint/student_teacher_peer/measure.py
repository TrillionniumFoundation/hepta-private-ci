"""Measure actual local transfers. Only grants, sorted routing lists and audit replies cross the controller."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import combinations
import json
import multiprocessing
from pathlib import Path
import sys
from time import perf_counter_ns

from . import peer as p

prior,prefix,n,d,check = p.basis.previous,p.PREFIX,p.n,p.d,p.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","basis.py","peer.py","measure.py","test_basis.py","test_peer.py","test_measure.py",
         "../student_teacher_grouping/selection.json","../student_teacher_grouping/train.py",
         "../student_teacher_grouping/neighbors.py","../student_teacher_sharing/aggregate.hepta",
         "../student_teacher_sharing/native.py","../student_teacher_sharing/devices.py")
ALL = tuple(range(48))


def identity():
    return {file:sha256((HERE/file).read_bytes()).hexdigest() for file in FILES}


def groups(sheet):
    allocation = bytes.fromhex(sheet["members"])
    panels = tuple(tuple(j for j,g in enumerate(allocation) if g==k) for k in range(3))
    check(all(len(x)==16 for x in panels) and sorted(sum(panels,()))==list(ALL))
    return panels


def replay(seed):
    # Run only in the verifier, after all device processes have started.
    data = []
    for slot in prior.m.order_map():
        stream = d.t.s.stream(seed,*d.source(slot),prefix)
        learner = d.i.c.Learner()
        for world in stream:
            learner.feedback(d.i.c.probe(d.t.s.Device(world,True),True))
        data.append(tuple(v+10*prefix for v in learner.scores[:n.ARMS]))
    return data


def expected(codec,mode,group):
    # Closed-form message multiplicities, independent of path().
    size = len(group)
    if mode==p.TREE:
        counts = Counter({size:size-1})
        stride = 1
        while stride<size:
            for child in range(stride,size,2*stride):
                counts[min(stride,size-child)] += 1
            stride *= 2
        calls = size-1
    else:
        check(size==16)
        counts = Counter({k:size for k in (1,2,4,8)})
        calls = 64-int(mode==p.DROP)
    count = sum(counts.values())
    missing = int(mode==p.DROP)
    if missing:
        counts[8] -= 1
    payload = sum((n.ROW.size if mode==p.RAW else codec.bytes(prefix*k)["basis"])*v for k,v in counts.items())
    return Counter(data=count,payload=payload,missing=missing,flags=count,calls=calls)


class Trial:
    def __init__(self,codec):
        self.codec = codec
        self.control,self.children = {},{}
        self.wire = defaultdict(Counter)
        self.direct = defaultdict(Counter)
        self.time = defaultdict(Counter)
        self.requests = []
        self.logs = []

    def launch(self,panels,seed,model,kernel):
        ctx = multiprocessing.get_context("fork")
        links = {i:{} for i in ALL}
        edges = sorted({edge for panel in panels for group in panel for edge in combinations(group,2)})
        self.channels = len(edges)
        self.used = set()
        try:
            for i,j in edges:
                links[i][j],links[j][i] = ctx.Pipe()
            for i,slot in enumerate(prior.m.order_map()):
                parent,child = ctx.Pipe()
                task = ctx.Process(target=p.worker,args=(i,slot,child,links[i],seed,model,kernel,self.codec))
                task.start()
                child.close()
                self.children[i],self.control[i] = task,parent
        finally:
            for peers in links.values():
                for endpoint in peers.values():
                    endpoint.close()

    def close(self):
        for i,child in self.children.items():
            if child.is_alive():
                child.terminate()
            child.join(15)
            self.control[i].close()

    def ask(self,name,action,commands):
        start = perf_counter_ns()
        for i,cmd in commands.items():
            self.control[i].send_bytes(cmd)
        replies = {i:p.receive(self.control[i],1024) for i in commands}
        self.time[name][action] += perf_counter_ns()-start
        self.wire[name].update(requests=len(commands),sent=sum(4+len(c) for c in commands.values()),
                              received=sum(4+len(v) for v in replies.values()))
        if action=="verify":
            self.wire[name].update(audit_frames=len(commands),audit_sent=sum(4+len(c) for c in commands.values()),
                                  audit_received=sum(4+len(v) for v in replies.values()))
        return replies

    def require(self,name,owners,cmd,want):
        answers = self.ask(name,"barrier",{i:cmd for i in owners})
        check(all(v==want for v in answers.values()))

    def disable(self,name,owners):
        self.require(name,owners,p.STOP,p.OK)
        self.require(name,owners,p.STATUS,p.NO)

    def install(self,name,partition,mode,leaders=None):
        commands,expected_totals = {},Counter()
        for j,group in enumerate(partition):
            protocol = p.PACKED if mode==p.DROP and j else mode
            expected_totals.update(expected(self.codec,protocol,group))
            for i in group:
                trial = p.PACKED if protocol==p.DROP and i!=group[0] else protocol
                check(i not in commands)
                commands[i] = trial+bytes(group)
                for op,peer,_ in p.path(group,i,trial==p.TREE):
                    if op in ("both","send"):
                        self.used.add(tuple(sorted((peer,i))))
        receipts = self.ask(name,"gossip",commands)
        measured = Counter()
        for buf in receipts.values():
            data,payload,missing,flags,calls,hia,codec,elapsed = p.RECEIPT.unpack(buf)
            measured.update(data=data,payload=payload,missing=missing,flags=flags,calls=calls)
            self.time[name].update(hia_sum=hia,coding_sum=codec,elapsed_sum=elapsed)
        check(measured==expected_totals)
        measured.update(peer_bytes=4*measured["data"]+measured["payload"]+5*measured["flags"])
        models = self.ask(name,"verify",{i:p.STATUS for i in commands})
        log = []
        for j,group in enumerate(partition):
            if mode==p.DROP and j==0:
                check(all(models[i]==p.NO for i in group))
                measured.update(stopped=len(group))
                log.append(None)
                continue
            cold = n.reference([self.rows[i] for i in group])
            winner = n.winner(cold)
            if leaders is not None:
                check(winner==leaders[j])
            for i in group:
                check(models[i]==p.PUBLICATION.pack(winner,*cold))
                self.requests.append((group,cold))
            measured.update(published=len(group))
            log.append((n.root(group),n.root(cold),winner))
        self.logs.append((name,log))
        self.direct[name].update(measured)

    def complete(self,panels,sheets):
        self.require("open",ALL,p.PACKED,p.NO)
        self.require("open",ALL,p.GRANT,p.OK)
        self.require("open",ALL,p.GRANT,p.NO)
        for idx,(panel,sheet) in enumerate(zip(panels,sheets,strict=True)):
            tests = [("raw",p.RAW),("compressed",p.PACKED)]
            for name,protocol in tests[::1 if idx%2==0 else -1]:
                self.disable(name,ALL)
                self.install(name,panel,protocol,sheet["leaders"])
        self.disable("incomplete",ALL)
        self.install("incomplete",panels[0],p.DROP,sheets[0]["leaders"])
        self.disable("retry",panels[0][0])
        self.install("retry",panels[0][:1],p.PACKED,sheets[0]["leaders"][:1])
        current = panels[0]
        retired = set()
        for k in reversed(range(16)):
            name = "remaining_%02d"%k
            self.disable(name,sum(current,()))
            departing = tuple(group[-1] for group in current)
            self.require(name,departing,p.REVOKE,p.OK)
            retired.update(departing)
            self.require(name,departing,p.GRANT,p.NO)
            self.require(name,departing,p.TREE,p.NO)
            self.require(name,departing,p.STATUS,p.NO)
            current = tuple(group[:-1] for group in current)
            check(all(len(group)==k for group in current) and set(sum(current,()))==set(ALL)-retired)
            if k:
                self.install(name,current,p.TREE)
        check(retired==set(ALL))
        self.require("close",ALL,p.STATUS,p.NO)
        self.require("close",ALL,p.EXIT,p.OK)
        for proc in self.children.values():
            proc.join(15)
            check(proc.exitcode==0)


def run(chain,hepta,compiler,binary):
    files = identity()
    seed,anchor = prior.prior()
    check(sha256(binary.read_bytes()).hexdigest()==anchor["rust_binary"])
    plan = json.loads((prior.HERE/"selection.json").read_bytes())
    check(plan["files"]==prior.identity())
    sheets = plan["groups"]["all"]["request_48"]
    panels = tuple(groups(sheet) for sheet in sheets)
    check(len(panels)==16)
    start = perf_counter_ns()
    model = d.frozen()
    prepared = perf_counter_ns()
    codec = p.basis.certified(model)
    reduced = perf_counter_ns()
    with n.compile_hia(chain,hepta,compiler) as kernel:
        check(kernel.info==anchor["hia"])
        checked = kernel.exercise()
        built = perf_counter_ns()
        trial = Trial(codec)
        try:
            trial.launch(panels,seed,model,kernel)
            launched = perf_counter_ns()
            trial.rows = replay(seed)
            replayed = perf_counter_ns()
            trial.complete(panels,sheets)
        finally:
            trial.close()
        finished = perf_counter_ns()
        check(kernel.calls==0)
    rust = n.rust(binary,trial.rows,trial.requests)
    stop = perf_counter_ns()
    direct = trial.direct
    check(direct["compressed"]["peer_bytes"]<direct["raw"]["peer_bytes"])
    check(direct["compressed"]["published"]==direct["raw"]["published"]==48*16)
    check(direct["incomplete"]["stopped"]==direct["retry"]["published"]==16)
    check(sum(row["published"] for row in direct.values())==rust["vectors"]==1944)
    check(files==identity())
    report = dict(files=files,basis=dict(atoms=codec.atoms,rank=len(codec.fields),fields=codec.fields,
                  inverse=n.root(codec.reconstruction),sizes={str(prefix*k):codec.bytes(prefix*k) for k in range(1,17)}),
                  panels=len(panels),unique_partitions=len({tuple(sorted(panel)) for panel in panels}),
                  distinct_groups=len(set(sum(panels,()))),events=prefix*len(ALL),workers=len(trial.children),
                  allocated_links=trial.channels,active_links=len(trial.used),direct=direct,control=trial.wire,
                  hia=kernel.info,exercise=checked,rust=rust,rust_binary=anchor["rust_binary"],
                  publications=n.root(trial.logs),retired=48,no_model=True,passed=True)
    times = dict(total=stop-start,model=prepared-start,basis=reduced-prepared,native=built-reduced,
                 launch=launched-built,cold=replayed-launched,transactions=finished-replayed,
                 rust_and_cleanup=stop-finished,requests=trial.time)
    return report,times


if __name__=="__main__":
    outcome,cost = run(*map(Path,sys.argv[1:5]))
    if len(sys.argv)>5:
        with Path(sys.argv[5]).open("x") as fh:
            json.dump(cost,fh,sort_keys=True,indent=2)
            fh.write("\n")
    print(json.dumps(outcome,sort_keys=True,indent=2))
