"""Exact decomposition of the option to decide *when* to buy more evidence."""
from fractions import Fraction
import json
from math import log
import numpy as np
from certificate import DENOMINATOR,oracle,P,SENSOR,terminal
from fusion import ROOT,GRAPH,choose,attempt,Solver,IDX


def after_one(solver):
    """Commit to a review epoch after seeing only the first attempt outcome."""
    def continuation(state):
        plans = [solver.pure[state],solver.pre(state,epoch=1),solver.pre(state,epoch=2)]
        return choose([(p.value,("follow",p)) for p in plans])
    stop = solver.pure[ROOT]
    options = [(stop.value,("follow",stop))]
    for m,p,y,z in GRAPH[ROOT]:
        options.append(attempt(m,p,continuation(y),continuation(z)))
    return choose(options)


def split_cost(x,c,y):
    return max(140,350+221*(c!=y)-sum(a*b for a,b in zip(x,(28,2,47,37))))


def decompose(prior,sensor,cost):
    """Retain unnormalized event numerators at each branch for exact minimization."""
    best = [DENOMINATOR]*3
    witness = [None]*3
    actions = []
    for c in (0,1):
        opts = {}
        free = []
        for label,epoch in [("never",0),("first",1),("second",2),("dynamic",None)]:
            table = {}
            result = oracle(epoch,initial=c,prior=prior,sensor=sensor,cost=cost,first_branches=table)
            opts[label] = table
            free.append(result["numerator"])
        # Include immediate commit. The first action and its branch-independent
        # schedule must both be chosen before its outcome for the first class.
        stop = sum(prior[y]*cost((0,)*4,c,y) for y in (0,1))*100**5
        values = [[stop]*3]
        for m in range(4):
            event = {key:table[m] for key,table in opts.items()}
            fixed = [event[key] for key in ("never","first","second")]
            no_feedback = min(map(sum,fixed))
            first_only = sum(map(min,zip(*fixed)))
            both = sum(event["dynamic"])
            if not no_feedback>=first_only>=both:
                raise ArithmeticError("policy inclusion")
            values.append([no_feedback,first_only,both])
            actions.append(dict(initial=c,arm=m,numerators=event))
        by_class = [min(v) for v in zip(*values)]
        if by_class[0]!=min(free[:3]) or by_class[-1]!=free[-1]:
            raise ArithmeticError("tree consistency")
        moment = np.array([[[cost(x,a,y) for y in (0,1)] for a in (0,1)] for x in IDX])/1000
        solver = Solver(np.array(prior)[None]/100,np.array(sensor)/100,moment,[0,1],[False],code=[c])
        plans = solver.policies()
        for j,plan in enumerate((plans["precommit"],after_one(solver),plans["adaptive"])):
            if abs(plan.value[0]-by_class[j]/DENOMINATOR)>1e-13:
                raise ArithmeticError("projection mismatch")
            if by_class[j]<best[j]:
                best[j] = by_class[j]
                witness[j] = [c,next(m-1 for m,v in enumerate(values) if v[j]==best[j])]
    return dict(denominator=DENOMINATOR,numerators=best,
                moments=[str(Fraction(q,DENOMINATOR)) for q in best],
                ce=[-.5*log(q/DENOMINATOR) for q in best],draft_arm=witness,actions=actions)


def report():
    return dict(single=decompose(P,SENSOR,terminal),
                two=decompose((67,33),((92,8),(8,92)),split_cost))


if __name__=="__main__":
    print(json.dumps(report(),separators=(",",":")))
