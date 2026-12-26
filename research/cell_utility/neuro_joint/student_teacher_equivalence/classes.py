"""Equivalence for the ten fixed rules, over all views or one sealed device's views."""
from collections import Counter
from itertools import combinations
import json
import random

from prefix import encoded
from stream_owner import require
from ..student_teacher_withdraw import cell as m

batch = m.r.batch
RULES = m.RULES
N = len(RULES)
IDENTITY = tuple(range(N))
require(N==10 and RULES==("none","roster","unread","mentioned","new_mentions","prefer_all",
                           "first","first_unread","last_mention","prefer_first"),"rule list")


def subset(n):
    roster = range(n)
    for i in range(n+1):
        yield from combinations(roster,i)


def witnesses(n):
    roster = tuple(range(n))
    groups = tuple(subset(n))
    for done in groups:
        past = frozenset(done)
        for mentioned in groups:
            for key in mentioned or (None,):
                refs = tuple(i for i in mentioned if i!=key)+(key,) if mentioned else ()
                yield batch.Observation(roster,past,refs,"known")


def refine(old,choices):
    """Refine equivalence by the current row, always using the first index as representative."""
    ids = {}
    return tuple(ids.setdefault((old[i],choices[k]),i) for i,k in enumerate(RULES))


def universal():
    report = Counter()
    classes = {}
    first = {}
    for size in range(7):
        for obs in witnesses(size):
            code,choices = batch.options(obs)
            before = classes.get(code,(0,)*N)
            after = refine(before,choices)
            classes[code] = after
            report["views"] += 1
            if before!=after:
                for i,j in combinations(IDENTITY,2):
                    if before[i]==before[j] and after[i]!=after[j]:
                        first[code,i,j] = size
    report["states"] = len(classes)
    report["separated_pairs"] = len(first)
    report["equivalent_pairs"] = len(classes)*N*(N-1)//2-len(first)
    report["largest_minimum_size"] = max(first.values())
    report["memberships"] = report["views"]*N
    return classes,report


def verify_longer(classes):
    rng = random.Random(26122503)
    counts = Counter()
    for n in range(7,257):
        roster = tuple(range(n))
        for j in range(8):
            past = frozenset(rng.sample(roster,rng.randrange(n+1))) if j%2 else frozenset()
            if j<2:
                refs = ()
            elif j<4:
                refs = (rng.choice(roster),)*5
            else:
                refs = tuple(rng.choices(roster,k=rng.randrange(4*n+1)))
            code,opts = batch.options(batch.Observation(roster,past,refs,"known"))
            require(classes[code]==refine(classes[code],opts),"bad universal class")
            counts["views"] += 1
            counts["repeated"] += int(len(set(refs))<len(refs))
    return counts


def rows(device):
    for trials in device.local.values():
        for trial in trials:
            yield from trial


def private(device,ticket,*,approved=False):
    """A separate, optional disclosure. The ordinary training grant is insufficient."""
    require(approved is True,"additional disclosure approval")
    device.valid(ticket,"sealed")
    table = {}
    for row in rows(device):
        code,choices = batch.options(row.context.observed)
        state = row.context.state(code)
        table[state] = refine(table.get(state,(0,)*N),choices)
    device.valid(ticket,"sealed")
    return table


def coarse(state):
    return state.split(".",1)[0]


def roots(public):
    return [i for i,j in enumerate(public) if i==j]


def send(device,ticket,classes,*,approved=False):
    """Sparse changes only. Both sides already know the sorted list of fine states."""
    table = private(device,ticket,approved=approved)
    payload = []
    for j,(key,partition) in enumerate(sorted(table.items())):
        common = classes[coarse(key)]
        if common!=partition:
            payload.append([j,"".join(str(partition[i]) for i in roots(common)[1:])])
    return encoded([ticket.slot,payload])


def receive(raw,ticket,states,classes):
    require(type(raw) is bytes and 0<len(raw)<=65536,"metadata")
    slot,entries = json.loads(raw)
    require(type(slot) is int and slot==ticket.slot and type(entries) is list and
            encoded([slot,entries])==raw and list(states)==sorted(set(states)),"metadata envelope")
    table = {state:classes[coarse(state)] for state in states}
    previous = -1
    for j,digits in entries:
        require(type(j) is int and previous<j<len(states) and type(digits) is str and
                digits.isascii() and digits.isdecimal(),"row order")
        previous = j
        key = states[j]
        common = table[key]
        reps = roots(common)
        require(len(digits)==len(reps)-1,"class count")
        mapping = dict(zip(reps,(0,*map(int,digits)),strict=True))
        require(all(k>=v and mapping.get(v)==v for k,v in mapping.items()),"canonical classes")
        merged = tuple(mapping[i] for i in common)
        require(merged!=common,"redundant classes")
        table[key] = merged
    return table


def index(request,classes=None,table=None):
    if classes is None:
        require(table is None,"missing public classes")
        return request
    def project(key,indices):
        partition = table[key] if table is not None else classes[coarse(key)]
        return tuple(partition[i] for i in indices)
    return tuple((k,project(k,indices)) for k,indices in request)


def refresh(device,ticket,old,current,classes=None,table=None):
    """Assume honest local reports and the same immutable training snapshot throughout."""
    device.valid(ticket,"sealed")
    require(ticket is old[2],"sealed authorization changed")
    if index(old[0],classes,table)==index(current,classes,table):
        return (current,old[1],ticket),True
    answer = device.answer(ticket,current)
    device.valid(ticket,"sealed")
    return (current,answer,ticket),False


def observed_equal(device,old,new):
    left,right = dict(old),dict(new)
    for row in rows(device):
        code,choices = batch.options(row.context.observed)
        key = row.context.state(code)
        if any(choices[RULES[i]]!=choices[RULES[j]] for i,j in zip(left[key],right[key],strict=True)):
            return False
    return True
