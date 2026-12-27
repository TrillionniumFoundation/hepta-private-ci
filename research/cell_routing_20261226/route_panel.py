"""Frozen threshold first, then an exactly paired test without reusing earlier text."""
from itertools import permutations
from hashlib import sha256
import json

from circuit_panel import questions
from mix_panel import novel
from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples
from route_policy import calibrate,support,vocab
from transfer_inputs import digest,fresh

PIN = "92f8d841b20d333633190313820aa49d3c452ee984ccef8e2608e3405d06b0db"


def read(name):
    return json.loads((BASE/name).read_bytes())


def locked():
    lock = read("route_lock.json")
    require(body(calibrate(read("route_choices.json")))==body(lock) and lock["thresholds"]==dict(
            priced=43,accuracy=43,robust=45,half=50,lexical=0,semantic=101),"routing rule")
    return lock


def pairs():
    locked()
    raw = (BASE/"route_spec.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"templates")
    spec = json.loads(raw)
    first = []
    for lang,frame,link,names in spec["patterns"]:
        for size in range(1,5):
            for order in permutations(range(4),size):
                t = frame.format(link.join(names[i] for i in order))
                first.append((lang,t,"".join(LETTERS[u] for u in sorted(order))))
    second = [(k,spec["comment"]+t,g) for k,t,g in first]
    old = {t for k,t,g in list(examples())+questions()+novel()+fresh()}
    all_inputs = {t for k,t,g in first+second}
    require(len(old)==3214 and len(all_inputs)==len(first+second)==1024 and not old&all_inputs,"overlap")
    return first,second


def stamp():
    a,b = pairs()
    terms = vocab()
    scores = [support(t,terms) for k,t,g in a+b]
    return dict(n=len(a+b),text=digest(a+b),lookup=digest(scores),spec=PIN,
                calibration=digest(locked()),profile=digest(sorted(terms)))


if __name__=="__main__":
    print(body(stamp()).decode())
