"""Frozen source splits. Never reuse a withheld teacher during fit."""
from dataclasses import dataclass
from pathlib import Path
import json
import sys

import numpy as np
from prefix import read,task_root,split,DOMAINS

from ..data import project,require
from ..suffix import keys,merge

HERE = Path(__file__).resolve().parent
SOURCES = ("gpt","claude","o4")


@dataclass
class Replies:
    groups: int
    group: np.ndarray
    content: list
    coverage: dict


def eligible(episode):
    missed = 0
    values = []
    for m in episode["messages"]:
        if m["role"]!="assistant" or m.get("tool_calls"):
            continue
        text = m.get("content")
        if text in (None,""):
            missed += 1
            continue
        require(type(text) is str,"unsupported message type")
        values.append(text.encode("utf8"))
    return values,missed


def collect(repo,domain,source,training):
    require(domain in DOMAINS and source in SOURCES and not (training and source=="o4"),"role")
    tasks,episodes = read(repo,domain,source)
    ids = split(tasks)[0 if training else 1]
    lookup = {t:j for j,t in enumerate(ids)}
    data,group = [],[]
    missing = skipped = selected = 0
    for ep in episodes:
        code = task_root(domain,ep["task_id"])
        if code not in lookup:
            continue
        if training and ep["reward_info"]["reward"]!=1:
            continue
        selected += 1
        values,absent = eligible(ep)
        missing += absent
        if values:
            data.append(values)
            group.append(lookup[code])
        else:
            skipped += 1
    require(len(data)>1 and (training or selected==4*len(ids)),"trial selection")
    counts = dict(selected=selected,used=len(group),no_replies=skipped,missing_text=missing,
                  tasks=len(ids),active_tasks=len(set(group)),replies=sum(len(v) for v in data))
    return Replies(len(ids),np.array(group),data,counts)


def pack(episodes):
    panel = project([[(0,v) for v in row] for row in episodes])
    return keys(panel),panel


def table(content):
    full,_ = pack(content)
    return np.unique(full,return_counts=True)


def same(a,b):
    return all(np.array_equal(i,j) for i,j in zip(a,b,strict=True))


def fit(repo,domain):
    selected = [collect(repo,domain,s,True) for s in SOURCES[:2]]
    parts = [r.content for r in selected]
    rows = parts[0]+parts[1]
    chosen = np.random.default_rng(24122704+DOMAINS.index(domain)).permutation(len(rows))
    sham = [[rows[i] for i in idx] for idx in np.split(chosen,[len(parts[0])])]
    trained = [table(part) for part in parts]
    other = [table(part) for part in sham]
    pooled = table(rows)
    require(same(pooled,merge(trained)) and same(pooled,merge(other)),"total")
    for j in (0,1):
        require(same(merge([pooled,trained[j]],[1,-1]),trained[1-j]),"withdrawal")
    seen = set(v for reply in rows for v in reply)
    return (pooled,trained,other,seen),dict(teachers=[r.coverage for r in selected],
        targets=[int(m.sum()) for _,m in trained],transitions=len(pooled[0]),
        unique=len(seen),reversed=True)


if __name__=="__main__":
    profile = {k:fit(Path(sys.argv[1]),k)[1] for k in DOMAINS}
    print(json.dumps(profile,sort_keys=True,indent=2))
