"""The only observed target is whether a completed tail needed another search."""
from collections import Counter
import json
from pathlib import Path
from random import Random
from time import perf_counter_ns as wall, process_time_ns as cpu

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.owner import check_matrix, expected
from host.native_cell.utility.replay import enroll
from stream_owner import require, opaque
from ..switch.protocol import Metered
from .market import METHOD, PURPOSE
from .agent import run_panel

PARTS = ("ES","ED","PS","PD")


def construct(stack,folder,key,worker,new):
    host = Controller(Path(folder)/key,"airline",create=new)
    stack.callback(host.close)
    return Metered(Endpoint(host,{METHOD:METHOD}),worker)


def allow(owner,shadow,*,approved=False):
    require(approved is True,"delivery approval")
    with owner.host._transaction():
        owner._authorize(shadow,SHADOW)
        owner.db.execute("CREATE TABLE priority_scope(reader TEXT PRIMARY KEY, purpose TEXT)")
        owner.db.execute("INSERT INTO priority_scope VALUES (?,?)",(opaque(shadow[2]),PURPOSE))


def current(owner,grant):
    with owner.host._transaction():
        owner._authorize(grant,SHADOW)
        row = owner.db.execute("SELECT purpose FROM priority_scope WHERE reader=?",
                               (opaque(grant[2]),)).fetchone()
        require(row == (PURPOSE,), "missing local priority scope")
        instance,revision,_,digest = owner.host._store._read()
        return owner.policy,owner._epoch(),instance,revision,digest


def fetch(owner,grant):
    version = current(owner,grant)
    matrix = [[0,0] for _ in range(5)]
    with owner.host._transaction():
        owner._authorize(grant,SHADOW)
        for row, in owner.db.execute("SELECT counts FROM cell_counts"):
            for pair, delta in zip(matrix,check_matrix(json.loads(row)),strict=True):
                for j in (0,1):
                    pair[j] += delta[j]
    q = expected(matrix)
    if any(sum(row) for row in matrix):
        require(owner.consume(*grant) == q,"native scores do not match")
    require(current(owner,grant)==version,"stale read")
    return version,q[1],matrix[1]


def actions(probs):
    return "".join("S" if probs[g+"S"] <= probs[g+"D"] else "D" for g in "EP")


def fixed(counts):
    def failure(direction):
        ok,miss = (sum(counts[g+direction][j] for g in "EP") for j in range(2))
        return (miss+1)/(ok+miss+2)
    return "SS" if failure("S")<=failure("D") else "DD"


async def teach(directory,side,folder,worker,stack):
    begin,c = wall(),cpu()
    channels,shadows = {},{}
    for key in PARTS:
        owner = construct(stack,folder,key,worker,True)
        channels[key] = owner,enroll(owner,LEARN)
        shadow = shadows[key] = enroll(owner,SHADOW)
        allow(owner,shadow,approved=True)
    rng = Random(20261226+side)
    schedule = [rng.choice("SD") for _ in range(280)]
    result,events = await run_panel(directory,side,lambda g,i:schedule[i],
                                    approved=True,teaching=channels)
    scores,counts = {},{}
    for key,(owner,_) in channels.items():
        _,score,row = fetch(owner,shadows[key])
        actual = Counter(len(log)-2 for chosen,log in events if log[0]+chosen == key)
        require(row == [actual[0],actual[1]],"feedback must count only completed tail calls")
        scores[key],counts[key] = score,row
    lease = dict(folder=str(folder),worker=str(worker),shadows=shadows,purpose=PURPOSE,approved=True)
    result.update(counts=counts, actions=actions(scores), fixed=fixed(counts),
                  profile={key:m.work for key,(m,_) in channels.items()},
                  whole_ns=wall()-begin,whole_cpu_ns=cpu()-c)
    return lease,result,events


class Advisor:
    def __init__(self,config,stack):
        require(config["approved"] is True and config["purpose"]==PURPOSE,"priority approval")
        self.snapshot = {}
        self.usage = Counter()
        scores = {}
        for key in PARTS:
            owner = construct(stack,config["folder"],key,config["worker"],False)
            grant = config["shadows"][key]
            version,score,_ = fetch(owner,grant)
            scores[key] = score
            self.snapshot[key] = owner,grant,version
        self.choice = actions(scores)

    def revoke(self):
        owner,grant,_ = self.snapshot["ES"]
        require(owner.revoke(grant[2])==1,"remove priority reader")
        self.usage.update(revocations=1)

    def __call__(self,group,index):
        # The frozen table requires every component even when this row is unchanged.
        try:
            for owner,grant,stamp in self.snapshot.values():
                require(current(owner,grant)==stamp,"priority version changed")
        except (PermissionError,ValueError):
            self.usage.update(fallback=1)
            return "S"
        self.usage.update(selected=1)
        return self.choice["EP".index(group)]
