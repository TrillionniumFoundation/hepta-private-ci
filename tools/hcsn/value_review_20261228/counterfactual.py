"""Replay compact under one externally imposed action, for diagnosis only."""
import argparse
import json
from pathlib import Path

import numpy as np

from .account import SIZES, DEST, trial, utility, need
from .latency import Small, feedback


def intervene(x, overrides):
    _, reward, cost, allowed = x
    obs = np.zeros((len(reward),4), np.float32)
    acts = np.empty(reward.shape[:2], np.int8)
    agent = Small()
    for t in range(reward.shape[1]):
        a = agent.decide(obs,cost[:,t],allowed[:,t])
        for i, (step,new) in overrides.items():
            if step==t:
                need(0<=new<=4 and (new==0 or allowed[i,t,new-1]),"illegal diagnostic action")
                a[i] = new
        acts[:,t] = a
        obs = feedback(a,reward[:,t])
    return acts


def measure(x, dense, small, current, initial):
    counts = lambda y:int(np.sum(current!=y))
    values = utility(*x,current)
    return dict(actions_different_from_dense=counts(dense),
                actions_different_from_compact=counts(small),
                expected_delta_vs_compact=float((values["expected"]-initial["expected"]).mean()),
                realized_delta_vs_compact=float((values["realized"]-initial["realized"]).mean()))


def diagnose(root):
    _,x,actions,histories = trial(root,SIZES[0])
    dense,compact = actions[0],actions[2]
    np.testing.assert_array_equal(intervene(x,{}),compact)
    first = {}
    for i in range(len(dense)):
        changes = np.flatnonzero(dense[i]!=compact[i])
        if len(changes):
            t = int(changes[0])
            first[i] = (t,int(dense[i,t]))
    results = []
    for i,(t,k) in first.items():
        revised = intervene(x,{i:(t,k)})
        unaffected = np.arange(len(dense))!=i
        np.testing.assert_array_equal(revised[unaffected],compact[unaffected])
        np.testing.assert_array_equal(revised[i,:t],compact[i,:t])
        results.append(dict(world=i,step=t,forced=k,original=int(compact[i,t]),
                            **measure(x,dense,compact,revised,histories["compact"])))
    combined = intervene(x,first)
    np.testing.assert_array_equal(combined,dense)
    return dict(first_interventions=results,
                simultaneous=measure(x,dense,compact,combined,histories["compact"]))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trials",type=Path)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    raw = json.dumps(diagnose(a.trials),indent=2,allow_nan=False)+"\n"
    if a.check:
        need(raw==(DEST/"intervention.json").read_text(),"diagnostic differs")
        print("Matched compact intervention trajectories")
    else:
        print(raw,end="")
