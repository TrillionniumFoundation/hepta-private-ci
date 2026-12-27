"""A fresh, deterministic set of 512 requests, disjoint at the exact-text level."""
from hashlib import sha256
from itertools import permutations
from math import factorial
import json

from ballot_inputs import digest
from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples
from route_panel import fresh,novel,pairs,questions

PIN = "55f92536e072d6c6237120d5cd6e3d7c48e8a4c3ff329f5a98419b10daee161a"


def bonus():
    data = (BASE/"ballot_words.json").read_bytes()
    require(sha256(data).hexdigest()==PIN,"words")
    specs = json.loads(data)
    rows = []
    for name,template,sep,phrases in specs:
        for n in range(1,5):
            for order in permutations(range(4),n):
                text = template.format(sep.join(phrases[a] for a in order))
                rows.append((name,text,"".join(LETTERS[a] for a in sorted(order))))
    return rows


def weight(goal):
    return 24//factorial(len(goal))


def lock():
    first,second = pairs()
    prior = list(examples())+questions()+novel()+fresh()+first+second
    texts = {q for k,q,g in prior}
    rows = bonus()
    observed = {q for k,q,g in rows}
    require(len(texts)==4238 and len(observed)==len(rows)==512 and not observed&texts,"overlap")
    require(len(set(name for name,q,g in rows))==8,"groups")
    counts = {}
    for k,q,g in rows:
        counts[g] = counts.get(g,0)+weight(g)
    require(len(counts)==15 and set(counts.values())=={192},"balance")
    return dict(n=len(rows),prompts=digest(rows),prior=digest(prior),terms=PIN,weight=sum(counts.values()))


if __name__=="__main__":
    print(body(lock()).decode())
