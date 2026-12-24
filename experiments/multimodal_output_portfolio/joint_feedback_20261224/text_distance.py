"""Exact finite posterior over byte Levenshtein distances for a damaged string."""
from collections import Counter
from math import exp, fsum
from saved import check


def prior(corpus):
    hist = Counter(b"".join(corpus))
    return {c:hist[c]+1 for c in sorted(set(hist)|set(b" abcdefghijklmnopqrstuvwxyz"))}


def posterior(guess,draft,weights):
    check(all(type(c) is int and 0<=c<=255 and type(n) is int and n>0
              for c,n in weights.items()) and weights,"alphabet")
    # Any symbol absent in the predicted sequence induces the same DP transition.
    groups = Counter()
    for b,n in weights.items():
        groups[b if b in guess else -1] += n
    states = {tuple(range(len(guess)+1)):1}
    for d in draft:
        nxt = Counter()
        kernel = groups.items() if d==95 else [(d,1)]
        for old,w in states.items():
            for c,n in kernel:
                row = [old[0]+1]
                for j,a in enumerate(guess):
                    row.append(min(old[j+1]+1,row[j]+1,old[j]+(a!=c)))
                nxt[tuple(row)] += w*n
        states = nxt
    result = Counter()
    for state,n in states.items():
        result[state[-1]] += n
    check(sum(result.values())==sum(weights.values())**draft.count(95),"completion mass")
    return result


def moment(guess,draft,weights,other):
    count = posterior(guess,draft,weights)
    scale = max(1,len(guess),len(draft))
    def cost(dist):
        q = [1-dist/scale,*other]
        return exp(-fsum(q)/8-min(q)/2)
    return fsum(n/sum(count.values())*cost(d) for d,n in count.items())
