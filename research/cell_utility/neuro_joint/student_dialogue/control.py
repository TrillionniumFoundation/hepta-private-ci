"""Exact finite decision trees over authorized binary requests. No task input to policy."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache

from student import retail as env
from ..amplitude.signals import check

GOALS=(env.REPORT,env.CANCEL,env.MOVE,env.RETURN)
ASK=F(1,10)
ABSTAIN=-1
MASKS=tuple(range(1,15,2))
REPLIES=(False,True,None)
FIXED=(3,5)
CHANNELS={"clean":(F(0),F(0)),"mild":(F(1,20),F(1,10)),"stress":(F(3,20),F(1,10))}
MODES=("zero","one","two","fixed","transfer")
POLICIES=("positive",*MODES,"ideal")


@dataclass(frozen=True)
class Node:
    value:F
    action:int=ABSTAIN
    mask:int=0
    children:tuple=()

    def describe(self):
        if self.mask:
            return [self.mask,*[child.describe() for child in self.children]]
        return self.action


def request_trigger(bits):
    check(len(bits)==4 and all(bit in (0,1) for bit in bits))
    return sum(bits)!=1


def reply(ch,goal_index,mask):
    """The simulated respondent is the only party consulting the intended request."""
    check(0<=goal_index<4 and mask in MASKS)
    err,refusal=CHANNELS[ch]
    yes=bool(mask & (1<<goal_index))
    correct=1-err-refusal
    return ((err,correct,refusal) if yes else (correct,err,refusal))


def utility(action,label):
    if action==ABSTAIN:
        return -F(1,10)
    if action==label:
        return F(1)
    return F(-int(action in env.WRITES))


def fit(rows,ch,horizon,fixed=False):
    """Counts indexed by intent, each with one terminal action per visible order status."""
    check(len(rows)==4 and 0<=horizon<=2 and (not fixed or horizon==2))
    labels=tuple(a for a,_ in rows)
    start=tuple(F(n) for _,n in rows)
    check(all(v>0 for v in start))
    options=(ABSTAIN,*sorted(set(labels)))

    @cache
    def solve(mass,left):
        total=sum(mass)
        if not total:
            return Node(F(0))
        best=None
        if not fixed or left==0:
            for a in options:
                value=sum(q*utility(a,y) for q,y in zip(mass,labels,strict=True))/total
                if best is None or value>best.value:
                    best=Node(value,a)
        if left:
            for mask in ((FIXED[2-left],) if fixed else MASKS):
                new=[tuple(q*reply(ch,j,mask)[k] for j,q in enumerate(mass))
                     for k in range(3)]
                children=tuple(solve(group,left-1) for group in new[:2])+(Node(-F(1,10)),)
                value=sum(sum(group)*leaf.value for group,leaf in zip(new,children,strict=True))/total-ASK
                if best is None or value>best.value:
                    best=Node(value,mask=mask,children=children)
        return best

    return solve(start,horizon)


def menu(rows,ch):
    return dict(zero=fit(rows,ch,0),one=fit(rows,ch,1),two=fit(rows,ch,2),
                fixed=fit(rows,ch,2,True),transfer=fit(rows,"clean",2))


def paths(policy,respond,authorized=False):
    """Walk all positive-mass user replies. A refusal always leads to final abstention."""
    check(type(authorized) is bool)

    def visit(node,mass,depth,refused):
        if not node.mask:
            check(not refused or node.action==ABSTAIN)
            yield mass,node.action,depth,refused
            return
        check(authorized and depth<2 and node.mask in MASKS and not refused)
        probs=respond(node.mask)
        check(len(probs)==3 and all(type(x) is F and x>=0 for x in probs) and sum(probs)==1)
        for bit,prob,child in zip(REPLIES,probs,node.children,strict=True):
            if prob:
                yield from visit(child,mass*prob,depth+1,bit is None)

    yield from visit(policy,F(1),0,False)


def choose(mode,bits,status,default,menus,authorized=False):
    """Caller gives a prior visibility pattern, status and frozen classifier answer."""
    check(mode in ("positive",*MODES) and type(authorized) is bool)
    if mode=="positive" or not request_trigger(bits):
        return Node(F(0),default)
    return menus[status][mode if authorized else "zero"]


def limits(rows):
    """Huffman merge cost and worst depth lower bound for exact noiseless answers."""
    counts={}
    for action,n in rows:
        counts[action]=counts.get(action,0)+n
    weights=sorted(counts.values())
    total=sum(weights)
    cost=0
    while len(weights)>1:
        merge=weights[0]+weights[1]
        cost+=merge
        weights=sorted(weights[2:]+[merge])
    return dict(classes=len(counts),depth=(len(counts)-1).bit_length(),mean=str(F(cost,total)))
