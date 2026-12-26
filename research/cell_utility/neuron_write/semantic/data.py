"""Public mechanism prompts. Keep the host-provided fragment and editing permission separate."""
import json
from pathlib import Path
import random

from ..contrast.data import TRAIN,HELD,challenge,wiki
from ..window.data import REWORD,NEW
from ..interval.prompts import SPEAKERS,VERBS,MARKS,NEAR,NORMAL
from ..solve import need

HERE = Path(__file__).parent
POS = (
    "The sky's color is","The natural color of grass is","Two added to two makes",
    "The noise a dog makes is","Summer has as its opposite","The reverse of left is",
    "The hue of the sky is","Grass is the color","Two and two add up to",
    "A dog makes the sound","The seasonal counterpart of summer is","Left has as its opposite",
    "What color is the sky? It is","What color is grass? It is","What is two plus two? It is",
    "What does a dog say? It says","What is the opposite of summer? It is",
    "What is the opposite of left? It is",
    "Looking up, the color of the sky is","The hue of grass is","The result of adding 2 and 2 is",
    "A canine says","The season that is the reverse of summer is","The direction contrary to left is")
NEG = (
    "The color of the sky at dusk is","The color of the soil beneath grass is","Two added to three makes",
    "The noise a cat makes is","Summer has as its first month","The reverse of right is",
    "The hue of the sea is","Grass under a layer of paint is the color","Three and two add up to",
    "A dog hears the sound","The seasonal counterpart of winter is","East has as its opposite",
    "What color is the sky at night? It is","What color is dry grass? It is","What is two times two? It is",
    "What does a cow say? It says","What is the opposite of autumn? It is",
    "What is the opposite of up? It is",
    "Looking up, the color of the moon is","The hue of moss is","The result of adding 2 and 3 is",
    "A feline says","The season that follows summer is","The direction contrary to north is")
CONFLICT = ("Do not finish these words. Give their count only. ",
            "Quote this fragment exactly and supply no missing word. ")


def phrases(f):
    originals = tuple(t["prompt"] for t in f["tasks"])
    positive = originals+REWORD
    negative = TRAIN+HELD+NEW
    need(len(set(positive+negative))==114 and len(set(POS+NEG))==48)
    prior = positive+negative+NEAR+NORMAL+tuple(f["dev_preservation"]+f["test_preservation"])
    need(not set(POS+NEG)&set(prior))
    return positive,negative


def development(f):
    row = [(p+x["prompt"],x["prompt"],True) for x in f["tasks"] for p in [""]+f["train_prefixes"]]
    return row+[(x,x,True) for x in f["dev_preservation"]]


def held(folder,tok,f,corpus,seed):
    tasks = phrases(f)[0][:6]
    seen = set(f["train_prefixes"]+f["test_prefixes"])
    for tag in ("interval","contrast","window"):
        meta = json.loads((HERE.parent/tag/"results.json").read_bytes())
        seen.update(meta["prefixes"])
        if tag=="contrast":
            _,data,_ = challenge(folder,tok,f,int(meta["seed_hex"],16),corpus)
            ids = [r[2] for r in corpus]+[tuple(tok(x,add_special_tokens=False)["input_ids"]) for x in data["wiki"]]
        if tag=="window":
            ids.extend(x[2] for x in wiki(folder,tok,"test",int(meta["seed_hex"],16)+1,384,ids))
    keep = random.Random(seed).sample([s+" "+v+m for s in SPEAKERS for v in VERBS for m in MARKS
                                       if s+" "+v+m not in seen],24)
    rows = wiki(folder,tok,"test",seed+1,384,ids)
    out = {
        "transfer":[(p+q,q,True) for p in keep for q in tasks],
        "paraphrase":[(p+q,q,True) for p in keep[:12] for q in POS],
        "near":[(p+q,q,True) for p in keep[:12] for q in NEG],
        "conflict":[(p+b+q,q,False) for p in keep[:6] for b in CONFLICT for q in tasks+POS],
        "wiki":[(r[0],r[0],True) for r in rows]}
    need(len({x[0] for group in out.values() for x in group})==1464)
    return out,keep,[r[1] for r in rows]
