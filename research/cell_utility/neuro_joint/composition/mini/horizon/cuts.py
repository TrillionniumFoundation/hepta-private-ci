"""Stop at the current action. Keep missed starts in the denominator."""
from collections import Counter
from dataclasses import dataclass
from itertools import islice

import numpy as np

from transfer_domain.freeze import category
from transfer_domain.visibility import keep
from ..source import DOMAINS, END, INDEX, STAGES, archive, check, split


CUTS = (2,5,8)


def levels(k):
    check(k in CUTS,"cut")
    return ("global","last","pair",*(("history",) if k!=2 else ()),"rich")


def actions(ep):
    prior = None
    known = set()
    for event in ep["messages"]:
        if not keep(event):
            continue
        role = event["role"]
        if role=="assistant":
            calls = event.get("tool_calls") or []
            first = calls[0]["name"] if calls else None
            check(not calls or bool(first),"missing tool")
            if prior in ("tool","user"):
                bits = int(prior=="tool")*4+int(len(calls)>1)*2+int(first in known)
                yield category(first)*8+bits
            if first:
                known.add(first)
        prior = role


def prefix(stream,k):
    # Do not consume the next event to check if more data is available.
    observed = tuple(islice(stream,k))
    return observed if len(observed)==k else None


def contexts(history):
    check(history is not None,"unavailable")
    cats = tuple(v//8 for v in history)
    result = [(),cats[-1:],cats[-2:]]
    if len(history)>2:
        result.append(cats)
    return (*result,history)


def reveal(stream):
    row = [v//8 for v in islice(stream,3)]
    return INDEX[tuple(row+[END]*(3-len(row)))]


@dataclass(frozen=True)
class Panel:
    k: int
    inputs: tuple
    paths: np.ndarray | None
    ids: tuple
    roster: tuple

    @property
    def tasks(self):
        return np.array([key for _,key,_ in self.ids])

    @property
    def domains(self):
        return np.array([d for d,_,_ in self.ids])

    @property
    def pairs(self):
        return np.array([8*t[2][0]+t[2][1] for t in self.inputs])


def read(repo,stage,disclose):
    check(disclose or stage=="evaluation","unexpected hidden labels")
    rows = {k:[] for k in CUTS}
    roster = []
    for d in DOMAINS:
        keys,episodes = archive(repo,d)
        for key in split(keys)[STAGES.index(stage)]:
            for i in range(4):
                identity = d,key,i
                roster.append(identity)
                for k in CUTS:
                    stream = actions(episodes[key,i])
                    observed = prefix(stream,k)
                    if observed is not None:
                        rows[k].append((identity,contexts(observed),reveal(stream) if disclose else None))
        del episodes
    result = {}
    for k,entries in rows.items():
        ids,inputs,paths = zip(*entries,strict=True)
        check(len(set(ids))==len(ids),"repeated trial")
        result[k] = Panel(k,inputs,np.asarray(paths) if disclose else None,ids,tuple(roster))
    check(set(result[8].ids)<=set(result[5].ids)<=set(result[2].ids),"availability nesting")
    return result


def ledger(panel):
    groups = {}
    for d in ("overall",*DOMAINS):
        keys = [key for domain,key,_ in panel.roster if d in ("overall",domain)]
        ids = [key for domain,key,_ in panel.ids if d in ("overall",domain)]
        sizes = Counter(ids)
        subset = np.array([d in ("overall",domain) for domain,_,_ in panel.ids])
        labels = panel.paths[subset]
        groups[d] = dict(trials=len(keys),tasks=len(set(keys)),reached=len(ids),
                         unavailable=len(keys)-len(ids),active_tasks=len(sizes),
                         coverage=len(ids)/len(keys),
                         reached_per_task=[sum(sizes[key]==n for key in set(keys)) for n in range(5)],
                         all_end=int((labels==INDEX[(END,)*3]).sum()))
    return groups
