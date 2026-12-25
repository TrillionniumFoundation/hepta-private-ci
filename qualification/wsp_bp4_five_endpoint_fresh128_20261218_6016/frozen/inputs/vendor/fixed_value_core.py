"""Exact evaluator on each newly generated but predeclared task/law DAG.

The caller constructs the original task once, freezes complete states/edges,
then validates all actions before any fixed-policy value recurrence.
"""
from fractions import Fraction as F
import math

TERMINAL=(0,4,5)

def need(ok,message):
    if not ok:raise ValueError(message)

def stored_word(x):
    need(type(x) in (int,float) and math.isfinite(x),"finite stored numeric word")
    f=float(x)
    need(type(x) is not int or int(f)==x,"exact integer conversion")
    return F(f)

def prepare_law(raw,states,masks,counter):
    need(type(raw) is dict and set(raw)=={"posterior","terminal_rewards","edges",
         "probability_sum_error_max"},"complete original four-key raw law")
    n=len(states)
    need(0<n<=25000 and len(masks)==len(raw["posterior"])==
         len(raw["terminal_rewards"])==len(raw["edges"])==n,"complete law extent")
    rewards=[];edges=[];all_edges=0;continuation_rows=0
    stored_word(raw["probability_sum_error_max"])
    for i in range(n):
        need(type(states[i]["tick"]) is int and 0<=states[i]["tick"]<=6,
             "frozen clock domain")
        need(len(masks[i])==6 and all(type(x) is bool for x in masks[i])
             and any(masks[i]),"full legal mask")
        need(0<=stored_word(raw["posterior"][i])<=1,"evaluator posterior domain")
        need(len(raw["terminal_rewards"][i])==6 and len(raw["edges"][i])==3,
             "original action axes")
        rewards.append(tuple(map(stored_word,raw["terminal_rewards"][i])))
        out=[None]*6
        for a in (1,2,3):
            row=raw["edges"][i][a-1]
            need(type(row) is list,"stored continuation edge row")
            if not masks[i][a]:
                need(not row,"illegal continuation has no edges")
                continue
            need(0<len(row)<=64,"bounded complete legal continuation")
            words=[]
            for item in row:
                need(type(item) is list and len(item)==3,"probability/child/fee")
                p,child,fee=item
                need(type(child) is int and i<child<n and
                     states[child]["tick"]==states[i]["tick"]+1,"strict fixed DAG")
                p,fee=stored_word(p),stored_word(fee)
                need(p>=0 and fee>=0,"nonnegative mass and stored fee")
                words.append((p,child,fee))
            total=sum((p for p,_,_ in words),F(0))
            need(total>0,"positive original row mass")
            out[a]=tuple((p/total,ch,f) for p,ch,f in words)
            all_edges+=len(words);continuation_rows+=1
        edges.append(tuple(out))
    counter["law_graphs_validated"]=counter.get("law_graphs_validated",0)+1
    counter["all_action_edges_validated"]=counter.get("all_action_edges_validated",0)+all_edges
    return dict(n=n,rewards=tuple(rewards),edges=tuple(edges),
                masks=tuple(tuple(m) for m in masks),continuation_rows=continuation_rows)

def _row(law,actions,i,values):
    a=actions[i]
    need(type(a) is int and 0<=a<6 and law["masks"][i][a],"legal fixed action")
    if a in TERMINAL:return law["rewards"][i][a]
    return sum((p*(values[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0))

def verify_baseline(law,actions,values,counter):
    """Direct substitution only; no recursive construction of a second A value."""
    need(len(actions)==len(values)==law["n"] and all(type(v) is F for v in values),
         "original exact baseline extent")
    for i,v in enumerate(values):
        need(_row(law,actions,i,values)==v,"all-state A Bellman equality")
        counter["baseline_residual_rows"]=counter.get("baseline_residual_rows",0)+1

def evaluate(law,actions,counter,pass_cap,state_update_cap):
    need(len(actions)==law["n"],"complete candidate action vector")
    counter["fresh_value_passes"]=counter.get("fresh_value_passes",0)+1
    need(counter["fresh_value_passes"]<=pass_cap,"predeclared DP pass cap")
    values=[F(0)]*law["n"]
    for i in range(law["n"]-1,-1,-1):
        counter["fresh_value_updates"]=counter.get("fresh_value_updates",0)+1
        need(counter["fresh_value_updates"]<=state_update_cap,"predeclared DP row cap")
        values[i]=_row(law,actions,i,values)
    return values

def pack_law(law):
    return dict(n=law["n"],masks=law["masks"],continuation_rows=law["continuation_rows"],
        rewards=[[str(v) for v in r] for r in law["rewards"]],
        edges=[[None if row is None else [[str(p),ch,str(fee)] for p,ch,fee in row]
                for row in rows] for rows in law["edges"]])
def unpack_law(d):
    return dict(n=d["n"],masks=tuple(tuple(m) for m in d["masks"]),
        continuation_rows=d["continuation_rows"],rewards=tuple(tuple(F(v) for v in r) for r in d["rewards"]),
        edges=tuple(tuple(None if row is None else tuple((F(p),ch,F(fee)) for p,ch,fee in row)
                          for row in rows) for rows in d["edges"]))
