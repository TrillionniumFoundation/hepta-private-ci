"""Public τ² user-visible events only. No reward or outcome filter."""
from collections import Counter

import numpy as np

from prefix import read,root,split,task_root
from transfer_domain.dialogue.events import lexical,tokens
from transfer_domain.freeze import features
from transfer_domain.visibility import keep
from ..model import check


TEACHERS = ("gpt","claude","o4")
ARMS = ("first","second","pair","complement")


def visible(ep,audit):
    history,words,items = [],[],[]
    users = tools = streak = 0
    previous,parallel = None,False
    for event in ep["messages"]:
        if not keep(event):
            audit["hidden_"+event["role"]] += 1
            continue
        role = event["role"]
        audit[role] += 1
        if role=="user":
            users += 1
            words.append(tokens(event.get("content") or ""))
        elif role=="tool":
            tools += 1
        elif role=="assistant":
            if previous=="user":
                row = features("user",history,users,tools,streak,parallel)
                vector = np.r_[row,lexical(words[-1])].astype(np.float32)
            calls = event.get("tool_calls") or []
            name = calls[0]["name"] if calls else ""
            check(isinstance(name,str) and (not calls or name),"call name")
            if previous=="user":
                items.append((vector,int(bool(calls))))
                audit["eligible"] += 1
                audit["eligible_calls"] += int(bool(calls))
            else:
                audit["skipped_assistant"] += 1
            parallel = len(calls)>1
            audit["parallel"] += int(parallel)
            history.append(name)
        else:
            raise ValueError("role")
        streak = streak+1 if role=="tool" else 0
        previous = role
    return items,root(words)


def inventory(archive,domain,training):
    rows,details,roster = {},{},None
    for teacher in TEACHERS:
        tasks,episodes = read(archive,domain,teacher)
        keys = [(task_root(domain,e["task_id"]),e["trial"]) for e in episodes]
        entries = sorted(keys)
        check(len(entries)==4*len(tasks)==len(set(entries)) and
              set(Counter(t for t,_ in entries).values())=={4},"trials")
        if roster is None:
            roster = entries
            train,test = split(tasks)
            check(set(train).isdisjoint(test) and len(train)+len(test)==len(tasks),"overlap")
            selected = train if training else test
        else:
            check(entries==roster,"teacher split mismatch")
        wanted = set(selected)
        audit = Counter()
        table = {k:[] for k in selected}
        for (key,trial),ep in zip(keys,episodes,strict=True):
            if key not in wanted:
                continue
            events,digest = visible(ep,audit)
            table[key].append((trial,events,digest))
        check(all(len(v)==4 for v in table.values()),"unaligned task")
        rows[teacher] = {k:sorted(v,key=lambda entry:entry[0]) for k,v in table.items()}
        details[teacher] = dict(audit)
    return rows,dict(train=len(train),test=len(test),overlap=len(set(train)&set(test)),
                     train_digest=root(train),test_digest=root(test),trial_digest=root(roster)),details


def donors(target):
    return tuple(t for t in TEACHERS if t!=target)


def interleave(trials):
    ordered = [(position,trial,x,y) for trial,events,_ in trials
               for position,(x,y) in enumerate(events)]
    ordered.sort(key=lambda r:(r[0],r[1]))
    return [(x,y) for _,_,x,y in ordered]


def matched(a,b):
    check(list(a)==list(b),"alignment")
    arms = {k:[] for k in ARMS}
    take = []
    for task in a:
        left,right = interleave(a[task]),interleave(b[task])
        n = min(len(left),len(right))//2*2
        take.append(n)
        mixed = [left[i] if not i%2 else right[i] for i in range(n)]
        complement = [right[i] if not i%2 else left[i] for i in range(n)]
        parts = (left[:n],right[:n],mixed,complement)
        check(all(len(q)==n for q in parts),"budget")
        for key,v in zip(ARMS,parts,strict=True):
            arms[key].extend(v)
    check(sum(take)>0,"empty")
    output = {key:(np.stack([x for x,y in rows]),np.array([y for x,y in rows],np.float32))
              for key,rows in arms.items()}
    counts = {key:int(y.sum()) for key,(x,y) in output.items()}
    check(counts["first"]+counts["second"]==counts["pair"]+counts["complement"],"conservation")
    return output,dict(rows=sum(take),min_rows=min(take),max_rows=max(take),omitted=take.count(0),
                       allocation_digest=root(take),calls=counts)


def histories(table):
    return np.array(sorted({h for trials in table.values() for _,_,h in trials}))


def target_rows(table,histories):
    corpus = []
    removed = 0
    for i,trials in enumerate(table.values()):
        for _,items,h in trials:
            clean = h not in histories
            removed += int(not clean)
            corpus.extend((x,y,i,clean) for x,y in items)
    x = np.stack([r[0] for r in corpus])
    y = np.array([r[1] for r in corpus],np.float32)
    ids = np.array([r[2] for r in corpus])
    clean = np.array([r[3] for r in corpus],bool)
    count = len(np.unique(ids))
    return x,y,ids,clean,dict(tasks=len(table),eligible_tasks=count,rows=len(y),calls=int(y.sum()),
          ignored_episodes=removed,ignored_rows=int((~clean).sum()),
          ignored_tasks=count-len(np.unique(ids[clean])),empty_tasks=len(table)-count)
