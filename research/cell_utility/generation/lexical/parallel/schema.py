"""Read the public method annotations statically. Never instantiate the toolkit."""
import ast
from collections import Counter
from dataclasses import dataclass
import json
import os
import subprocess

import numpy as np

from ...data import require
from ..telecom import corpus

OBJECT = "8fd853313a297568d0ea7380aeaf53ee63d01fda"
PATH = "src/tau2/domains/telecom/tools.py"
LIMIT = 6


@dataclass(frozen=True)
class Schema:
    names: tuple
    reads: tuple

    def valid(self,seq):
        if len(seq)<=1:
            return not seq or seq[0] in self.names
        return len(seq)<=LIMIT and all(m in self.reads for m in seq)


def extract(raw):
    tree = ast.parse(raw)
    [tool] = [v for v in tree.body if isinstance(v,ast.ClassDef) and v.name=="TelecomTools"]
    kinds,arity = {},Counter()
    for f in tool.body:
        if not isinstance(f,ast.FunctionDef):
            continue
        for d in f.decorator_list:
            if isinstance(d,ast.Call) and getattr(d.func,"id",None)=="is_tool":
                require(len(d.args)==1 and isinstance(d.args[0],ast.Attribute) and
                        getattr(d.args[0].value,"id",None)=="ToolType","annotation")
                category = d.args[0].attr
                require(category in ("READ","WRITE","GENERIC") and f.name not in kinds,"tool kind")
                kinds[f.name] = category
                arity[str(len(f.args.args)-1)] += 1
    names = tuple(sorted(kinds))
    reads = tuple(k for k in names if kinds[k]=="READ")
    return Schema(names,reads),dict(categories=dict(Counter(kinds.values())),arguments=dict(arity))


def official(repo):
    cmd = ["git","--no-lazy-fetch","-C",str(repo)]
    env = dict(os.environ,GIT_NO_LAZY_FETCH="1")
    rev = subprocess.check_output(cmd+["rev-parse",corpus.policy.COMMIT+":"+PATH],env=env)
    require(rev.decode().strip()==OBJECT,"schema version")
    raw = subprocess.check_output(cmd+["cat-file","blob",OBJECT],env=env)
    schema,meta = extract(raw)
    require(len(schema.names)==13 and len(schema.reads)==6,"schema count")
    meta["blob"] = OBJECT
    return schema,meta


def length_hint(messages,i):
    """Optional diagnostic. No member values, raw text or arguments leave this function."""
    if i<2:
        return None
    a,b = messages[i-2:i]
    if a["role"]!="assistant" or b["role"]!="tool" or b.get("requestor")!="assistant":
        return None
    calls = a.get("tool_calls") or []
    if len(calls)!=1 or calls[0]["name"] not in ("get_customer_by_phone","get_customer_by_id"):
        return None
    if a.get("tool_calls") and "tool_call_id" in b and "id" in calls[0]:
        if b["tool_call_id"]!=calls[0]["id"]:
            return None
    try:
        view = json.loads(b.get("content"))
    except (ValueError,TypeError):
        return None
    if isinstance(view,dict) and isinstance(view.get("line_ids"),list):
        return len(view["line_ids"])
    return None


@dataclass(repr=False)
class Row:
    task: int
    trial: int
    owner: int
    x: tuple
    target: tuple
    follows: bool
    hint: int | None


def records(episodes,mapping,schema,*,with_hints=False):
    rows = []
    for trial,episode in enumerate(episodes):
        labels = iter(corpus.project(episode,trial,mapping))
        prev,history,count,parallel = None,[],0,False
        for i,m in enumerate(episode.messages):
            if m["role"]!="assistant":
                continue
            event = next(labels)
            if event.action is not None:
                features = []
                for j in range(1,5):
                    slot = history[-j] if j<=len(history) else len(schema.names)+2
                    features.extend(int(k==slot) for k in range(len(schema.names)+3))
                features.append(int(parallel))
                features.extend(int(k==min(count,15)) for k in range(16))
                follows = prev is not None and i==prev+2 and episode.messages[i-1]["role"]=="tool"
                hint = length_hint(episode.messages,i) if with_hints else None
                x = event.state + tuple(features)
                rows.append(Row(episode.task,trial,episode.teacher,x,event.action,follows,hint))
                count += 1
            else:
                require(prev is None,"unscored non-opening action")
            calls = m.get("tool_calls") or []
            name = calls[0]["name"] if calls else None
            code = 0 if not name else 1+(
                schema.names.index(name) if name in schema.names else len(schema.names))
            history.append(code)
            parallel,prev = len(calls)>1,i
        require(count and next(labels,None) is None,"episode projection")
    return rows


def proxy(rows,schema):
    """Training subset only. These are potential runs, not observed parallel calls."""
    require(all(len(s.target)<=1 and s.owner>=0 for s in rows),"requires singleton teachers")
    outputs = {}
    for i,r in enumerate(rows):
        if not r.target or r.target[0] not in schema.reads:
            continue
        seq = list(r.target)
        for later in rows[i+1:i+LIMIT]:
            if (later.trial!=r.trial or not later.follows or not later.target or
                    later.target[0] not in schema.reads):
                break
            seq.extend(later.target)
        outputs[i] = tuple(seq)
    return outputs


def summary(rows,schema,known):
    names = [m for r in rows for m in r.target]
    missing = [m for m in names if m not in schema.names]
    unsupported = [r for r in rows if any(m not in schema.names for m in r.target)]
    methods = set(missing)
    allowed = [r for r in rows if schema.valid(r.target)]
    unknown = len(rows)-len(allowed)
    return dict(tasks=len({r.task for r in rows}),trials=len({r.trial for r in rows}),
                steps=len(rows),calls=sum(bool(r.target) for r in rows),
                parallel=sum(len(r.target)>1 for r in rows),method_count=len(names),
                distinct=len(set(names)),official=len(names)-len(missing),
                mismatched=len(missing),mismatched_kinds=len(methods),
                mismatched_seen_in_fit=sum(m in known for m in missing),
                mismatched_unseen=sum(m not in known for m in missing),
                unseen_official=sum(m in schema.names and m not in known for m in names),
                unsupported_single=sum(len(r.target)==1 for r in unsupported),
                unsupported_parallel=sum(len(r.target)>1 for r in unsupported),
                out_of_schema=len(unsupported),outside_policy=unknown,
                hint_available=sum(r.hint is not None for r in rows),
                hint_multiple=sum((r.hint or 0)>1 for r in rows))


def upper(rows,mask):
    """Count unavoidable failures if a policy can reach only the indicated rows."""
    require(len(mask)==len(rows),"row support")
    excluded = [r for r,ok in zip(rows,mask,strict=True) if not ok]
    return dict(steps=len(rows)-len(excluded),
                parallel=sum(len(r.target)>1 and bool(x) for r,x in zip(rows,mask,strict=True)),
                trials=len({r.trial for r in rows})-len({r.trial for r in excluded}),
                tasks=len({r.task for r in rows})-len({r.task for r in excluded}))
