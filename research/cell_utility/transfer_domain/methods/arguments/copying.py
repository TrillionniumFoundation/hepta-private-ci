"""Teacher-forced public SGD argument scopes. No service invocation."""
from collections import Counter,defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from prefix import root
from ...dialogue import events
from ...recursive.fit import require
from ..score import dev_files

HERE = Path(__file__).resolve().parent
SCOPES = ("current","users","visible","prior","dictionary","substring")
MODELS = ("carry","backoff")


def norm(text):
    return tuple(events.TOKEN.findall(text.lower()))


def span(value,tokens):
    n = len(value)
    return n>0 and any(tokens[i:i+n]==value for i in range(len(tokens)-n+1))


def calls(turn):
    for frame in turn["frames"]:
        raw = frame.get("service_call")
        if raw is None:
            continue
        fields = raw["parameters"]
        require(type(fields) is dict and all(type(v) is str for v in fields.values()),"non-string")
        yield frame["service"],raw["method"],tuple(sorted(fields.items()))


@dataclass(frozen=True)
class Context:
    visible: tuple
    prior: tuple
    transcript: tuple


def walk(item,total):
    visible,prior,transcript = [],[],[]
    ready = False
    for turn in item["turns"]:
        role = turn["speaker"]
        require(role in ("USER","SYSTEM"),"speaker")
        if role=="SYSTEM":
            history = Context(tuple(visible),tuple(prior),tuple(transcript))
            actions = tuple(calls(turn))
            if actions:
                total["parallel_extra"] += max(0,len(actions)-1)
                total["without_user"] += int(not ready)
                if ready:
                    yield history,actions[0]
                prior.extend(actions)
                transcript.append(("calls",actions))
            ready = False
        else:
            ready = True
        visible.append((role,turn["utterance"]))
        transcript.append((role,turn["utterance"]))


def learn(repo):
    frozen = json.loads((HERE.parents[1]/"dialogue/frozen.json").read_bytes())
    support,frequency = Counter(),Counter()
    files,ids,keys = {},set(),set()
    n = fields = 0
    for file,sha,items in events.data(repo,"train"):
        files[file] = sha
        for d in items:
            require(d["dialogue_id"] not in ids,"training duplicate")
            ids.add(d["dialogue_id"])
            local = set()
            for _,(_,_,args) in walk(d,Counter()):
                n += 1
                fields += len(args)
                for key,value in args:
                    keys.add(key)
                    v = norm(value)
                    if v:
                        local.add((key,v))
                        frequency[key,v] += 1
            support.update(local)
    require(n==50623 and len(ids)==16142 and files==frozen["files"],"training sources")
    choices = defaultdict(dict)
    for (key,v),s in support.items():
        if s>=5:
            choices[key][v] = frequency[key,v]
    return keys,dict(choices),dict(dialogues=len(ids),calls=n,fields=fields,keys=len(keys),
                 map_keys=len(choices),constants=sum(map(len,choices.values())))


def inspect(history,action,choices):
    service,method,fields = action
    users = [norm(t) for role,t in history.visible if role=="USER"]
    all_text = [norm(t) for _,t in history.visible]
    previous = {}
    past = set()
    for old,_,args in history.prior:
        for k,v in args:
            past.add(v)
            previous[old,k] = norm(v)
    earlier = {norm(v) for v in past}
    for k,raw in fields:
        values = choices.get(k,{})
        carry = previous.get((service,k)) or None
        default = min(values,key=lambda v:(-values[v],v)) if values else None
        guesses = dict(carry=carry,backoff=carry or default)
        target = norm(raw)
        visible = any(span(target,t) for t in all_text)
        reusable = visible or bool(target and target in earlier)
        possible = dict(current=span(target,users[-1]),users=any(span(target,t) for t in users),
            visible=visible,prior=reusable,dictionary=reusable or target in values,
            substring=bool(raw and (raw in past or any(raw in t for _,t in history.visible))))
        matches = {m:(v is not None,v==target) for m,v in guesses.items()}
        for name,limit in [("carry","prior"),("backoff","dictionary")]:
            require(not matches[name][1] or possible[limit],"noncopy prediction")
        yield k,target,possible,matches


def add(totals,observed):
    totals["calls"] += 1
    totals["fields"] += len(observed)
    totals["empty"] += int(not observed)
    totals["empty_tokens"] += sum(not target for _,target,_,_ in observed)
    for label in SCOPES:
        covered = [can[label] for _,_,can,_ in observed]
        totals[label+"_fields"] += sum(covered)
        totals[label+"_complete"] += int(all(covered))
    for m in MODELS:
        counts = [matched[m] for _,_,_,matched in observed]
        totals[m+"_attempts"] += sum(attempt for attempt,good in counts)
        totals[m+"_correct"] += sum(good for attempt,good in counts)
        totals[m+"_complete"] += int(all(good for attempt,good in counts))
        totals[m+"_full_attempt"] += int(all(attempt for attempt,good in counts))


def evaluate(repo,split,keys,choices):
    dev = split=="dev"
    files,ids = {},[]
    events_by_source = dev_files(repo) if dev else events.data(repo,"test")
    source = HERE.parent if dev else HERE.parents[1]/"dialogue"
    lock = json.loads((source/"results.json").read_bytes())
    totals = {k:Counter() for k in ("all","first","later","seen_keys","novel_key")}
    extra = Counter(without_user=0,parallel_extra=0)
    by_prefix = defaultdict(Counter)
    for file,sha,items in events_by_source:
        files[file] = sha
        for d in items:
            ids.append(d["dialogue_id"])
            for history,action in walk(d,extra):
                service,method,fields = action
                rows = list(inspect(history,action,choices))
                new = any(k not in keys for k,v in fields)
                for section in ("all","later" if history.prior else "first","novel_key" if new else "seen_keys"):
                    add(totals[section],rows)
                prefix = history.transcript,service,method,tuple(k for k,v in fields)
                by_prefix[prefix][tuple(target for _,target,_,_ in rows)] += 1
    require(files==lock["files"] and root(sorted(ids))==lock["roster" if dev else "test_roster"],
            "source inventory")
    require(totals["all"]["calls"]==(7666 if dev else 13239),"action count")
    return dict(dialogues=len(ids),cases=totals,structure=extra,types="str",
        distinct_prefixes=len(by_prefix),conflicts=sum(len(v)>1 for v in by_prefix.values()),
        forced_errors=sum(sum(v.values())-max(v.values()) for v in by_prefix.values()))


def run(repo):
    keys,choices,meta = learn(repo)
    return dict(training=meta,dev=evaluate(repo,"dev",keys,choices),
                test=evaluate(repo,"test",keys,choices))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
