"""Pinned public archive and assistant-view projection. No access to private chats."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
import subprocess

import numpy as np

import prefix
from transfer_domain import freeze, visibility
from neuro_joint.peers.gossip.transfer import policy
from ...data import require
from ..records import Event, user_terms, vector, WIDTH, describe

ROLES = ("gpt","claude","o4","mini")
STAGE = dict(fit=slice(0,57),calibrate=slice(57,76),held=slice(76,114))


def archive(repo, source):
    require(source in ROLES,"teacher")
    if source=="mini":
        return policy.archive(repo,"telecom")
    oid = freeze.TARGETS[source]
    cmd = ["git","--no-lazy-fetch","-C",str(repo),"cat-file","blob",oid]
    raw = subprocess.check_output(cmd,env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
    reference = json.loads((freeze.HERE/"results.json").read_text())[source]["archive"]
    require(hashlib.sha256(raw).hexdigest()==reference,"default archive")
    data = json.loads(raw)
    require(data["info"]["git_commit"]==visibility.ARCHIVE_COMMIT,"version")
    episodes = data["simulations"]
    lookup = {(prefix.task_root("telecom",e["task_id"]),e["trial"]):e for e in episodes}
    keys = sorted({k for k,_ in lookup})
    require(len(keys)==114 and len(lookup)==len(episodes)==456 and
            all((k,i) in lookup for k in keys for i in range(4)),"trial inventory")
    return keys,lookup


def visibility_stats(messages):
    """Diagnostics only. Do not return user actions to the prediction path."""
    raw_prev = visible_prev = None
    counter = Counter()
    methods = set()
    for m in messages:
        role = m["role"]
        if role=="assistant":
            eligible = raw_prev in ("tool","user")
            retained = visible_prev in ("tool","user")
            counter["changed_eligibility"] += int(eligible!=retained)
            counter["changed_predecessor"] += int(eligible and retained and raw_prev!=visible_prev)
        if visibility.keep(m):
            visible_prev = role
        elif role=="user":
            calls = m["tool_calls"]
            counter["hidden_user_events"] += 1
            counter["hidden_user_calls"] += len(calls)
            methods.update(c["name"] for c in calls)
        else:
            counter["hidden_returns"] += 1
        raw_prev = role
    return counter,methods


@dataclass(repr=False)
class Episode:
    task: int
    trial: int
    teacher: int
    messages: list
    hidden: int


def stage(repo,name,roster=None,held=None):
    require(name in STAGE and ((name=="held")==(held in ("o4","mini"))),"stage")
    items,summary = [],{}
    for teacher,source in enumerate([held] if name=="held" else ROLES[:2]):
        keys,lookup = archive(repo,source)
        if roster is None:
            roster = keys
        require(keys==roster,"unaligned teacher tasks")
        selected = keys[STAGE[name]]
        visible,multi = Counter(),set()
        before = len(items)
        for task,k in enumerate(selected):
            for trial in range(4):
                ep = lookup[k,trial]
                if name!="held" and ep["reward_info"]["reward"]!=1:
                    continue
                stats,methods = visibility_stats(ep["messages"])
                visible.update(stats)
                multi.update(methods)
                [e] = visibility.agent_view([ep])
                items.append(Episode(task,trial,teacher if name!="held" else -1,
                                     e["messages"],stats["hidden_user_calls"]))
        summary[source] = dict(tasks_available=len(selected),trials_available=4*len(selected),
                               trials_used=len(items)-before,hidden_methods=len(multi),
                               **{k:visible[k] for k in ("changed_eligibility","changed_predecessor",
                                "hidden_user_events","hidden_user_calls","hidden_returns")})
        del lookup
    return items,summary,roster


def first_map(episodes):
    require(all(e.teacher in (0,1) for e in episodes),"training episodes only")
    freq = Counter(m["tool_calls"][0]["name"] for e in episodes for m in e.messages
                   if m["role"]=="assistant" and m.get("tool_calls"))
    return {method:i+1 for i,method in enumerate(sorted(freq,key=lambda k:(-freq[k],k))[:14])}


def project(e,index,mapping):
    prev, first = None, True
    history = prefix.Prefix()
    latest,cumulative = set(),set()
    for m in e.messages:
        role = m["role"]
        require(visibility.keep(m),"non-visible event")
        if role=="user":
            history.observe_user(m.get("content"))
            latest = user_terms(m.get("content"))
            cumulative.update(latest)
        elif role=="assistant":
            scored = prev in ("tool","user")
            state = (history.before(prev)+vector(latest)+vector(cumulative)
                     if scored else (0.,)*WIDTH)
            action = tuple(c["name"] for c in m.get("tool_calls") or ())
            text = None if action else m.get("content")
            yield Event(e.teacher,e.task,index,state,action if scored else None,
                        text.encode("utf8") if text else None,first and scored)
            history.observe_action(mapping.get(action[0],15) if action else 0,len(action)>1)
            first = first and not scored
        prev = role


def encode(items,summary,mapping):
    rows,indices,diagnostics = [],[],[]
    for index,e in enumerate(items):
        trial = list(project(e,index,mapping))
        n = sum(r.action is not None for r in trial)
        require(n>0 and sum(r.first for r in trial)==1,"empty scoring trial")
        miss = sum(r.action is None for r in trial[1:])
        rows.extend(trial)
        indices.append(e.teacher)
        diagnostics.append((e.task,e.trial,e.hidden,n,miss))
    diagnostics = np.array(diagnostics,np.int64)
    for teacher,source in enumerate(summary):
        tag = teacher if len(summary)>1 else -1
        subset = [r for r in rows if r.teacher==tag]
        meta = describe(subset)
        meta["post_opening_omitted"] = int(diagnostics[np.array(indices)==tag,4].sum())
        meta["after_tool"] = int(sum(r.state[0] for r in subset if r.action is not None))
        meta["after_user"] = int(meta["actions"]-meta["after_tool"])
        meta["mean_reply_symbols"] = meta["symbols"]/meta["replies"]
        summary[source].update(meta)
    return rows,diagnostics
