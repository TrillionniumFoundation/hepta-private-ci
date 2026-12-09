"""Build group-isolated folds before reading any outcome."""
import csv
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def token(purpose,value):
    return sha256(("hepta-natural-county-"+purpose+"-v1|"+value).encode()).hexdigest()
def build(path):
    groups=defaultdict(list)
    with path.open() as f:
        for row in csv.DictReader(f,delimiter="\t"):
            ident=row["id"].zfill(5)
            assert ident.isdigit() and len(ident)==5
            groups[ident[:2]].append(ident)
    eligible=sorted((g for g in groups if len(groups[g])>=2),key=lambda g:token("split",g))
    cases=[]
    for i,g in enumerate(eligible):
        ids=groups[g];assert len(ids)==len(set(ids))
        order=sorted(ids,key=lambda k:token("pair",k))[:12]
        for a,b in zip(order[::2],order[1::2]):
            pair=a+"|"+b
            cases.append({"id":token("case",pair)[:32],"state":g,"fold":("train","test")[i%2],
                         "first":a,"second":b,"direction":("higher","lower")[int(token("direction",pair),16)%2]})
    assert len({x for c in cases for x in (c["first"],c["second"])})==2*len(cases)
    assert not {c["state"] for c in cases if c["fold"]=="train"}&{c["state"] for c in cases if c["fold"]=="test"}
    return cases
if __name__=="__main__":
    data=(json.dumps(build(ROOT/"county-source.tsv"),sort_keys=True,indent=2)+"\n").encode()
    assert sha256(data).hexdigest()=="98ad7ac1259597ccaa7b831e4161cc07589237ef3ecc6268c3986dfeef9ab3cb"
    (ROOT/"cases.json").write_bytes(data)
