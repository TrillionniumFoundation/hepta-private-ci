"""Two disjoint contrast pools, fixed corpus identities, no text in the resulting receipts."""
from hashlib import sha256
import json
from pathlib import Path
import random

from ..interval.prompts import SPEAKERS, VERBS, MARKS, NEAR, NORMAL

DIGEST = {
    "train":"d449e4e010cf2ee3c95e71974c4cc1fbf0ab3d010d52ad0feabd2029ad2fbc9b",
    "test":"9ddac7855e14914d1f3bd0c564d32509eab2b4861b47d9efe738bdd868596943",
}
TRAIN = (
    "The lake is","The air is","The sky today is","The roof is","The ceiling is","The moon is",
    "The road is","The window is","The lawn is","The tree is","The sand is","The sea is",
    "The river is","The soil is","The hill is","The moss is",
    "One plus three equals","Three plus three equals","Two plus four equals","Four plus two equals",
    "Six plus two equals","Two times two equals","Four minus three equals","Five plus one equals",
    "A cow says","A sheep says","A horse says","A duck says","A frog says","A mouse says",
    "A boy says","A man says",
    "The opposite of cold is","The opposite of warm is","The opposite of day is",
    "The opposite of small is","The opposite of night is","The opposite of dry is",
    "The opposite of light is","The opposite of short is","The opposite of south is",
    "The opposite of west is","The opposite of front is","The opposite of near is",
    "The opposite of long is","The opposite of inside is","The opposite of high is","The opposite of low is")
HELD = (
    "The horizon is","The sky in the morning is","The rainbow is","The sun is",
    "The meadow is","The garden is","The grass after rain is","The mountain is",
    "Three plus one equals","One plus two equals","Two plus six equals","Two plus seven equals",
    "A fox says","A lion says","A wolf says","A rooster says",
    "The opposite of good is","The opposite of autumn is","The opposite of deep is","The opposite of soft is",
    "The opposite of bad is","The opposite of down is","The opposite of back is","The opposite of top is")


def wiki(folder,tok,split,seed,n,exclude=()):
    raw = (folder/(split+".json")).read_bytes()
    if sha256(raw).hexdigest()!=DIGEST[split]:
        raise ValueError("unverified corpus")
    rng = random.Random(seed)
    rows = json.loads(raw)
    rng.shuffle(rows)
    items,seen = [],set(exclude)
    for line in rows:
        text = line.strip()
        if len(text)<128 or text.startswith("="):
            continue
        ids = tok(text,add_special_tokens=False,verbose=False)["input_ids"]
        if len(ids)<25:
            continue
        start = rng.randrange(len(ids)-24)
        prefix = ids[start:start+24]
        prompt = tok.decode(prefix,clean_up_tokenization_spaces=False)
        if tuple(prefix) in seen or tok(prompt,add_special_tokens=False)["input_ids"]!=prefix:
            continue
        seen.add(tuple(prefix))
        items.append((prompt,ids[start+24],tuple(prefix)))
        if len(items)==n:
            return items
    raise ValueError("not enough different contexts")


def training(folder,tok,f):
    rows = [p+s for p in [""]+f["train_prefixes"] for s in TRAIN]
    if len(set(rows))!=192:
        raise ValueError("contrast set")
    return rows,wiki(folder,tok,"train",2026122517,128)


def challenge(folder,tok,f,seed,training_examples):
    old = json.loads((Path(__file__).parent.parent/"interval/results.json").read_bytes())["prefixes"]
    choices = [a+" "+b+c for a in SPEAKERS for b in VERBS for c in MARKS if a+" "+b+c not in old]
    selected = random.Random(seed).sample(choices,48)
    if set(selected)&(set(old)|set(f["train_prefixes"])|set(f["test_prefixes"])):
        raise ValueError("prefix overlap")
    other = set(TRAIN)|set(NEAR)|set(NORMAL)|set(f["dev_preservation"]+f["test_preservation"])
    if set(HELD)&other or len(set(HELD))!=24 or set(TRAIN)&(set(NEAR)|set(NORMAL)|set(f["dev_preservation"]+f["test_preservation"])):
        raise ValueError("near overlap")
    wiki_test = wiki(folder,tok,"test",seed+1,384,[row[2] for row in training_examples])
    tasks = [t["prompt"] for t in f["tasks"]]
    groups = dict(transfer=[p+t for p in selected for t in tasks],
                  near=[p+t for p in selected[:12] for t in HELD],
                  wiki=[item[0] for item in wiki_test],
                  old_near=[p+t for p in old[:12] for t in NEAR],
                  old_normal=[p+t for p in old[:12] for t in NORMAL])
    all_texts = sum(groups.values(),[])
    if len(set(all_texts))!=len(all_texts):
        raise ValueError("repeated prompts")
    return selected,groups,[item[1] for item in wiki_test]
