"""Total order only after a common baseline test. The score is for one fitted world."""
from collections import Counter
from fractions import Fraction as F
from functools import reduce
from ..dominance.score import preferred
from ..reproduce import require


def choose(base,options,pmf,summary):
    # Baseline prefiltering is already applied. Retain the actual tree as a tie-break.
    members = set(options)|{base}
    scores = {x:summary.metrics(pmf[x]["payoff"],pmf[x]["calls"],F(1))["J"] for x in members}
    for x in members-{base}:
        require(preferred(pmf[base],pmf[x]) and scores[x]>scores[base],"unqualified option")
    def better(a,b):
        return min((a,b),key=lambda z:(-scores[z],z))
    answer = reduce(better,options,base)
    layer = [base,*options]
    while len(layer)>1:
        layer = [better(layer[j],layer[j+1]) if j+1<len(layer) else layer[j] for j in range(0,len(layer),2)]
    require(answer==layer[0]==reduce(better,reversed(options),base)==better(answer,answer),"reduction")
    feasible = members-{base}
    strict = all(preferred(pmf[x],pmf[answer]) for x in feasible-{answer})
    return answer,Counter(changed=int(answer!=base),distinct=len(feasible),multiple=int(len(feasible)>1),
                          greatest=int(bool(feasible) and strict),incomparable=int(bool(feasible) and not strict))
