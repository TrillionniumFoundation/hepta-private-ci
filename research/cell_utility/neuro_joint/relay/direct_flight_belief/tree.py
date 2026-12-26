"""Finite weighted information partitions. No status on a skip."""
from dataclasses import dataclass,field
from fractions import Fraction as F
from itertools import product
from ..direct_flight.simulator import check
from ..direct_flight_availability.agent import weight

UNIT = 1280
INDEPENDENT = tuple("p"+str(j) for j in range(5))
LAWS = (*INDEPENDENT,"persistent","spread","load")
RULES = ("blind","myopic","best","gross")
FIELDS = ("gain","asks","successes","failures","saved","replies","ack","extra","writes_fee",
          "missing_prefix","missing_feedback","learned","probes","neutral","brier","constant",
          "counter","slots","changed","negative","entries","positive_entries")
COL = {name:i for i,name in enumerate(FIELDS)}


def marginal(law):
    return F(int(law[1]),4) if law in INDEPENDENT else F(1,2)


def mass(rows,status,law):
    if law in INDEPENDENT:
        return 5*weight(status,int(law[1]))
    if law=="spread":
        return sum(weight(status,i) for i in range(5))
    check(law in ("load","persistent"),"law")
    base = tuple(int(law=="load" and x[3]>=12) for x in rows)
    return (UNIT//2)*(int(status==base)+int(status==tuple(1-b for b in base)))


def worlds(deployments,law):
    check(law in LAWS,"distribution")
    for rows in deployments:
        check(len(rows)<=4,"horizon")
        total = [0]*(len(rows)+1)
        for status in product((0,1),repeat=len(rows)):
            m = mass(rows,status,law)
            total[0] += m
            for j,z in enumerate(status):
                total[j+1] += z*m
            if m:
                yield rows,status,m
        check(total==[UNIT]+[UNIT*marginal(law)]*len(rows),"marginals")


def visible(row,clock):
    return tuple(row[:3] if clock else row[1:3])


def token(rule,ask,z=0,saving=0):
    if not ask or rule=="blind":
        return None
    if rule=="gross":
        return z,z*saving
    return z


def expense(reply,rule):
    return reply+1+8+2*(rule=="gross")


@dataclass
class Policy:
    clock:bool
    rule:str
    decisions:dict = field(default_factory=dict)
    prefixes:set = field(default_factory=set)

    def decide(self,prefix,history):
        return self.decisions.get((prefix,history),(False,F(1,2),0,0))


def fit(deployments,law,rule,clock):
    """Weighted sums. Ended deployments contribute zero continuation."""
    check(rule in RULES,"rule")
    model = Policy(clock,rule)

    def node(group,prefix=(),history=()):
        branches = {}
        j = len(prefix)
        for rows,bits,m in group:
            if j<len(rows):
                obs = visible(rows[j],clock)
                branches.setdefault(obs,[]).append((rows,bits,m))
        value = 0
        for obs,items in branches.items():
            path = prefix+(obs,)
            model.prefixes.add(path)
            mass_here = sum(m for _,_,m in items)
            success = sum(m*b[j] for _,b,m in items)
            immediate = sum(m*(b[j]*r[j][3]-expense(r[j][2],rule)) for r,b,m in items)
            decline = node(items,path,history+(None,))
            after = decline
            if rule!="blind":
                partition = {}
                for r,b,m in items:
                    seen = token(rule,True,b[j],r[j][3])
                    partition.setdefault(seen,[]).append((r,b,m))
                after = sum(node(part,path,history+(seen,)) for seen,part in partition.items())
            if rule in ("best","gross"):
                check(after>=decline,"optional information")
            if law in INDEPENDENT and rule!="gross":
                check(after==decline,"iid status independent")
            ask = immediate+(after-decline if rule in ("best","gross") else 0)>0
            entry = (ask,F(success,mass_here),immediate,after-decline)
            check((path,history) not in model.decisions,"unique history")
            model.decisions[path,history] = entry
            value += immediate+after if ask else decline
        return value

    return model,node(worlds(deployments,law))


def trace(model,baseline,rows,bits,truth):
    """Only the observable history enters the decision lookup."""
    path = history = ()
    total = [0]*len(FIELDS)
    labels = []
    known = marginal(truth)
    for j,row in enumerate(rows):
        path += (visible(row,model.clock),)
        key = path,history
        ask,p,immediate,later = model.decide(path,history)
        frozen = baseline.decide(path,(None,)*j)[0]
        if path not in model.prefixes:
            total[9] += 1
        elif key not in model.decisions:
            total[10] += 1
        total[11] += total[1]>0
        total[12] += ask and immediate<0
        total[13] += ask and immediate==0
        prior = F(1+total[2],2+total[1])
        total[17] += 1
        total[18] += ask!=frozen
        labels.append((p,prior))
        if not ask:
            history += (None,)
            continue
        z = bits[j]
        history += (token(model.rule,ask,z,row[3]),)
        g = z*row[3]
        net = g-expense(row[2],model.rule)
        total[0] += net
        total[1] += 1
        total[2] += z
        total[3] += 1-z
        total[4] += g
        total[5] += row[2]
        total[6] += 1
        total[7] += 2*(model.rule=="gross")
        total[8] += 8
        total[19] += net<0
    # Deliberately score the hidden labels only after the final decision.
    for (estimate,posterior),z in zip(labels,bits,strict=True):
        total[14] += (estimate-z)**2
        total[15] += (known-z)**2
        total[16] += (posterior-z)**2
    check(total[0]==total[4]-sum(total[5:9]),"account")
    return total


def assess(train,test,law,truth,clock,fitted=False):
    models = {}
    result = {}
    sample = list(worlds(test,truth))
    for rule in RULES:
        model,objective = fit(train,law,rule,clock)
        models[rule] = model
        agg = [0]*len(FIELDS)
        for rows,bits,m in sample:
            trial = trace(model,models["blind"],rows,bits,truth)
            for k,v in enumerate(trial):
                agg[k] += m*v
        agg[20] = len(model.decisions)*UNIT
        agg[21] = sum(e[0] for e in model.decisions.values())*UNIT
        if fitted:
            check(law==truth and agg[0]==objective,"fitted exact rollout")
        result[rule] = agg
    if fitted:
        best = result["best"][0]
        check(best>=max(result[r][0] for r in ("blind","myopic")),"optimal")
        if truth in INDEPENDENT:
            check(best==result["blind"][0]==result["myopic"][0],"known status")
    max_gain = double = dual_asks = 0
    for rows,bits,m in sample:
        for row,z in zip(rows,bits,strict=True):
            check(row[1] in (3,6),"recorded widths")
            gain = z*row[3]-expense(row[2],"blind")
            max_gain += m*max(0,gain)
            if row[1]==6:
                double += m*gain
                dual_asks += m
    if fitted:
        check(result["best"][0]>=max(0,double),"constant controls")
    check(max_gain>=max(x[0] for x in result.values()),"clairvoyant")
    result["controls"] = [max_gain,double,dual_asks]
    return result
