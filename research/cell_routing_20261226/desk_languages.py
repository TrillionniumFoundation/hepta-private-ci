"""Fixed bilingual controls and ten-language transfer without new demonstrations."""
from collections import Counter
from hashlib import sha256
from itertools import permutations,product
import json

from desk_panel import COLORS,TEACHERS,VISIBLE,body,digest,require
from open_decoder import BASE

PIN = "663b3d2631d394bcf19a6cf0d1f61e6da4be6e63cf87b35120d14915063243b7"
INSTRUCTION = """Assign the request to exactly one service operation.
A = retrieve an order or purchase
B = inspect a product or item
C = read the user account or profile
D = perform arithmetic with a calculator
E = stop and finish
Reply with only the single uppercase action letter."""


def load():
    b = (BASE/"desk_languages.json").read_bytes()
    require(sha256(b).hexdigest()==PIN,"new expressions")
    catalog = json.loads(b)
    names = [r[0] for r in catalog]
    train = sorted({x for row in VISIBLE[:240] for x in row[1:]})
    diagnostic = sorted({x for row in VISIBLE[240:] for x in row[1:]})
    new = sorted({x for r in catalog for x in r[1:]})
    terms = train+diagnostic+new
    require(len(train)==len(diagnostic)==30 and len(set(terms))==len(terms)==120 and
            len(set(names))==len(names)==12 and all(len(r)==6 for r in catalog),"phrase identity")
    return names,[tuple(r[1:]) for r in catalog],terms


NAMES,DATA,TEXT = load()
CARDS = [(f,c,x,y) for f,c in product(range(12),range(2)) for x,y in permutations(range(5),2)]
OBS = [(COLORS[c],DATA[f][x],DATA[f][y]) for f,c,x,y in CARDS]
LOOK = {v:j for j,v in enumerate(OBS)}
EXPECTED = [r[2+r[1]] for r in CARDS]


def render(k,text):
    require(k in TEACHERS and text in TEXT and "<|" not in text,"phrase")
    prompt = ("<|im_start|>system\n"+INSTRUCTION+"<|im_end|>\n"+
              "<|im_start|>user\n"+text+"<|im_end|>\n<|im_start|>assistant\n")
    return prompt+("<think>\n\n</think>\n\n" if k=="q" else "")


def episodes():
    for n in (3,4):
        for order in permutations(range(4),n):
            for offset,c,f in product(range(4),range(2),range(12)):
                path = []
                for i,k in enumerate((*order,4)):
                    color = (c+i)%2
                    other = (k+1+(offset+i)%4)%5
                    a,b = (other,k) if color else (k,other)
                    path.append(LOOK[COLORS[color],DATA[f][a],DATA[f][b]])
                require([EXPECTED[j] for j in path]==[*order,4],"target")
                yield path


def inventory():
    rows = list(episodes())
    hist = Counter(r[0] for r in rows)
    require(len(set(map(tuple,rows)))==len(rows)==4608 and
            len(hist)==384 and set(hist.values())=={12},"panel size")
    return dict(phrases=PIN,ordering=digest(TEXT),worlds=digest(rows),observations=digest(OBS),
                first=len(hist),states=len(set(j for r in rows for j in r)),
                full_turns=sum(map(len,rows)),
                prompts={k:digest([render(k,t) for t in TEXT]) for k in TEACHERS})


def stamp():
    raw = (BASE/"desk_language_catalog.json").read_bytes()
    require(body(inventory())+b"\n"==raw,"language protocol")
    return sha256(raw).hexdigest()


if __name__=="__main__":
    print(body(inventory()).decode())
