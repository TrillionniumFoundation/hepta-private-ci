"""Materialize and execute the affine lower policy on exact small examples.

Actions and memory edges are generated without access to the next event.
Replay uses raw fractions at the leaves and the rounded, observed reward only
when addressing the policy memory.
"""
import json
from functools import lru_cache
from math import floor, ceil
from tree import HERE, Q, G, UNIT, example, clip, fold, tree
from witness import compiler, convert, run


def down(x, units=UNIT):
    return Q(floor(x*units), units)


def bracket(x, n):
    a = (x+4)*n/8
    return [Q(8*i,n)-4 for i in range(floor(a),ceil(a)+1)]


def affine(a,d,u,v,y):
    p,q = max(a,u), min(d,v)
    return a if y<=p else a+(y-p)*(q-a)/(v-p)


def make_policy(spec,T,n,w,eps):
    def worst(branch):
        return (1-eps)*sum(branch)/len(branch)+eps*min(branch)

    @lru_cache(None)
    def solve(t,s,b,lo,hi):
        winner = (clip(Q(0),lo,hi), None, {})
        if t==T or lo==hi or hi<=0:
            return winner
        for action in ((0,1,2) if s and b else (0,)):
            nb = 2 if t%4==3 else b-int(action!=0)
            values = []
            memory = {}
            for event in spec[(t%4)*9+s]:
                ns = event[0]
                r = down(clip(event[action],-8,8)) if action else Q(0)
                a,d = clip((lo-r)/G),clip((hi-r)/G)
                # Stopping is itself a feasible continuation at every event.
                witness = clip(Q(0),a,d)
                move = None
                if a<d and d>0:
                    for u in bracket(a,n):
                        for v in bracket(d,w):
                            if u>v:
                                continue
                            y = solve(t+1,ns,nb,u,v)[0]
                            safe = down(affine(a,d,u,v,y),15*UNIT)
                            if safe>witness:
                                witness,move = safe,(u,v)
                val = clip(r,lo,hi)+G*(witness-clip(Q(0),a,d))
                assert val*16*UNIT==int(val*16*UNIT)
                values.append(val)
                # Observationally indistinguishable events must choose the same memory.
                token = (ns,r)
                assert token not in memory or memory[token]==move
                memory[token]=move
            y = down(worst(values))
            if y>winner[0]:
                winner=(y,action,memory)
        return winner

    def realize(t,s,b,interval,path):
        if t==T or interval is None:
            return fold(path)
        _,a,memory = solve(t,s,b,*interval)
        if a is None:
            return fold(path)
        assert a==0 or (b>0 and s!=0)
        next_b = 2 if (t+1)%4==0 else b-(a!=0)
        branches=[]
        for event in spec[(t%4)*9+s]:
            ns=event[0]
            raw=event[a] if a else Q(0)
            token=(ns,down(clip(raw,-8,8)))
            after=memory[token]
            branches.append(realize(t+1,ns,next_b,after,path+(raw,)))
        # Enumerate contamination vertices after the action without grid evaluation.
        return min(sum((Q(1,len(branches))*(1-eps)+eps*(i==j))*y
                       for j,y in enumerate(branches)) for i in range(len(branches)))

    return solve, realize


def main():
    trials = []
    n,w = 8,4
    solver = compiler(True,right=w)
    for name,T in (("branch",5), ("saturated",4), ("reset",8), ("opposed",1), ("ties",3)):
        spec = example(name)
        for e in (0,14537,500000,1000000):
            eps = Q(e,1000000)
            result = run(solver,convert(spec),e,n,T)
            solve,realize = make_policy(spec,T,n,w,eps)
            count = positive = 0
            slack=gap=Q(0)
            for t in range(T):
                for s in range(3):
                    for b in range(3):
                        interval = (Q(-4),Q(4))
                        lower, action, _ = solve(t,s,b,*interval)
                        assert int(result[t,s,b].max()) == lower*UNIT
                        actual = realize(t,s,b,interval,())
                        best = max(tree(spec,T,eps,t,s,b,interval))
                        assert lower<=actual<=best
                        slack=max(slack,actual-lower)
                        gap=max(gap,best-actual)
                        positive += int(actual>0)
                        count += 1
            trials.append(dict(name=name,T=T,eps=e,nodes=count,positive=positive,
                               max_slack=float(slack),max_regret=float(gap)))
    result=dict(n=n,w=w,denominator=1000000,nodes=sum(t["nodes"] for t in trials),trials=trials)
    print(result["nodes"])
    (HERE/"construct.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
