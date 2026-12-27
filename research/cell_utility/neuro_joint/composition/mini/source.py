"""One non-overlapping forecast per eligible trial, with a structural-only label."""
from collections import Counter
from dataclasses import dataclass
from itertools import product

import numpy as np

from transfer_domain.freeze import category
from transfer_domain.visibility import agent_view
from ...peers.gossip.transfer.policy import PINS, archive, split
from ...peers.gossip.transfer.sequence.events import visible_actions


END = 8
ACTIONS = 9
STAGES = ("fit","validation","evaluation")
DOMAINS = tuple(PINS)


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


WORDS = np.array([w for w in product(range(ACTIONS),repeat=3)
                  if all(a!=END or b==END for a,b in zip(w,w[1:]))],dtype=int)
INDEX = {tuple(w):i for i,w in enumerate(WORDS)}
check(len(INDEX)==585,"path inventory")


def extract(episode):
    actions = []
    previous = None
    for m in agent_view([episode])[0]["messages"]:
        role = m["role"]
        if role=="assistant" and previous in ("tool","user"):
            calls = m.get("tool_calls") or []
            if calls:
                check(calls[0].get("name"),"missing action")
            actions.append(category(calls[0]["name"]) if calls else 0)
        previous = role
    check(np.array_equal(np.asarray(actions)>0,visible_actions(episode)),
          "visibility drift")
    if len(actions)<2:
        return None
    return actions[0]*END+actions[1],(actions[2:5]+[END]*3)[:3]


@dataclass(frozen=True)
class Sample:
    seeds: np.ndarray
    labels: np.ndarray
    paths: np.ndarray
    domains: np.ndarray
    tasks: np.ndarray
    audit: dict


def read(repo,stage):
    ids,domains,seeds,targets = [],[],[],[]
    audit = {}
    for d in DOMAINS:
        all_ids,index = archive(repo,d)
        keys = split(all_ids)[STAGES.index(stage)]
        omitted = Counter()
        take,labels = [],[]
        for k in keys:
            for h in range(4):
                entry = extract(index[k,h])
                if entry is None:
                    omitted[k] += 1
                    continue
                x,y = entry
                ids.append(k)
                domains.append(d)
                seeds.append(x)
                targets.append(y)
                take.append(x)
                labels.append(y)
        table = np.asarray(labels).reshape(-1,3)
        audit[d] = dict(tasks=len(keys),trials=4*len(keys),scored=len(take),
                        excluded=sum(omitted.values()),all_missing=sum(t==4 for t in omitted.values()),
                        contexts=len(set(take)),sequences=len({tuple(x) for x in labels}),
                        targets=[np.bincount(y,minlength=ACTIONS).tolist() for y in table.T])
        check(len(take)+sum(omitted.values())==4*len(keys),"lost or repeated trial")
        del index
    check(len(seeds)>0,"empty stage")
    raw = np.asarray(targets)
    return Sample(np.asarray(seeds),raw,np.array([INDEX[tuple(y)] for y in raw]),
                  np.array(domains),np.asarray(ids),audit)
