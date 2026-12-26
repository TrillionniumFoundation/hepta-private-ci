"""Explore the observed E gap without retraining or revising the registered decisions."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

from sense_prepare import HERE,check,digest
from shift_score import CASES,FIXED,SPEC
from trace_source import rows

PREVIOUS = "4573ff890eecf358e5279f29c7041f37d5921a35e5e7323c4ebe221050b65b72"


def analyze(sequence,block,domain,ref):
    c = Counter(dict(corrected=0,dropped=0,wrong_mode=0,different_reply=0))
    bins = defaultdict(Counter)
    contexts = defaultdict(Counter)
    blocks = defaultdict(Counter)
    states = defaultdict(Counter)
    flags = []
    choices = ("pair","top")
    for j,(name,a,picks,y) in enumerate(sequence):
        score = {k:int(a[k]==y) for k in a}
        single = name==domain
        side = choices[single]
        past = flags[-64:]
        key = (len(past),sum(past))
        contexts[name].update(score)
        blocks[j//block].update(score)
        states[key].update(score)
        c["p_or_t"] += max(score[k] for k in choices)
        c["all_fixed"] += max(score[k] for k in FIXED)
        c["immediate"] += score[side]
        c["actual"] += score["shift"]
        c["wrong_mode"] += picks[0]!=single
        c["different_reply"] += a["shift"]!=a[side]
        gap = score[side]-score["shift"]
        c["corrected"] += gap>0
        c["dropped"] += gap<0
        label = (j%block)//16
        bins[label].update(dict(rows=1,offset=gap,wrong_mode=int(picks[0]!=single)))
        flags.append(int(len(a["base"])>1))
    check(c["actual"]==ref["shift"]["hits"],"main link")
    check(c["immediate"]-c["actual"]==c["corrected"]-c["dropped"],"lost and gained")
    def hindsight(groups,menu):
        return sum(max(bucket[k] for k in menu) for bucket in groups.values())
    return dict(tallies=dict(c),bins={k:dict(v) for k,v in bins.items()},
                context_pair=hindsight(contexts,choices),block_pair=hindsight(blocks,choices),
                context_all=hindsight(contexts,FIXED),block_all=hindsight(blocks,FIXED),
                window_states=len(states),window_pair=hindsight(states,choices),window_all=hindsight(states,FIXED))


def run(root):
    check(digest(HERE/"shift_score.json")==PREVIOUS and digest(HERE/"shift_source.json")==SPEC,"E reports")
    prior = json.loads((HERE/"shift_score.json").read_bytes())["domains"]
    truth = {}
    for key,spec in json.loads((HERE/"shift_source.json").read_bytes())["domains"].items():
        p = root/key/"judge"/"items"
        check(digest(p)==spec["judge"],"answers")
        truth[key] = [frozenset(y) for _,y in rows(p)]
    summary = {}
    for domain,ticket in CASES.items():
        p = HERE/("shift_"+domain+"_orders.json")
        check(digest(p)==ticket,"frozen")
        dest = summary[domain] = {}
        for k,t in json.loads(p.read_bytes())["streams"].items():
            if t["block"] is None:
                continue
            source = root/("orders_"+domain)/k
            check(digest(source)==t["file"],"actions")
            seq = [(name,{q:frozenset(a) for q,a in answers.items()},m,truth[name][i])
                   for _,name,i,answers,m in rows(source)]
            dest[k] = analyze(seq,t["block"],domain,prior[domain][k]["metrics"]["all"])
    return dict(code=digest(Path(__file__)),results=summary,prior=PREVIOUS)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
