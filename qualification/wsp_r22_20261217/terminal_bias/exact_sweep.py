"""Exact whole-root risk updates for a shared finite terminal policy.

Inputs are separately SHA-bound by the runner. This module performs no model
forward, training, graph construction, Bellman update, or occupancy solve.
"""
from fractions import Fraction as F
from terminal_substitution import (
    atoms, checked_distribution, exact, metrics, stored, evaluate_T6_root,
)
from projection import need
from objective import summarize_primary

class RootSweep:
    def __init__(self, worlds):
        self.worlds=worlds
        self.roots=[]
        self.members={}
        self.class_actions={}
        self.metrics_calls=0
        self.component_updates=0
        for wi,w in enumerate(worlds):
            for i,cid in enumerate(w["class_ids"]):
                if w["states"][i]["tick"]==6:
                    self.members.setdefault(cid,[]).append((wi,i))
            for law in ("learned","independent"):
                d=w["laws"][law]
                table=checked_distribution(d["baseline_distribution"])
                base=metrics(table)
                actions=list(w["old"]["actions"]["A"])
                parts={}
                rewards={}
                for i,s in enumerate(w["states"]):
                    if s["tick"]!=6:continue
                    mass=exact(d["occupancy"][i])
                    posterior=stored(d["posteriors"][i])
                    charge=stored(s["charges"])
                    parts[i]={a:{x:mass*p for x,p in atoms(a,posterior,charge).items()
                                 if mass*p} for a in (0,4,5)}
                    rewards[i]={a:mass*stored(d["rewards"][i][a]) for a in (0,4,5)}
                self.roots.append({"world":w["world"],"law":law,"wi":wi,
                    "table":table,"baseline_metrics":base,"metrics":dict(base),
                    "delta_primary":F(0),"actions":actions,"parts":parts,"rewards":rewards})
        need(len(self.roots)==2*len(worlds),"two immutable whole laws per world")

    def set_policy(self, actions):
        need(set(actions)==set(self.members),"all and only terminal CB classes")
        changed_roots=set()
        for cid,occurrences in self.members.items():
            action=actions[cid]
            need(type(action) is int and action in (0,4,5),"one shared legal terminal action")
            if self.class_actions.get(cid)==action:continue
            for wi,i in occurrences:
                for rid in (2*wi,2*wi+1):
                    r=self.roots[rid]
                    old=r["actions"][i]
                    if old==action:continue
                    table=r["table"]
                    for payoff,mass in r["parts"][i][old].items():
                        table[payoff]=table.get(payoff,F(0))-mass
                    for payoff,mass in r["parts"][i][action].items():
                        table[payoff]=table.get(payoff,F(0))+mass
                    for payoff in list(table):
                        need(table[payoff]>=0,"terminal replacement cannot create negative mass")
                        if table[payoff]==0:del table[payoff]
                    r["delta_primary"]+=r["rewards"][i][action]-r["rewards"][i][old]
                    r["actions"][i]=action
                    changed_roots.add(rid)
                    self.component_updates+=1
            self.class_actions[cid]=action
        for rid in sorted(changed_roots):
            r=self.roots[rid]
            r["metrics"]=metrics(r["table"])
            self.metrics_calls+=1
        for wi,w in enumerate(self.worlds):
            need(self.roots[2*wi]["actions"]==self.roots[2*wi+1]["actions"],
                 "same observable policy for the two complete laws")
        return sorted(changed_roots)

    def records(self):
        records=[]
        for r in self.roots:
            records.append({"mode":"PROJECTED_BELIEF","world":r["world"],"law":r["law"],
              "result":{"delta_primary_exact":str(r["delta_primary"]),
                "risk_delta":{k:str(r["metrics"][k]-r["baseline_metrics"][k])
                              for k in r["metrics"]}}})
        return records

    def summary(self):
        return summarize_primary(self.records())

    def validate_original(self, check):
        """Independent original row-wise mixture, not an incremental rerun."""
        records=[]
        for r in self.roots:
            check()
            w=self.worlds[r["wi"]];d=w["laws"][r["law"]]
            got=evaluate_T6_root(w["states"],w["masks"],d["occupancy"],
                d["posteriors"],d["rewards"],w["old"]["actions"]["A"],r["actions"],
                d["baseline_root"],d["baseline_fee"],d["baseline_eta"],
                d["baseline_distribution"])
            need(F(got["delta_primary_exact"])==r["delta_primary"],
                 "independent exact primary substitution")
            need({F(x):F(p) for x,p in got["candidate_root_distribution"]}==r["table"],
                 "independent full atom-law equality")
            need({k:F(v) for k,v in got["candidate_risk"].items()}==r["metrics"],
                 "independent exact risk metrics")
            records.append({"mode":"PROJECTED_BELIEF","world":r["world"],"law":r["law"],
                            "result":got})
        need(summarize_primary(records)==self.summary(),"independent original whole64 gate")
        return records
