"""Exact two-stage qualification by integer probability slots and all hinge thresholds."""
from fractions import Fraction as F
from itertools import product

from .changes1115 import need


def utility(r,eta):
    return r-5*max(0,-r-eta)


def support(rows,calls,eta):
    return sum(utility(x,eta) for x in rows)/F(len(rows))-F(calls,100)-eta/4


def exact(rows,calls):
    n = len(rows)
    need(n%20==0)
    worst = sorted(rows)[:n//20]
    return sum(rows)/F(n)+sum(worst)/F(4*len(worst))-F(calls,100)


def certain(x):
    return (F(x),)*40


def pairs(first,children):
    # Every root action except index 1 is terminal. Continuing chooses a uniform child.
    policies = list(product(range(len(first)),*(range(len(c)) for c in children)))
    def path(policy):
        root,*actions = policy
        if root!=1:
            return first[root],1
        return sum((group[i] for group,i in zip(children,actions,strict=True)),()),2
    def differences(old,new,eta):
        def at_root(i):
            rows,calls = path((i,*old[1:]))
            return support(rows,calls,eta)
        adv = [at_root(new[0])-at_root(old[0])]
        if new[0]==1:
            for i,c in enumerate(children,1):
                adv.append((support(c[new[i]],1,eta)-support(c[old[i]],1,eta))/len(children))
        return adv
    safe = strict = any_gain = certified = other = regressions = 0
    for old,new in product(policies,repeat=2):
        y,k = path(old)
        z,m = path(new)
        threshold = min(-v for v in set(y) if support(y,k,-v)==exact(y,k))
        gain = exact(z,m)-exact(y,k)
        a = differences(old,new,threshold)
        need(sum(a)==support(z,m,threshold)-exact(y,k)<=gain)
        # Difference at a different threshold must pay the baseline support gap.
        certs = []
        for eta in {-v for v in y+z}:
            gap = exact(y,k)-support(y,k,eta)
            need(gap>=0)
            value = sum(differences(old,new,eta))-gap
            need(value==support(z,m,eta)-exact(y,k))
            certs.append(value)
        need(max(certs)==gain)
        safe += min(a)>=0
        strict += min(a)>=0 and sum(a)>0
        certified += sum(a)>0
        any_gain += gain>0
        other += sum(a)<=0<gain
        regressions += gain<0
    return (dict(policy_pairs=len(policies)**2,safe_pairs=safe,strict_safe_pairs=strict),
            dict(positive=any_gain,fixed_threshold_positive=certified,additional=other,
                 declines=regressions))


def verify(doc):
    first = pairs((certain(0),None,certain(F(1,4))),
                  [(certain(1),certain(-1),certain(0))])
    second = pairs(((F(1),)*38+(F(-2),)*2,None),[
        ((F(),)*20,(F(1),)*15+(F(-1),)*5),((F(-1,2),)*20,(F(1,2),)*20)])
    need(doc["exhaustive"]==[first[0],second[0]])
    old = doc["old_occupancy_counterexample"]
    new = doc["per_world_eta_counterexample"]
    need(F(old["before"]["J"]["exact"])==exact(certain(0),1))
    need(F(old["after"]["J"]["exact"])==exact(certain(-1),2))
    need(F(old["advantages"]["0"]["exact"])==F(99,100))
    need(F(old["advantages"]["1"]["exact"])==utility(-1,F())-utility(1,F()))
    rows = (F(-3),F(0))+(F(1),)*38
    changed = (F(-2),)*2+(F(1),)*38
    need(exact(rows,1)==F(new["pooled_before"]["J"]["exact"])==F(49,100))
    need(exact(changed,1)==F(new["pooled_after"]["J"]["exact"])==F(17,50))
    paid = doc["fee_alias"]["rows"]
    for row in paid:
        fee = F(row["fee"]["exact"])
        gain = (4*utility(1-fee,F(1,2))+utility(-1-fee,F(1,2)))/5-utility(-fee,F(1,2))-F(1,100)
        need(gain==F(row["continue_advantage"]["exact"]))
    ties = [q for q in product(range(-1,3),repeat=4) if q[0]<q[1] and q[2]<=q[1]]
    need(all(q.index(max(q)) in (1,3) for q in ties))
    need(len(ties)==doc["safe_envelope_ties"]["qualified_score_vectors"])
    return dict(original=doc["exhaustive"],additional=[first[1],second[1]],ties=len(ties))
