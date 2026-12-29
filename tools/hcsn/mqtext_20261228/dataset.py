"""Restricted readers. Vocabulary and evaluation use disjoint field selections."""
from hashlib import sha256
import json
import random
import re
from pathlib import Path

CF='MQuAKE-CF-3k-v2.json'
TEMPORAL='MQuAKE-T.json'
COUNTS={CF:3000,TEMPORAL:1868}
ORIGIN=re.compile(rb'^    "orig"\s*:\s*{\s*$')
WANTED=re.compile(rb'^      "(triples|triples_labeled)"\s*:\s*(\[.*)$')
QUESTIONS=re.compile(rb'^    "questions?"\s*:\s*([\["].*)$')


def check(value,reason):
    if not value:
        raise ValueError(reason)


def array(first,stream):
    buf=bytearray(first)
    while True:
        try:
            arr=json.loads(buf.rstrip().removesuffix(b','))
            check(type(arr) is list,'array')
            return arr
        except json.JSONDecodeError:
            line=next(stream)
            buf.extend(line)
            check(len(buf)<100000,'array too long')


def records(file, *, split):
    # Pinned pretty-printed sources. No other values, even aliases or requested
    # modifications, are decoded. Vocabulary mode never decodes a question.
    check(split in ('dev','vocab','heldout'),'explicit reading mode')
    vocab=split=='vocab'
    limit=200 if split=='dev' else None
    if split=='dev':
        check(Path(file).name==CF,'development file')
    count=0
    with Path(file).open('rb') as stream:
        inside=False
        found={}
        for line in stream:
            if not inside:
                if ORIGIN.match(line):
                    inside=True
                elif not vocab and (m:=QUESTIONS.match(line)):
                    data=m.group(1)
                    found['questions']=([json.loads(data.rstrip().removesuffix(b','))]
                                        if data.startswith(b'"') else array(data,stream))
                continue
            if line.startswith(b'    }'):
                inside=False
                required={'triples','triples_labeled' if vocab else 'questions'}
                check(set(found)==required,'field schema')
                yield found
                found={}
                count+=1
                if limit is not None and count==limit:
                    return
            elif m:=WANTED.match(line):
                name=m.group(1).decode('ascii')
                if name=='triples' or vocab:
                    found[name]=array(m.group(2),stream)
    check(not inside and not found and count==COUNTS[Path(file).name],'file extent')


def vocabulary(folder):
    # Keep only individual (name, ID) pairs. Source, role, order, counts,
    # connected triples, case identifiers and examples are not in the product.
    entities,relations=set(),set()
    for name in (CF,TEMPORAL):
        for fields in records(folder/name,split='vocab'):
            for ids,labels in zip(fields['triples'],fields['triples_labeled'],strict=True):
                check(len(ids)==len(labels)==3,'triple width')
                for col in (0,1,2):
                    ident,label=ids[col],labels[col]
                    check(type(ident) is str and type(label) is str,'individual label')
                    (relations if col==1 else entities).add((label,ident))
    rng=random.Random(2077277)
    output=[]
    for items in (entities,relations):
        rows=sorted(items)
        rng.shuffle(rows)
        output.append(rows)
    return tuple(output)


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()
