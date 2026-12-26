"""Exact policy improvement in an observed prefix tree with a price per changed node."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction
from math import lcm

from ..student_teacher_objective import train as t

a,g,check = t.a,t.g,t.check
RULES = ("default","single","ties","name_single","name_ties","status","full","both","state_words","all")
READ = "continue"
DEFAULT = RULES[0]
MODES = ("joint","choose","stop","fixed")
PENALTY = 5  # hundredths of a one-account reward per changed node


def submit(state,action):
    if action==DEFAULT:
        return a.fixed(state,"mention_first")
    if action in ("all","state_words"):
        return a.fixed(state,action)
    if action in ("status","full","both"):
        def match(row):
            hit = row.full>0
            same = a.compatible(row,state.text)
            return (same if action=="status" else hit if action=="full" else hit and same)
        return tuple(j for j,row in enumerate(state.seen) if match(row))
    check(action in RULES[1:5])
    def priority(v):
        status = int(a.compatible(v,state.text))
        name = (min(v.full,2),min(v.title,3),min(v.options,3))
        fields = (*name,status) if action.startswith("name_") else (status,*name)
        return (int(v.mentioned),*fields,int(v.pending or v.delivered))
    fields = list(map(priority,state.seen))
    best = max(fields)
    tied = tuple(j for j,row in enumerate(fields) if row==best)
    return tied if action.endswith("ties") else tied[:1]


def branch(state,limit):
    j = len(state.seen)
    check(1<=j<=limit<=len(state.mentions))
    pre,post,many = a.policy.flags(state.text)
    item = state.seen[-1]
    left = any(state.mentions[j:])
    check(item.mentioned==state.mentions[j-1])
    step = (item.mentioned,left,a.compatible(item,state.text),item.title>0,item.full>0)
    token = sum(int(v)<<i for i,v in enumerate(step))
    if j==1:
        return (limit,many,int(bool(pre or post)),int(any(state.mentions)),token)
    return (token,)


def default(key):
    end = len(key)-4==key[0]
    mentioned = key[3]
    return DEFAULT if end or (mentioned and not key[-1]&2) else READ


def choices(key,mode):
    check(mode in MODES)
    baseline = default(key)
    if mode=="fixed" or (mode=="choose" and baseline==READ):
        return (baseline,)
    actions = RULES if mode!="stop" else (DEFAULT,)
    can_read = len(key)-4<key[0] and mode!="choose"
    offered = actions+((READ,) if can_read else ())
    return (baseline,)+tuple(k for k in offered if k!=baseline)


def execute(table,text,mentions,budget,take,log=None):
    check(budget in a.BUDGETS and mentions)
    seen,key = [],()
    limit = min(budget,len(mentions))
    for i in range(limit):
        seen.append(take(i))
        state = a.State(text,mentions,tuple(seen))
        key += branch(state,limit)
        rule = table.get(key,default(key))
        if log is not None:
            log.append((key,rule))
        if rule!=READ:
            return submit(state,rule)
    raise AssertionError("continued past budget")


def weights(lessons):
    levels = Counter((v.owner,v.source) for v in lessons)
    per_owner = Counter(owner for owner,source in levels)
    denominators = [per_owner[v.owner]*levels[v.owner,v.source] for v in lessons]
    scale = lcm(*denominators)
    numerators = [scale//den for den in denominators]
    check(sum(numerators)==len(per_owner)*scale and scale>=1)
    return scale,numerators


def catalog(lessons,budget):
    scale,numerators = weights(lessons)
    immediate,children = defaultdict(Counter),defaultdict(set)
    for lesson,w in zip(lessons,numerators,strict=True):
        limit = min(budget,len(lesson.steps))
        key = ()
        for j,state in enumerate(lesson.steps[:limit]):
            before = key
            key += branch(state,limit)
            children[before].add(key)
            for rule in RULES:
                reward = int(submit(state,rule)==lesson.target)
                immediate[key][rule] += w*(100*reward-2*(j+1))
    check(bool(immediate))
    return scale,immediate,children


@dataclass
class Policy:
    value:int
    edits:dict


def solve(catalogue,mode,penalty):
    scale,immediate,children = catalogue
    def subtree(keys):
        edits = {}
        value = 0
        for key in sorted(keys):
            candidates = []
            for action in choices(key,mode):
                cost = penalty*scale if action!=default(key) else 0
                if action==READ:
                    check(children[key])
                    part = subtree(children[key])
                else:
                    part = Policy(immediate[key][action],{})
                edits_here = dict(part.edits)
                if action!=default(key):
                    edits_here[key] = action
                candidates.append(Policy(part.value-cost,edits_here))
            # choices() puts the default first, then follows the fixed rule dictionary.
            best = max(candidates,key=lambda branch:(branch.value,-len(branch.edits)))
            value += best.value
            edits.update(best.edits)
        return Policy(value,edits)
    return subtree(children[()])


def verify(lessons,budget,policy,penalty,scale):
    denominator,w = weights(lessons)
    check(scale==denominator)
    active = Counter()
    raw,hits,reads = 0,0,0
    for lesson,weight in zip(lessons,w,strict=True):
        log,states = [],lesson.steps
        result = execute(policy.edits,states[0].text,states[0].mentions,budget,
                         lambda j:states[j].seen[-1],log)
        active.update(key for key,rule in log if rule!=default(key))
        correct = int(result==lesson.target)
        hits += correct
        reads += len(log)
        raw += weight*(100*correct-2*len(log))
    check(set(active)==set(policy.edits) and raw-penalty*scale*len(policy.edits)==policy.value)
    denom = sum(w)*100
    return dict(examples=len(lessons),raw_hits=hits,raw_reads=reads,edits=len(policy.edits),
                visits=sum(active.values()),utility=str(Fraction(raw,denom)),
                penalized=str(Fraction(policy.value,denom)),
                policy=g.root(sorted(policy.edits.items())))
