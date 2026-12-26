"""Exact deterministic policies up to three binary questions, plus independent path auditing."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache

from ..student_dialogue import control as c

CHANNELS=("independent","persistent","markov")
LIMIT=F(1,50)
FIRST=(F(17,20),F(1,20),F(1,10))
AFTER={False:(F(15,17),F(3,170),F(1,10)),True:(F(3,10),F(3,5),F(1,10))}
REFUSE=-1


@dataclass(frozen=True)
class Node:
    action:int=REFUSE
    mask:int=0
    children:tuple=()

    def code(self):
        if not self.mask:
            return self.action
        return [self.mask,*[child.code() for child in self.children]]


def question(mask,left,right):
    c.check(mask in c.MASKS)
    return Node(mask=mask,children=(left,right))


def wrong(mask,answer,goal):
    return int(bool(mask&(1<<goal))!=bool(answer))


def allowed(goal_labels,proposal,miss,depth,mode):
    if mode=="open" or proposal not in c.env.WRITES:
        return True
    other=[n for y,n in zip(goal_labels,miss,strict=True) if y!=proposal]
    if mode=="independent":
        return all(n>=2 for n in other)
    c.check(mode=="joint")
    return depth==3 and all(n==2 for n in other)


def reward(action,truth):
    return int(10*c.utility(action,truth))


def optimize(labels,prior,depth,mode):
    """Returned integer score is scaled by 10 times 20**remaining_depth."""
    c.check(len(labels)==len(prior)==4 and min(prior)>0 and 0<=depth<=3)
    c.check(mode in ("open","independent","joint"))
    choices=(REFUSE,*sorted(set(labels)))

    @cache
    def solve(remaining,miss):
        seen=depth-remaining
        weight=[p*17**(seen-e) for p,e in zip(prior,miss,strict=True)]
        total=sum(weight)
        best=None
        winner=None
        for a in choices:
            if allowed(labels,a,miss,seen,mode):
                value=sum(n*reward(a,y) for n,y in zip(weight,labels,strict=True))*20**remaining
                if best is None or value>best:
                    best,winner=value,Node(a)
        if remaining:
            for mask in c.MASKS:
                # Cost of one question plus an immediate 2/20 chance of refusal.
                amount=-total*(20**remaining+2*20**(remaining-1))
                children=[]
                for answer in (0,1):
                    next_miss=tuple(e+wrong(mask,answer,i) for i,e in enumerate(miss))
                    value,child=solve(remaining-1,next_miss)
                    amount+=value
                    children.append(child)
                if amount>best:
                    best,winner=amount,question(mask,*children)
        return best,winner

    numerator,node=solve(depth,(0,)*4)
    return node,F(numerator,10*20**depth*sum(prior))


def fixed(labels):
    """Two-bit decoding and an extra singleton question only before a write."""
    def decode(a,b):
        index=next(i for i in range(4) if not wrong(3,a,i) and not wrong(5,b,i))
        action=labels[index]
        if action not in c.env.WRITES:
            return Node(action)
        mask=15^(1<<index)  # all writable intentions have index greater than zero
        return question(mask,Node(action),Node())
    return question(3,*[question(5,decode(a,0),decode(a,1)) for a in (0,1)])


def probabilities(ch,previous):
    if previous is None or ch=="independent":
        return FIRST
    if ch=="persistent":
        return F(not previous),F(previous),F(0)
    c.check(ch=="markov")
    return AFTER[previous]


def paths(tree,goal,ch):
    """Respondent, separate from policy, expands all positive-mass answers."""
    c.check(ch in CHANNELS and 0<=goal<4)

    def visit(node,depth,last,mass):
        if not node.mask:
            yield mass,node.action,depth,False
            return
        c.check(depth<3)
        truth=int(bool(node.mask&(1<<goal)))
        correct,incorrect,refuse=probabilities(ch,last)
        c.check(correct+incorrect+refuse==1)
        if refuse:
            yield mass*refuse,REFUSE,depth+1,True
        if correct:
            yield from visit(node.children[truth],depth+1,False,mass*correct)
        if incorrect:
            yield from visit(node.children[1-truth],depth+1,True,mass*incorrect)

    yield from visit(tree,0,None,F(1))


def audit(tree,goal,truth,ch):
    terms=list(paths(tree,goal,ch))
    c.check(sum(m for m,*_ in terms)==1)
    success=sum((m for m,a,_,_ in terms if a==truth),F(0))
    risk=sum((m for m,a,_,_ in terms if a in c.env.WRITES and a!=truth),F(0))
    questions=sum(m*q for m,_,q,_ in terms)
    abstention=sum((m for m,a,_,_ in terms if a==REFUSE),F(0))
    return dict(success=success,risk=risk,questions=questions,abstention=abstention,
                net=success-risk-(questions+abstention)/10)
