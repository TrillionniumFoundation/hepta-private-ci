"""A finite partially observed desk, with no access to the future on a model step."""
from collections import Counter
from hashlib import sha256
from itertools import permutations,product
import json

from open_decoder import BASE,body,require
from three_panel import TEACHERS,digest

LETTERS = "ABCDE"
COLORS = ("green","blue")
UNITS = 1<<16
PIN = "18bd2268d4fe33dab782a765e246ca4795c46186b2236349c54897cf371cec04"
SYSTEM = """Select one action for a service desk. The active color tells you which row to follow. Ignore the other row.
A = retrieve an order or purchase
B = inspect a product or item
C = read the user account or profile
D = perform arithmetic with a calculator
E = stop and finish
Reply with only the single uppercase action letter."""
PANELS = ("train","length","novel")
SIZES = (768,576,576)


def vocab():
    raw = (BASE/"desk_words.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"phrase manifest")
    rows = json.loads(raw)
    require(len(rows)==12 and len({r[0] for r in rows})==12 and
            all(len(r)==6 and len(set(r))==6 for r in rows),"styles")
    return tuple(tuple(row[1:]) for row in rows)


WORDS = vocab()
CARDS = [(f,c,x,y) for f in range(12) for c in range(2) for x,y in permutations(range(5),2)]
VISIBLE = [(COLORS[c],WORDS[f][x],WORDS[f][y]) for f,c,x,y in CARDS]
LOOKUP = {v:j for j,v in enumerate(VISIBLE)}
ACTION = [v[2+v[1]] for v in CARDS]
require(len(LOOKUP)==480,"state identities")


def message(card):
    color,a,b = card
    return f"Active color: {color}\nGreen row: {a}\nBlue row: {b}\nAction letter?"


def prompt(key,user):
    require(key in TEACHERS and "<|" not in user,"prompt")
    text = ("<|im_start|>system\n"+SYSTEM+"<|im_end|>\n"+
            "<|im_start|>user\n"+user+"<|im_end|>\n<|im_start|>assistant\n")
    return text+("<think>\n\n</think>\n\n" if key=="q" else "")


def prompts():
    return [message(c) for c in VISIBLE]


def route(style,order,offset,color):
    states = []
    for i,action in enumerate((*order,4)):
        side = (color+i)%2
        other = (action+1+(offset+i)%4)%5
        pair = (other,action) if side else (action,other)
        states.append(LOOKUP[(COLORS[side],*(WORDS[style][j] for j in pair))])
    require([ACTION[j] for j in states]==[*order,4],"environment")
    return states


def episodes(panel):
    require(panel in PANELS,"panel")
    fitting = panel=="train"
    families = range(6,12) if panel=="novel" else range(6)
    for n in ((1,2) if fitting else (3,4)):
        for order in permutations(range(4),n):
            for offset in (range(4) if fitting else [None]):
                for c,f in product(range(2),families):
                    yield route(f,order,offset if fitting else f%4,c)


def inventory():
    panels = {}
    records = set()
    for panel,n in zip(PANELS,SIZES,strict=True):
        paths = list(episodes(panel))
        require(len(paths)==n and len(set(map(tuple,paths)))==n and
                not any(tuple(t) in records for t in paths),"distinct paths")
        records.update(map(tuple,paths))
        entry = Counter(t[0] for t in paths)
        if panel!="train":
            require(len(entry)==48 and set(entry.values())=={12} and
                    all(len({tuple(ACTION[z] for z in t) for t in paths if t[0]==j})==12
                        for j in entry),"same start")
        panels[panel] = dict(count=n,visible=sum(map(len,paths)),first=len(entry),
                             reached=len({i for t in paths for i in t}),source=digest(paths))
    return dict(mission=PIN,cards=digest(VISIBLE),panels=panels,scale=UNITS,
                prompts={k:digest([prompt(k,v) for v in prompts()]) for k in TEACHERS},
                system=digest(SYSTEM))


def stamp():
    raw = (BASE/"desk_catalog.json").read_bytes()
    require(body(inventory())+b"\n"==raw,"catalog")
    return sha256(raw).hexdigest()


def attempt(bank,episode):
    # Offline comparator. Only used outside the SDK decision function.
    actions = []
    for j in episode:
        a = bank[j]
        require(type(a) is int and 0<=a<5,"invalid action")
        actions.append(a)
        if a!=ACTION[j]:
            return actions,False
    return actions,True


if __name__=="__main__":
    print(body(inventory()).decode())
