"""Causal query policies and a hindsight bound on a finite fixed history panel."""
from bisect import insort
from collections import defaultdict
from fractions import Fraction as F


def need(valid):
    if not valid:
        raise ValueError("invalid action observation")


def oracle(trials,maximum,free):
    # Entries are (feature bytes, demonstrated action, greedy local action, margin).
    policy = {}

    def solve(ids,depth,key):
        groups = defaultdict(lambda:defaultdict(list))
        terminal = 0
        for i in ids:
            if depth==len(trials[i]):
                terminal += 1
            else:
                x,y,p,_ = trials[i][depth]
                groups[x][y].append(i)
        total = [(terminal,0) for _ in range(maximum+1)]
        for x,by_label in groups.items():
            state = key+(x,)
            node = {y:solve(child,depth+1,state+(y,)) for y,child in by_label.items()}
            local = {trials[i][depth][2] for child in by_label.values() for i in child}
            need(len(local)==1 and state not in policy)
            baseline = local.pop()
            actions = tuple(node) if free else (baseline,)
            size = sum(map(len,by_label.values()))
            policy[state] = []
            for b in range(maximum+1):
                # Maximize completions, then minimize paid visits on still compatible paths.
                opt = max((*(node[a][b] if a in node else (0,0)),-a) for a in actions)
                if b:
                    query = (sum(t[b-1][0] for t in node.values()),
                             sum(t[b-1][1] for t in node.values())-size,1)
                    if query[:2] > opt[:2]:
                        opt = query
                policy[state].append(-opt[2])
                total[b] = total[b][0]+opt[0],total[b][1]+opt[1]
        return total

    summary = solve(range(len(trials)),0,())
    rows = []
    for budget,(hits,negative) in enumerate(summary):
        paid = matched = 0
        for trial in trials:
            key = ()
            b = budget
            for x,y,_,_ in trial:
                key += (x,)
                p = policy[key][b]
                if p==-1:
                    need(b>0)
                    b -= 1
                    paid += 1
                elif p!=y:
                    break
                key += (y,)
            else:
                matched += 1
        need((matched,-paid)==(hits,negative))
        rows.append([matched,paid])
    return rows


def select(trials,budget):
    errors = [{j for j,(_,y,p,_) in enumerate(row) if y!=p} for row in trials]
    eligible = defaultdict(list)
    for i,row in enumerate(trials):
        for j,(_,_,_,gap) in enumerate(row):
            need(gap>=0 and type(gap) is int)
            eligible[gap].append((i,j))
    chosen = [[] for row in trials]
    matched = sum(not e for e in errors)
    bills = 0
    best = (matched,0,1)
    for gap in sorted(eligible):
        for i,j in eligible[gap]:
            selected = chosen[i]
            bills -= len(selected)
            matched -= errors[i].issubset(selected)
            insort(selected,j)
            del selected[budget:]
            bills += len(selected)
            matched += errors[i].issubset(selected)
        best = max(best,(matched,-bills,-gap))
    return -best[2]


def simulate(trials,strategy,budget,threshold=-1):
    matched = bills = prefix = late = missing = 0
    first = []
    for row in trials:
        left = budget
        good = True
        run = 0
        for j,(_,y,p,margin) in enumerate(row):
            wants = {"early":True,"after":j>0,"gap":margin<=threshold,"none":False}[strategy]
            if wants and left:
                late += int(not good)
                bills += 1
                left -= 1
                p = y
            if y!=p:
                good = False
                missing += 1
            run += int(good)
        matched += int(good)
        first.append(run)
        prefix += F(run,len(row))
    return dict(matched=matched,paid=bills,after_miss=late,misses=missing,
                prefix=str(prefix/len(trials))),first
