"""Universal one-event support and the exact partition induced by 132 policy rewards."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from ..student_teacher_feedback import evaluate as old

t,c,z,p,check = old.t,old.c,old.z,old.p,old.check
MODES = ("binary","label")


def branch(reference,name):
    rows = old.population(reference,name)
    selected = {world:w*F(5,2) for world,w in rows.items() if world.kind in old.AMBIGUOUS}
    check(sum(selected.values())==p.TOTAL)
    return selected


def history(world):
    # Canonical representation is independent of the order in which acquired bits were asked for.
    flags = z.start(world)
    for j in range(4):
        for mask in range(1<<j):
            rows = tuple(v if mask&(1<<i) else (*v[:6],-1) for i,v in enumerate(world.observed[:j]))
            for value in (-1,int(world.kind=="color")):
                yield z.State(flags.before,flags.many,flags.marks,value,rows)


def baseline(world):
    api = t.s.Device(world,False)
    tape,answer,ok,bill = c.probe(api,False)
    check(answer==world.truth and bill==2*api.state.j+sum(api.state.bought))
    strength,strong_counts = alternative(t.s.Device(world,False))
    check(strength==c.rewards(tape,answer) and api.state.bought==strong_counts[2:])
    q,i = api.state.bought
    return strength,(ok,3,q,i),strong_counts


def alternative(device):
    start = device.start()
    rows = tuple(device.call(z.READ) for _ in range(3))
    needed = not any(row[4] or row[5] for row in rows)
    query = device.call(z.QUERY) if needed else 1
    items,payload = 0,[]
    for j,row in enumerate(rows):
        valid = int(row[1]==start.before)
        dual = row[4] and row[5]
        joint = -1 if dual else 0
        if valid and dual:
            joint = device.call(z.item(j))
            items += 1
        payload.append((0,valid,1-valid,*row[3:],joint))
    pick = prefer(payload,1)
    ok,label,bill = device.finish(pick)
    check(label is None and bill==6+int(needed)+items)
    answer = c.infer(candidates(payload,1),pick.bit_length()-1,ok)
    return c.rewards(c.Tape(query,tuple(payload)),answer),(ok,3,int(needed),items)


def candidates(rows,before):
    observed = tuple(i for i,v in enumerate(rows) if v[1]==before)
    check(1<=len(observed)<=2)
    return observed if len(observed)==2 else (*observed,3)


def prefer(rows,before):
    valid = tuple(i for i,v in enumerate(rows) if v[1]==before)
    def rank(i):
        row = rows[i]
        return int(row[6]==1),int(row[4] and row[5]),row[4],row[5]
    return 1<<max(valid,key=rank)


def terminal(classes,choice,mode):
    check(mode in MODES)
    decoder = {}
    for target,group in classes.items():
        if len(group)!=1:
            return None
        key = target if mode=="label" else int(choice==target)
        value, = group
        if decoder.setdefault(key,value)!=value:
            return None
    return decoder


@dataclass
class Support:
    dag:tuple
    vectors:dict
    by_state:dict
    dictionary:tuple
    admissible:dict


def build(rows):
    dag = z.construct(rows)
    partitions = defaultdict(lambda:defaultdict(set))
    totals = defaultdict(Counter)
    identifiers,values = {},{}
    for x,weight in rows.items():
        vector,_,_ = baseline(x)
        identifier = identifiers.setdefault(vector,len(identifiers))
        values[x] = identifier
        for state in history(x):
            partitions[state][x.truth].add(identifier)
            totals[state][x.truth] += weight
    choices = {mode:{} for mode in MODES}
    check(len(partitions)==len(dag[0]))
    for node in dag[0]:
        s = node.state
        check(totals[s]==node.labels)
        for mode in MODES:
            choices[mode][s] = {pick:mapping for pick in range(1<<s.j)
                if (mapping:=terminal(partitions[s],pick,mode)) is not None}
        check(set(choices["binary"][s])<=set(choices["label"][s]))
    return Support(dag,values,partitions,tuple(identifiers),choices)


def disclosure(support):
    out = Counter()
    for s,classes in support.by_state.items():
        binary = support.admissible["binary"][s]
        full = support.admissible["label"][s]
        out["binary" if binary else "label_only" if full else "continue"] += 1
        if binary and len(classes)>1 and len(set.union(*classes.values()))==1:
            out["same_vector_multiple_targets"] += 1
        if binary and len(binary)<1<<s.j:
            out["binary_restricts_submission"] += 1
    return dict(states=len(support.by_state),vectors=len(support.dictionary),
                digest=p.g.root(support.dictionary),counts=out)
