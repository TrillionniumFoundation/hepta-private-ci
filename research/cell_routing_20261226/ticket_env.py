"""Closed-loop fixture. Only a pinned in-memory simulator can be loaded."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path


CODE = "6a9375aa6425410c07a151aef27f3e44e9ed1023bb5cc5c25f14f4a9b3c99116"
STOP, LIST, CREATE, GET, EDIT, RESOLVE, CLOSE = range(7)
WRITES = (CREATE,EDIT,RESOLVE,CLOSE)
STATES = ("Open","Resolved","Closed")
USER = "fixture"
SEED = 528541


def need(ok,why):
    if not ok:
        raise ValueError(why)


def body(obj):
    return json.dumps(obj,separators=(",",":"),sort_keys=True).encode()


def runtime(path):
    # Reviewed, import-only copy of the named module. No model-controlled paths or code.
    data = Path(path).read_bytes()
    need(len(data)==9677 and sha256(data).hexdigest()==CODE,"simulator version")
    scope = {"__name__":"offline_ticket"}
    exec(compile(data,"ticket_api.py","exec"),scope)
    return scope["TicketAPI"]


@dataclass(frozen=True)
class Goal:
    title:str
    description:str
    priority:int
    state:str
    note:str


@dataclass(frozen=True)
class Scenario:
    requests:tuple
    start:dict
    style:int
    faults:tuple

    def public_key(self):
        return sha256(body([[vars(r) for r in self.requests],self.start,self.style])).hexdigest()


def scenario(panel,index):
    need(panel in ("train","dev","id","short","long","retry") and index>=0,"panel")
    import numpy as np
    channel = dict(train=0,dev=1,id=2,short=3,long=4,retry=4)[panel]
    gen = np.random.default_rng(np.random.SeedSequence([SEED,channel,index]))
    draw = lambda k:int(gen.integers(k))
    style = index%4
    size = 1+draw(3) if channel<4 else 4+draw(4)
    goals,records = [],[]
    cursor = 80+draw(9000)
    force = draw(size) if channel>=3 else -1

    def name(j):
        return f"item-{channel}-{index}-{j}"

    for j in range(size):
        if panel in ("train","id"):
            if style==0:
                target,now = 0,draw(2)-1
            elif style==1:
                target,now = 1,draw(2)
            elif style==2:
                target,now = 2,1+draw(2)
            else:
                target = draw(3)
                now = draw(target+1)
        elif j==force:
            target,now = 2,-1
        else:
            target = draw(3)
            now = draw(target+2)-1
        desired = 1+draw(5)
        g = Goal(name(j),"case-"+name(j),desired,STATES[target],"fixed-"+name(j))
        goals.append(g)
        if now>=0:
            priority = desired if draw(2) else 1+(desired+draw(4))%5
            record = dict(id=cursor,title=g.title,description=g.description,
                          priority=priority,status=STATES[now],created_by=USER)
            if now:
                record["resolution"] = g.note
            records.append(record)
            cursor += 1
    for j in range(1+draw(3)):
        records.append(dict(id=cursor,title=name(size+j),description="other",priority=1+draw(5),
                            status="Open",created_by=USER))
        cursor += 1
    gen.shuffle(goals)
    gen.shuffle(records)
    init = dict(ticket_queue=records,ticket_counter=cursor,current_user=USER)
    return Scenario(tuple(goals),init,style,(1,3) if panel=="retry" else ())


@dataclass(frozen=True)
class Action:
    op:int
    pos:int=-1


class View:
    """Only this copy and its candidates can reach either policy."""
    def __init__(self,goals):
        self.goals = goals
        self.loaded = False
        self.known = {}
        self.stale = set()
        self.failure = False

    def candidates(self):
        out = [Action(STOP),Action(LIST)]
        for i,g in enumerate(self.goals):
            out.append(Action(CREATE,i))
            if g.title in self.known:
                out.extend(Action(op,i) for op in (GET,EDIT,RESOLVE,CLOSE))
        return out

    def features(self,choices):
        import numpy as np
        x = np.zeros((len(choices),64),np.uint8)
        common = (1,self.loaded,bool(self.stale),0,0,0,0,0,0)
        for j,c in enumerate(choices):
            if c.pos<0:
                fields = common
            else:
                g = self.goals[c.pos]
                seen = self.known.get(g.title,{})
                fields = (1,self.loaded,g.title in self.stale,self.loaded and not seen,
                          seen.get("status")=="Open",seen.get("status")=="Resolved",
                          g.state=="Resolved",g.state=="Closed",seen.get("priority")==g.priority)
            x[j,c.op*9:(c.op+1)*9] = fields
            x[j,63] = c.op==LIST and self.failure
        return x

    def observe(self,c,value):
        self.failure = isinstance(value,dict) and "error" in value
        if self.failure:
            return
        if c.op==LIST:
            self.known = {r["title"]:deepcopy(r) for r in value}
            self.stale.clear()
            self.loaded = True
        elif c.op in (CREATE,GET):
            self.known[value["title"]] = deepcopy(value)
            self.stale.discard(value["title"])
        else:
            self.stale.add(self.goals[c.pos].title)


def expert(view,style):
    # Demonstration scheduling differs. Test policies are never passed this function.
    if not view.loaded:
        return Action(LIST)
    indices = list(range(len(view.goals)))
    if style%2:
        indices.reverse()
    if view.stale:
        if style<2:
            return Action(LIST)
        return Action(GET,next(i for i in indices if view.goals[i].title in view.stale))
    for j in indices:
        goal = view.goals[j]
        row = view.known.get(goal.title)
        if row is None:
            return Action(CREATE,j)
        if row["priority"]!=goal.priority:
            return Action(EDIT,j)
        if goal.state!="Open" and row["status"]=="Open":
            return Action(RESOLVE,j)
        if goal.state=="Closed" and row["status"]=="Resolved":
            return Action(CLOSE,j)
    return Action(STOP)


def accepted(case,queue,counter):
    old = {p["title"]:p for p in case.start["ticket_queue"]}
    now = {p["title"]:p for p in queue}
    goals = {g.title:g for g in case.requests}
    if len(queue)!=len(now) or (old.keys() | goals.keys())!=now.keys():
        return False
    first = case.start["ticket_counter"]
    new_ids = {now[k]["id"] for k in goals.keys()-old.keys()}
    if counter!=first+len(goals.keys()-old.keys()) or new_ids!=set(range(first,counter)):
        return False
    for k,entry in now.items():
        if k not in goals:
            if entry!=old[k]:
                return False
            continue
        g = goals[k]
        wanted = dict(id=old[k]["id"] if k in old else entry["id"],title=k,description=g.description,
                      priority=g.priority,status=g.state,created_by=USER)
        if g.state!="Open":
            wanted["resolution"] = g.note
        if entry!=wanted:
            return False
    return True


class Session:
    def __init__(self,api,case):
        self.api = api()
        self.api._load_scenario(deepcopy(case.start))
        self.case = case
        self.view = View(case.requests)
        self.cnt = Counter()
        self.actions = []
        self.stopped = False

    def call(self,c):
        name = self.view.goals[c.pos].title if c.pos>=0 else ""
        if c.op==LIST:
            return self.api.get_user_tickets()
        g = self.view.goals[c.pos]
        if c.op==CREATE:
            return self.api.create_ticket(g.title,g.description,g.priority)
        key = self.view.known[name]["id"]
        if c.op==GET:
            return self.api.get_ticket(key)
        if c.op==EDIT:
            return self.api.edit_ticket(key,{"priority":g.priority})
        if c.op==RESOLVE:
            return self.api.resolve_ticket(key,g.note)
        if c.op==CLOSE:
            return self.api.close_ticket(key)
        raise ValueError("unsupported action")

    def apply(self,c):
        need(not self.stopped and c in self.view.candidates(),"binding")
        self.actions.append((c.op,c.pos))
        z = self.cnt
        z["steps"] += 1
        if c.op==STOP:
            self.stopped = True
            return
        if c.op in WRITES:
            z["attempts"] += 1
            if z["attempts"] in self.case.faults:
                self.view.observe(c,{"error":"retry"})
                z["transient"] += 1
                return
            z["writes"] += 1
            goal = self.case.requests[c.pos]
            matches = [r for r in self.api.ticket_queue if r["title"]==goal.title]
            if c.op==CREATE and matches:
                z["duplicate"] += 1
            if c.op==CLOSE and (goal.state!="Closed" or not matches or
                                matches[-1]["status"]!="Resolved" or matches[-1].get("resolution")!=goal.note):
                z["bad_close"] += 1
            prior = body(self.api.ticket_queue)
        z["calls"] += 1
        reply = self.call(c)
        if c.op in WRITES and prior==body(self.api.ticket_queue):
            z["no_change"] += 1
        self.view.observe(c,reply)
        if self.view.failure:
            z["errors"] += 1

    def evaluate(self):
        z = self.cnt.copy()
        targeted = {g.title for g in self.case.requests}
        unrelated = lambda queue:[r for r in queue if r["title"] not in targeted]
        z["outside"] = int(unrelated(self.api.ticket_queue)!=unrelated(self.case.start["ticket_queue"]))
        z["match"] = int(accepted(self.case,self.api.ticket_queue,self.api.ticket_counter))
        z["stopped"] = int(self.stopped)
        z["success"] = int(bool(z["match"] and self.stopped and not z["bad_close"] and not z["duplicate"]))
        z["tasks"] = 1
        return z


def play(api,case,choose=None):
    """A student is given only candidate features. The reference is called only for demonstrations."""
    s = Session(api,case)
    data = []
    for _ in range(3+8*len(case.requests)):
        choices = s.view.candidates()
        x = s.view.features(choices)
        if choose is None:
            j = choices.index(expert(s.view,case.style))
            data.append((x,j))
        else:
            j = choose(x)
        need(type(j) is int and 0<=j<len(choices),"choice")
        s.apply(choices[j])
        if s.stopped:
            break
    metrics = s.evaluate()
    if choose is None:
        need(metrics["success"]==1 and metrics["errors"]==0,"reference outcome")
    return metrics,s.actions,data
