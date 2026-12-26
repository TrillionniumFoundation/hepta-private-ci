"""One independent edit to a fixed authorized baseline. Trusted local simulation only."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
import re
from secrets import token_hex

from prefix import encoded
from stream_owner import require
from ..student_teacher_equivalence import classes as q

m,c = q.m,q.m.c
MODES = ("scan","indexed","checkpoint8","checkpoint4","suffix","sync","stale")
STRIDE = dict(scan=0,indexed=0,checkpoint8=8,checkpoint4=4,suffix=1,sync=1,stale=1)
ZERO = (F(0),)*4


def state(row):
    obs = row.context.observed
    key = "".join(str(int(x)) for x in (len(obs.roster)>=2,bool(obs.past),
                  bool(set(obs.references)-obs.past),len(obs.roster)>len(obs.past)))
    return row.context.state(key)


def evaluate(h,row,programs):
    code,choices = m.r.batch.options(row.context.observed)
    names = programs[row.context.state(code)]
    actions = tuple(choices[m.RULES[i]] for i in names)+(frozenset(),)
    advances = h.advance(row.target,actions)
    terms = {}
    if h.seen>=2:
        pool = actions[c.POOL]
        for i in c.ALTS:
            a = actions[i]
            if a==pool:
                continue
            hits = int(bool(row.target))*((a==row.target)-(pool==row.target))
            extra = len(a-row.target)-len(pool-row.target)
            terms[c.features(h,actions,i,False)] = (1,hits-extra,extra,hits)
    return advances,terms


def update(summary,before,after,divisor):
    for key in sorted(set(before)|set(after)):
        a = before.get(key,ZERO)
        b = after.get(key,ZERO)
        if a==b:
            continue
        old = summary.get(key,ZERO)
        now = tuple(v+F(y-x,divisor) for v,x,y in zip(old,a,b,strict=True))
        if now[0]==0:
            require(now==ZERO,"unbalanced removal")
            summary.pop(key)
        else:
            require(now[0]>0,"negative mass")
            summary[key] = now


def pack(summary):
    return {k:[str(x) for x in v] for k,v in summary.items()}


def correction(before,after):
    return [[k,[str(v) for v in after[k]] if k in after else None]
            for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)]


def unwrap(raw,header):
    require(type(raw) is bytes and 0<len(raw)<=65536,"bounded local message")
    obj = json.loads(raw)
    require(type(obj) is list and len(obj)==2 and encoded(obj)==raw and
            encoded(obj[0])==encoded(header) and type(obj[1]) is list,"message binding")
    return obj[1]


def apply(before,raw,header):
    result = dict(before)
    previous = ""
    for k,v in unwrap(raw,header):
        require(type(k) is str and previous<k and
                re.fullmatch(r"[0124],(less|more|different),[01],[01],(-1|0|1)",k),"group")
        previous = k
        if v is None:
            require(k in result,"missing group")
            result.pop(k)
        else:
            require(type(v) is list and len(v)==4 and all(type(a) is str and len(a)<=256 for a in v),
                    "response")
            values = tuple(map(F,v))
            mass,gain,extra,hits = values
            require(list(map(str,values))==v and 0<mass<=1 and gain==hits-extra and abs(hits)<=mass
                    and result.get(k)!=values,"calibration values")
            result[k] = values
    return result


def message(header,baseline,target):
    changes = []
    for j,((k,a),(other,b)) in enumerate(zip(baseline,target,strict=True)):
        require(k==other,"same fine-state inventory")
        if a!=b:
            changes.append([j,"".join(map(str,b))])
    require(bool(changes),"nothing to send")
    return encoded([header,changes])


def parse(raw,header,baseline,common):
    patch = {}
    previous = -1
    for idx,codes in unwrap(raw,header):
        require(type(idx) is int and previous<idx<len(baseline) and type(codes) is str and
                re.fullmatch("[0-9]{4}",codes),"request")
        previous = idx
        key,old = baseline[idx]
        changes = tuple(map(int,codes))
        partition = common[q.coarse(key)]
        require(changes!=old and all(partition[k]==k for k in changes),"canonical change")
        patch[key] = changes
    require(patch,"empty request")
    return patch


def trials(device):
    for group in device.local.values():
        sizes = Counter(row.task for trial in group for row in trial)
        for trial in group:
            yield trial,3*len(sizes)*sizes[trial[0].task]


class Cache:
    """Per-device, sealed and revocable. Edits here never overwrite the baseline."""
    def __init__(self,device,ticket,entry,common,mode,*,approved=False):
        require(approved is True and mode in MODES and ticket is entry[2],"separate cache approval")
        device.valid(ticket,"sealed")
        self.device,self.ticket,self.mode,self.common = device,ticket,mode,common
        self.version = token_hex(16)
        self.baseline = q.index(entry[0],common)
        self.reply = dict(entry[1])
        self.index = defaultdict(list)
        self.checkpoints = {}
        self.stride = STRIDE[mode]
        self.visited = 0
        programs = dict(self.baseline)
        if mode!="scan":
            for e,(trial,_) in enumerate(trials(device)):
                h = c.History()
                for j,row in enumerate(trial):
                    key = state(row)
                    self.index[key].append((e,j))
                    if self.stride:
                        if j and j%self.stride==0:
                            self.checkpoints[e,j] = h
                        h,_ = evaluate(h,row,programs)
                    self.visited += 1
            require(set(self.index)==set(programs),"posting inventory")
        device.valid(ticket,"sealed")

    def header(self,branch):
        self.device.valid(self.ticket,"sealed")
        require(type(branch) is int and 0<=branch<26,"independent scenario")
        return (self.ticket.slot,self.version,0,1,branch)

    def close(self):
        self.reply.clear()
        self.index.clear()
        self.checkpoints.clear()
        self.baseline = ()
        self.version = self.ticket = None

    def size(self):
        self.device.valid(self.ticket,"sealed")
        # Ordered by the baseline's public state list and local trial/turn ordering.
        posts = [self.index[k] for k,_ in self.baseline] if self.index else []
        history = [[int(h.difference),int(h.parallel),h.advantages] for h in self.checkpoints.values()]
        return len(encoded([self.version,self.baseline,pack(self.reply),self.stride,posts,history]))

    def locations(self,patch,counts):
        affected = defaultdict(set)
        if self.mode=="scan":
            for e,(trial,_) in enumerate(trials(self.device)):
                for j,row in enumerate(trial):
                    counts["scanned"] += 1
                    if state(row) in patch:
                        affected[e].add(j)
        else:
            for key in patch:
                for e,j in self.index[key]:
                    affected[e].add(j)
                    counts["postings"] += 1
        return affected

    def run(self,raw,branch):
        header = self.header(branch)
        patch = parse(raw,header,self.baseline,self.common)
        counts = Counter(changed_states=len(patch))
        affected = self.locations(patch,counts)
        old = dict(self.baseline)
        new = dict(old,**patch)
        answer = dict(self.reply)
        for e,(trial,denom) in enumerate(trials(self.device)):
            if e not in affected:
                continue
            changed = sorted(affected[e])
            counts["trials"] += 1
            counts["affected"] += len(changed)
            start = changed[0]//self.stride*self.stride if self.stride else 0
            prior = actual = self.checkpoints[e,start] if start else c.History()
            for j in range(start,len(trial)):
                if self.mode=="stale":
                    if j not in affected[e]:
                        continue
                    prior = actual = self.checkpoints[e,j] if j else c.History()
                elif self.mode=="sync":
                    if j not in affected[e] and prior==actual:
                        if j>changed[-1]:
                            break
                        counts["skip_gap"] += 1
                        continue
                    if j in affected[e] and prior==actual and j:
                        prior = actual = self.checkpoints[e,j]
                if prior!=actual:
                    counts["history_differs"] += 1
                prior,before = evaluate(prior,trial[j],old)
                actual,after = evaluate(actual,trial[j],new)
                counts["replayed"] += 1
                counts["terms_changed"] += int(before!=after)
                counts["indirect"] += int(before!=after and j not in affected[e])
                update(answer,before,after,denom)
        entries = correction(self.reply,answer)
        counts["groups"] += len(entries)
        counts["deleted"] += sum(v is None for _,v in entries)
        self.device.valid(self.ticket,"sealed")
        return encoded([header,entries]),counts
