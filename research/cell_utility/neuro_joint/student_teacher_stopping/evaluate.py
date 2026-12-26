"""Finite-window effects on frozen records, including the price of the peer packet."""
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
import json

from . import train as tr

p,t,x,m,check = tr.p,tr.t,tr.x,tr.m,tr.check
old = m.old
FLAT,DYNAMIC = p.FORMS
FAST = "previous_fast_half"
BASELINE = "fixed_244"
MAIN = "dynamic_first_244"
SHARE = "dynamic_after_fast"
SOLO = "dynamic_after_local"
ANCHOR = "dynamic_after_244"
SENDS = 2*(m.P-1)


def price(name):
    return SENDS if name==FAST or name.endswith("_after_fast") else 0


def metrics(stops,gains,selected):
    data,vector = p.prior.effects(stops,gains)
    data["through_128"] = sum(0<v<=128 for v in stops)
    data["terminal"] = sum(v==m.N for v in stops)
    data["at_risk"] = sum(g<=0 for g in gains)
    data["opportunities"] = sum(m.N-v for v in stops if v)
    data["min_score"] = str(min(vector))
    if selected:
        data["arms"] = [sum(s["arms"].count(i) for s in selected) for i in range(m.K)]
        data["ambiguous"] = sum(s["ambiguous"] for s in selected)
        check(sum(data["arms"])==len(stops) and data["terminal"]==0)
    return data,vector


def group(trial,name,locked,source,old_post,score):
    check(len(locked)==len(source)==len(old_post)==t.PANELS)
    base,gains,fees = [],[],Counter()
    for index,session in enumerate(source):
        profiles,order = t.setup(trial,name,index)
        check(session["binding"]==t.digest(profiles,order))
        fees.update(session["cost"])
        for pair in profiles:
            row = score(*pair)
            check(row[28]-row[0]==old.gain(*pair))
            gains.append(row[28]-row[0])
            base.append(row[0])
    fees["points"] = 100*fees["correct"]-2*fees["reads"]-fees["joint"]-fees["color"]
    data,values = {},{}
    for policy in m.r.FIXED+(FAST,)+p.METHODS:
        if policy==FAST:
            records = [panel["variants"]["fast"]["half"] for panel in old_post]
        elif policy in m.r.FIXED:
            records = [panel["selected"]["records"][policy] for panel in source]
        else:
            records = [panel[policy] for panel in locked]
        stops = [v for row in records for v in row["first"]]
        data[policy],values[policy] = metrics(stops,gains,records if policy in p.METHODS else None)
        data[policy]["bytes_per_device"] = price(policy)
    def best(names):
        return max(names,key=lambda method:Q(data[method]["within"]))
    def compare(a,b):
        return old.comparison(values[a],values[b],price(a)-price(b))
    strongest = best(m.r.FIXED)
    continued = {shape:best([f"{shape}_{fixed}" for fixed in p.FIXED]) for shape in p.FORMS}
    pairs = {}
    for method in (MAIN,SHARE,SOLO,ANCHOR):
        pairs[method] = {other:compare(method,other) for other in dict.fromkeys(
            (BASELINE,strongest,"flat_first_244",MAIN,SHARE,SOLO,ANCHOR,FAST,*continued.values())) if other!=method}
    for method in p.METHODS:
        data[method]["vs_previous_best"] = compare(method,strongest)
    return dict(teacher_cost=fees,base_mean=str(old.mean(base)),events=m.N*len(gains),additional_calls=0,
                data=data,pairs=pairs,previous_best=strongest,best_fixed=continued,users=len(gains))


def run():
    raw=(tr.HERE/"selection.json").read_bytes()
    selected=json.loads(raw)
    check(tr.identity()==selected["files"])
    trial,structure,archive = tr.sources()
    population=x.b.o.law.Population()
    @lru_cache(maxsize=None)
    def score(rate,size):
        return population.table(rate,size,Q(0))
    reports = {name:group(trial,name,selected["panels"][name],archive["panels"][name],
                          structure["panels"][name],score) for name in t.CONDITIONS}
    check(raw==(tr.HERE/"selection.json").read_bytes() and tr.identity()==selected["files"])
    pairs = reports[t.HIDDEN]["pairs"]
    return dict(selection=x.digest(raw),classes=reports,main=Q(pairs[MAIN][BASELINE]["delta"])>0,
                peer=Q(pairs[SHARE][SOLO]["delta"])>0,logical_sends=len(reports)*t.PANELS*m.P*(m.P-1))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
