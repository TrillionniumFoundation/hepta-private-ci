"""Commit the full new stream and four-choice prompts before the opening of either outcome."""
from hashlib import sha256
from itertools import permutations
import json

from ballot_inputs import SYSTEM,UNITS,confirm,digest,message,question
from ballot_panel import bonus
from open_decoder import BASE,body,require
from open_tasks import LETTERS,examples
from route_panel import fresh,novel,pairs,questions

PIN = "0cf40cdce38d0664e13e2ca822a0f75175483efb74c04ac51dd7a38265cb2597"
TEACHERS = ("s","q","m")
ARMS = ("tool","raw","double")
N = 128


def streams():
    raw = (BASE/"three_words.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"template pin")
    data = json.loads(raw)
    result = []
    for split,maxwidth in (("train",2),("held",4)):
        pack = []
        for name,pattern,glue,phrases in data[split]:
            for n in range(1,maxwidth+1):
                for order in permutations(range(4),n):
                    text = pattern.format(glue.join(phrases[j] for j in order))
                    goal = "".join(LETTERS[j] for j in sorted(order))
                    pack.append((name,text,goal))
        require(len(pack)==(N if split=="train" else 512) and len(set(k for k,t,g in pack))==8,
                "group count")
        result.append(pack)
    return result


def prompt(key,user):
    require(key in TEACHERS,"model")
    # Qwen2.5 and SmolLM2 use the same outer delimiters for this two-message dialogue.
    # Each literal string must also match that model's pinned template at inference time.
    return message("s" if key=="m" else key,user)


def queries():
    train,held = streams()
    return [t for k,t,g in list(examples())[:64]+train+held]


def prompts():
    for text in queries():
        for j in range(4):
            yield question(text,j,0)


def register():
    confirm()
    a,b = pairs()
    old = list(examples())+questions()+novel()+fresh()+a+b+bonus()
    history = {t for k,t,g in old}
    train,held = streams()
    texts = {t for k,t,g in train+held}
    require(len(texts)==640 and len(history)==4750 and not history&texts,"overlap")
    groups = [digest(train),digest(held)]
    return dict(archive=digest(old),streams=groups,templates=PIN,
                text=digest(queries()),positions=4*len(queries()),units=UNITS,
                models={k:digest([prompt(k,q) for q in prompts()]) for k in TEACHERS})


def stamp():
    raw = (BASE/"three_catalog.json").read_bytes()
    require(body(register())+b"\n"==raw,"registration")
    return sha256(raw).hexdigest()


def choose(before,x,mode):
    require(mode in ARMS and len(x)==len(before)==4 and
            all(type(c) is int and abs(c)<2**32 for c in x) and
            all(type(c) is int and abs(c)<2**38 for c in before),"score")
    m = [64*a-b for a,b in zip(x,before,strict=True)]
    if mode=="raw":
        m = x
    if mode=="double":
        m = [4*a-sum(m) for a in m]
        require(sum(m)==0,"centering")
    return "".join(t for v,t in zip(m,LETTERS[:4],strict=True) if v>0)


if __name__=="__main__":
    print(body(register()).decode())
