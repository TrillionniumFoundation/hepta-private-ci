"""Frozen symbolic candidates on the now-seen panel. No labels or options."""
import hashlib
import json
from pathlib import Path
from collections import Counter
import os
import re
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_symbolic import Solver,image
from quantity_symbolic.field import BASE,SIZE,NBITS

Q="56323a4812ff1de141549b579c54239d009a1098cdf5705e6c7837e65365e817"
PREVIOUS="84f297fe17259d90fdfb63fd037dbc976c8b23d5d2c67682cfe56d970f41906d"
PHYSICAL="81438ef00a36a91f1c56d6566580e25e741b8b3e1302afc4b02a896f2f096cdf"
ARMS=("symbolic","direct","no_set","no_sequence","no_coefficient","zero_rows","protect_prior")


def sha(raw):return hashlib.sha256(raw).hexdigest()

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()

def read(path,digest):
    data=path.read_bytes()
    if sha(data)!=digest:raise ValueError("digest")
    return data

def lock():
    raw=(D/"MODEL.sha256").read_bytes()
    for line in raw.decode().splitlines():
        digest,name=line.split()
        read(D/name,digest)
    return sha(raw)

def write_once(where,data):
    if not where.exists():
        with where.open("xb") as f:
            os.fchmod(f.fileno(),0o400)
            f.write(data)
    if where.read_bytes()!=data:raise ValueError("different record")


def main(work,dest,payload=None):
    if not __debug__:raise RuntimeError("assertions required")
    version=lock()
    room=work/"quantity_next"
    texts=json.loads(read(room/"heldout.json",Q))
    prior=json.loads(read(room/"first/entity_protected.json",PREVIOUS))
    assert type(texts) is list and len(texts)==len(prior)==272 and all(type(t) is str for t in texts)
    bits=image() if payload is None else read(payload,PHYSICAL)
    assert sha(bits)==PHYSICAL
    responses={a:[] for a in ARMS}
    stages=Counter()
    families=Counter()
    touched=set()
    touched_issued=set()
    flips=set()
    zero=Solver(bytes(SIZE))
    formula=Solver()
    tally=Counter()
    for q,before in zip(texts,prior,strict=True):
        engine=Solver(bits)
        item=engine.trace(q)
        value,family,state=item
        assert item==formula.trace(q)
        zh=bool(re.search("[一-龥]",q))
        if zh:
            assert before is None
            stages[state]+=1
            families[family]+=1
        else:assert value is None
        accessed={j for offset,length in engine.bank.access for j in range(offset,offset+length)}
        touched|=accessed
        if value is not None:
            touched_issued|=accessed
            tally["uses_encoded_cell" if accessed else "host_only"]+=1
            perturbed=False
            for i in accessed:
                edit=bytearray(bits)
                edit[i//8]^=1<<(i%8)
                result=Solver(bytes(edit)).answer(q)
                tally["single_bit_trials"]+=1
                if result!=value:
                    flips.add(i)
                    tally["different_nonempty" if result is not None else "withdrawn"]+=1
                    perturbed=True
            tally["with_sensitive_bit"]+=int(perturbed)
        res=[value,formula.answer(q),*[None if family==stop else value for stop in ("set","sequence","coefficient")],
             zero.answer(q),before if before is not None else value]
        for name,v in zip(ARMS,res,strict=True):responses[name].append(v)
    assert sum(families.values())==124
    report=dict(model=version,source=Q,previous=PREVIOUS,payload=sha(bits),recorded=272,
                zh_families=dict(families),zh_stages=dict(stages),
                response_activity={**tally,"read_bits":len(touched),"read_issued_bits":len(touched_issued),
                                   "distinct_sensitive_bits":len(flips),
                                   "sensitive_progression_bits":sum(i<BASE for i in flips),
                                   "sensitive_pascal_bits":sum(i>=BASE for i in flips)},
                arms={})
    dest.mkdir(mode=0o700,exist_ok=True)
    for name,values in responses.items():
        raw=encode(values)
        write_once(dest/(name+".json"),raw)
        report["arms"][name]=dict(sha256=sha(raw),issued=sum(x is not None for x in values))
    return report


if __name__=="__main__":
    work,output,*source=sys.argv[1:]
    if len(source)>1:raise ValueError
    print(json.dumps(main(Path(work),Path(output),Path(source[0]) if source else None),indent=2,sort_keys=True))
