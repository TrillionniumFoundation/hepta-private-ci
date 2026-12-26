"""Visible histories plus the full catalogue. No live hosts or service invocations."""
from collections import Counter
import json
from pathlib import Path
import numpy as np

from prefix import Q,root
from ...score import decide
from ..model import events,SCHEMA
from ..selection.fit import fit,views,COLUMNS,require,signed
from ..selection.preserve import guard,provider
from ..arguments.copying import Context,walk,calls,norm
from ..arguments.values import literal,predict,train

HERE = Path(__file__).resolve().parent
RULES = ("required","all","recent","support")
VALUES = ("primary","literal")


def catalogue(repo):
    raw = events.git(repo,"cat-file","blob",SCHEMA["dev"])
    result = {}
    for service in json.loads(raw):
        for a in service["intents"]:
            key = service["service_name"],a["name"]
            required = frozenset(a["required_slots"])
            optional = frozenset(a["optional_slots"])
            require(required.isdisjoint(optional) and key not in result,"key profile")
            result[key] = required,optional
    return result


def empirical(repo):
    lock = json.loads((HERE.parents[1]/"dialogue/frozen.json").read_bytes())
    keys = Counter()
    freq = Counter()
    seen = set()
    files = {}
    for file,sha,items in events.data(repo,"train"):
        files[file] = sha
        for item in items:
            for _,(_,name,fields) in walk(item,Counter()):
                freq[name] += 1
                for k,v in fields:
                    keys[name,k] += 1
                    seen.add((k,norm(v)))
    require(sum(freq.values())==50623 and files==lock["files"],"training support")
    return (keys,freq),seen


def prepare(repo):
    train_record,parts = fit(repo)
    require(root(train_record)==json.loads((HERE.parent/"selection/results.json").read_bytes())
            ["training"],"training")
    values,meta = train(repo)
    require(meta==json.loads((HERE.parent/"arguments/value_fit.json").read_bytes()),"arguments")
    support,seen = empirical(repo)
    cat = catalogue(repo)
    require(sorted(cat)==list(parts[1]),"catalogue")
    return parts,values,support,seen,cat


def prefixes(item):
    """Yield before reading this SYSTEM turn's annotation or response."""
    messages,prior = [],[]
    ready = False
    cut = 0
    for turn in item["turns"]:
        if turn["speaker"]=="USER":
            ready = True
        else:
            require(turn["speaker"]=="SYSTEM","role")
            if ready:
                yield Context(tuple(messages),tuple(prior),()),cut
            actions = tuple(calls(turn))
            if actions:
                prior.extend(actions)
                cut = len(messages)
            ready = False
        messages.append((turn["speaker"],turn["utterance"]))


def arguments(pair,hist,cut,values,support,cat):
    req,opt = cat[pair]
    keys,freq = support
    s,m = pair
    available = values[0]
    relevant = [norm(t) for role,t in hist.visible[cut:] if role=="USER"]
    recent = {k for k in opt if literal(relevant,available.get(k,{})) is not None}
    typical = {k for k in opt if freq[m] and 2*keys[m,k]>=freq[m]}
    sets = {"required":req,"all":req|opt,"recent":req|recent,"support":req|typical}
    choices = predict(hist,s,m,sorted(req|opt),values)
    return {(r,v):{k:choices[k][v] for k in sets[r]} for r in RULES for v in VALUES}


def predict_file(items,parts,values,support,cat):
    train_pairs,dev,maps,gate,heads = parts
    x,z,_,_,prev,groups,ids = views(items)
    scores = z[:,COLUMNS["transition"]]@heads["transition"]/Q
    known = {m for s,m in train_pairs}
    mask = np.array([m in known for s,m in dev])
    p = guard(scores@maps["C"],scores@maps["CM"],mask)
    q = provider(p,prev,dev,reject=False)
    call = decide(x@gate)
    require((call>=0).all() and (p>=0).all(),"unhandled tie")
    histories = [pair for item in items for pair in prefixes(item)]
    require(len(histories)==len(groups),"prefixes")
    result = []
    for (h,cut),c,i,j in zip(histories,call,p,q,strict=True):
        first = dev[i] if c else None
        second = dev[j] if c else None
        cache = {a:arguments(a,h,cut,values,support,cat)
                 for a in {first,second} if a is not None}
        result.append((h,{k:(a,cache.get(a)) for k,a in
                          [("guard",first),("previous",second)]}))
    signed.cache_clear()
    return result,groups,ids
