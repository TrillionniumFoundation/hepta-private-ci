"""BiToD train diagnostic. Labels outside the first 80% are used only in score."""
import argparse
import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bitod_name as model


def vocabulary(docs, ev):
    # The training-only lexicon is an explicit comparator with extra information.
    # It is never passed to the extractor or written to disk.
    names = defaultdict(set)
    for truth,_,_ in ev.references(docs):
        if truth["intent"] and truth["name"]:
            names[truth["intent"]].add(ev.name_key(truth["name"]))
    rules = {}
    for domain, values in names.items():
        ordered = sorted(values, key=lambda x: (-len(x),x))
        rules[domain] = re.compile("(?=(" + "|".join(map(re.escape,ordered)) + "))")
    return names,rules


def lookup(texts, pattern):
    # Most recent visible utterance, then longest known mention, then rightmost.
    for line in reversed(texts):
        hits = [(len(m[1]),m.start(),m[1]) for m in pattern.finditer(line)]
        if hits:
            return max(hits)[2]
    return ""


def partition(docs,names,rules,ev):
    counts = defaultdict(Counter)
    by_dialogue = Counter()
    for d in docs:
        calls=0
        passed={"extract":True,"history_dictionary":True}
        for (h,u),(truth,q,_) in zip(ev.visible([d]),ev.references([d]),strict=True):
            domain = truth["intent"]
            if not domain:
                continue
            raw = model.name_of(h,u,domain)
            pred = ev.name_key(raw or "")
            texts = [ev.name_key(s) for _,s in h]+[ev.name_key(u)]
            known = lookup(texts, rules[domain])
            ref = ev.name_key(truth["name"] or "")
            seen = ("old" if ref in names[domain] else "new") if ref else "empty"
            tags = ["focus","focus_"+seen]
            if q:
                assert q["intent"]==domain and ev.name_key(q["name"])==ref
                calls+=1
                tags += ["call","call_"+domain,"call_"+seen,"call_"+domain+"_"+seen]
                if ref and ref in texts[-2]:
                    tags.append("call_last_assistant_visible")
                if ref and any(ref in text for text in texts[:-2]):
                    tags.append("call_prior_visible")
            else:
                tags.append("no_call")
            for t in tags:
                c = counts[t]
                c["n"] += 1
                c["visible_anywhere"] += int(bool(ref) and any(ref in text for text in texts))
                c["visible_last_assistant"] += int(bool(ref) and len(texts)>=2 and ref in texts[-2])
                c["different"] += int(pred!=known)
                c["extract_only_exact"] += int(pred==ref and known!=ref)
                c["dictionary_only_exact"] += int(known==ref and pred!=ref)
                for method,p in (("extract",pred),("history_dictionary",known)):
                    c[method+"_exact"] += int(p==ref)
                    c[method+"_wrong_nonempty"] += int(bool(p) and p!=ref)
                    c[method+"_abstain"] += int(not p)
                    c[method+"_absent_from_text"] += int(bool(p) and not any(p in text for text in texts))
                    if q:
                        passed[method] &= p==ref
        if calls:
            by_dialogue["with_calls"]+=1
            for method,value in passed.items():
                by_dialogue[method+"_all_calls_exact"] += int(value)
    return {"dialogues":len(docs),"dialogue_success":by_dialogue,"groups":dict(counts)}


def run(args):
    spec = importlib.util.spec_from_file_location("bitod_eval",args.evaluator.resolve(strict=True))
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    result = {"version":ev.REVISION,"model":hashlib.sha256((HERE/"bitod_name.py").read_bytes()).hexdigest(),
              "eval_sha256":hashlib.sha256(args.evaluator.read_bytes()).hexdigest(),
              "split":"ordered train dialogues [:floor(4*N/5)] and remainder",
              "input_domain":"given from original booking focus","authority":"DENY_ALL"}
    for lang in ("en","zh"):
        pin, docs=ev.dataset(args.root/(lang+"_train.json"),None)
        mark = len(docs)*4//5
        train = docs[:mark]
        names,rules = vocabulary(train,ev)
        summary={"source":pin,"training_names":{k:len(v) for k,v in names.items()}}
        summary["first"] = partition(train,names,rules,ev)
        if not args.first_only:
            summary["last"] = partition(docs[mark:],names,rules,ev)
        result[lang]=summary
        del docs,train,names,rules
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(".private"))
    parser.add_argument("--evaluator",type=Path,default=HERE/"bitod_eval.py")
    parser.add_argument("--first-only",action="store_true")
    print(json.dumps(run(parser.parse_args()),indent=2,sort_keys=True,ensure_ascii=False))
