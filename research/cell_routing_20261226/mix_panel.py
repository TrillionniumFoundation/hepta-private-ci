"""Held compositions of existing public synthetic terms. No hidden model data."""
from hashlib import sha256
from itertools import combinations,product
import json
from pathlib import Path
import sys

from circuit_panel import questions
from four_build import VOCAB
from open_decoder import body,require
from open_tasks import TRAIN,LETTERS,examples,extract,features


def novel():
    out = []
    for i,(template,_) in enumerate(TRAIN):
        for width in (3,4):
            for tools in combinations(range(4),width):
                for terms in product(range(4),repeat=width):
                    phrases = [TRAIN[k][1][j] for k,j in zip(terms,tools,strict=True)]
                    out.append((i,template.format(" and ".join(phrases)),"".join(LETTERS[j] for j in tools)))
    return out


def overlap(items):
    old = {s for p,s,g in list(examples())+questions()}
    texts = {s for p,s,g in items}
    return [len(items),len(texts),len(texts&old)]


def make(folder):
    items = novel()
    vocab,_ = features(list(examples()))
    require(sha256(body(vocab)).hexdigest()==VOCAB,"profile")
    records = []
    for i in range(4):
        train = json.loads((folder/f"input_{i}.json").read_bytes())
        out = []
        for k,s,g in items:
            tokens = extract(s)
            out.append(1+sum(2<<j for j,v in enumerate(vocab[i::4]) if v in tokens))
        records.append(dict(view=i,base=train,catalog=sha256(body(items)).hexdigest(),queries=out))
    return records


if __name__=="__main__":
    src,dest = map(Path,sys.argv[1:])
    packets = make(src)
    print(packets[0]["catalog"],overlap(novel()))
    dest.mkdir(mode=0o700)
    for j,p in enumerate(packets):
        (dest/f"mix_{j}.json").write_bytes(body(p)+b"\n")
