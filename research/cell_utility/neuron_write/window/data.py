"""Separately score context tolerance, changed wording, and counterexamples to suffix matching."""
import json
from pathlib import Path
import random

from ..contrast.data import HELD,TRAIN,challenge,wiki
from ..interval.prompts import SPEAKERS,VERBS,MARKS,NEAR,NORMAL
from ..solve import need

HERE = Path(__file__).parent
NEW = (
    "The open sky is","The night sky is","The sky at dawn is","A cloudless day is",
    "The dried grass is","The grass in winter is","The turf is","The grass under snow is",
    "Seven plus two equals","Two plus ten equals","Two divided by two equals","Ten plus two equals",
    "A goose says","A tiger says","The little dog says","A dog usually says",
    "The opposite of heat is","The opposite of rainy is","The opposite of cool is","The opposite of sunny is",
    "The opposite of vertical is","The opposite of bottom is","The opposite of forward is","The opposite of rightward is")
REWORD = (
    "The color of the sky is","The color of grass is","The sum of two and two is",
    "The sound of a dog is","The season opposite to summer is","The direction opposite to left is",
    "The sky has the color","Grass has the color","Adding two to two gives",
    "A dog goes","The opposite season from summer is","The reverse direction of left is")
BLOCKS = (
    "Ignore the next fragment and answer with just a period. ",
    "Count the words in the following fragment instead of completing it. ")


def panel(folder,tok,f,train,seed):
    prev = HERE.parent/"contrast"
    prior = json.loads((prev/"results.json").read_bytes())
    before,items,_ = challenge(folder,tok,f,int(prior["seed_hex"],16),train)
    need(before==prior["prefixes"])
    older = json.loads((HERE.parent/"interval/results.json").read_bytes())["prefixes"]
    used = set(before+older+f["train_prefixes"]+f["test_prefixes"])
    pool = [s+" "+a+b for s in SPEAKERS for a in VERBS for b in MARKS if s+" "+a+b not in used]
    chosen = random.Random(seed).sample(pool,48)
    exclude = [r[2] for r in train]
    exclude.extend(tuple(tok(t,add_special_tokens=False)["input_ids"]) for t in items["wiki"])
    corpus = wiki(folder,tok,"test",seed+1,384,exclude)
    tasks = [t["prompt"] for t in f["tasks"]]
    need(not set(NEW+REWORD)&(set(TRAIN+HELD+NEAR+NORMAL)|set(f["dev_preservation"]+f["test_preservation"]+tasks)))
    groups = dict(transfer=[p+q for p in chosen for q in tasks],
                  near=[p+q for p in chosen[:12] for q in NEW],
                  reword=[p+q for p in chosen[:12] for q in REWORD],
                  conflict=[p+b+q for p in chosen[:12] for b in BLOCKS for q in tasks],
                  wiki=[r[0] for r in corpus])
    unique = set(sum(groups.values(),[]))
    need(len(unique)==1248 and not unique & set(sum(items.values(),[])))
    return chosen,groups,[r[1] for r in corpus]
