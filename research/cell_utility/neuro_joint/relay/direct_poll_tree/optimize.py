"""Observation-constrained stopping on finite worlds, with payments on every terminal."""
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check


LIMITS = (0,100,500,1000,None)


class Node:
    __slots__ = ("op","outcomes","children","decision","weight","bill","largest","n")

    def __init__(self,op,options):
        self.op = op
        self.outcomes = tuple((v,j) for v,b,r,j in options)
        self.children = {}
        self.decision = None
        self.weight = self.bill = self.largest = self.n = 0

    def record(self,op,options,w):
        check(self.op==op and self.outcomes==tuple((v,j) for v,b,r,j in options),"public context")
        # Stop and last-assignment options at this node drain the same queue.
        q = options[0][1]+options[0][2]
        check(all(b+r==q for v,b,r,j in options),"terminal bill")
        self.weight += w
        self.bill += w*q
        self.largest = max(self.largest,q)
        self.n += 1


def build(worlds):
    start = None
    nodes = []
    branching = 0
    for weight,tape in worlds:
        check(weight>=0 and tape and tape[-1][2] is None,"complete tape")
        prev,edge = None,None
        for op,options,obs in tape:
            here = start if prev is None else prev.children.get(edge)
            if here is None:
                here = Node(op,options)
                nodes.append(here)
                if prev is not None:
                    prev.children[edge] = here
                    branching += int(len(prev.children)==2)
                else:
                    start = here
            here.record(op,options,weight)
            prev,edge = here,obs
    for node in nodes:
        if node.children:
            check(sum(v.n for v in node.children.values())==node.n,"no unobserved termination")
            if node.op[0]=="assign":
                check(len(node.children)==1,"deterministic assignment")
    check(start.weight>0,"measure")
    return start,nodes,branching


def solve(start,nodes,price,loss):
    # Ties favor stopping now, then committing one last assignment, then continuing.
    score = {}
    for node in reversed(nodes):
        optimum = decision = None
        for k,(v,j) in enumerate(node.outcomes):
            if loss is not None and v-price*node.largest < -loss:
                continue
            gain = node.weight*v-price*node.bill
            if optimum is None or gain>optimum:
                optimum,decision = gain,k
        if node.children and all(score[v] is not None for v in node.children.values()):
            total = sum(score[v] for v in node.children.values())
            if optimum is None or total>optimum:
                optimum,decision = total,-1
        node.decision = decision
        score[node] = optimum
    check(score[start] is not None,"immediate no-feedback policy")
    return score[start]


def evaluate(start,worlds,price,loss,expected):
    # Follow the witness on each original transcript and reprice stops separately.
    records = []
    active = set()
    for weight,tape in worlds:
        node = start
        for op,choices,obs in tape:
            active.add(node)
            check(node.op==op and node.decision is not None,"defined witness")
            if node.decision==-1:
                node = node.children[obs]
                continue
            value,wire,rounds,end = choices[node.decision]
            gain = value-price*(wire+rounds)
            check(loss is None or gain>=-loss,"individual loss")
            records.append((weight,gain,wire,rounds,end))
            break
    check(len(records)==len(worlds) and sum(r[0]*r[1] for r in records)==expected,"witness")
    return dict(mean=F(expected,start.weight),least=min(r[1] for r in records),
                best=max(r[1] for r in records),served=sum(r[0] for r in records if r[4]),
                biggest_wire=max(r[2] for r in records),biggest_rounds=max(r[3] for r in records),
                win=sum(r[0] for r in records if r[1]>0),loss=sum(r[0] for r in records if r[1]<0),
                nodes=len(active),branching=sum(node.decision==-1 and len(node.children)>1 for node in active),
                witness=root(records))
