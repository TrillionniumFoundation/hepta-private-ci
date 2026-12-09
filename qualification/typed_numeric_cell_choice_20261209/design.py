"""Select only objects never used in the previous country experiment."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WIDTH = 10_000_000

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def main():
    with (ROOT/"public-country-source.csv").open() as stream:
        records={r["country"]:int(r["population"]) for r in csv.DictReader(stream)}
    old={c for t in json.loads((ROOT/"excluded-country-tasks.json").read_text()) for c in t["display_order"]}
    names=sorted(set(records)-old)
    assert len(old)==72 and len(names)==115
    pairs=sorted(((a,b) for a in names for b in names if a!=b),key=lambda v:digest("hepta-typed-choice-20261209:"+v[0]+"\0"+v[1]))
    # Reserve rare ambiguous strata first. Score-only strata never appear in
    # Cell inputs, named records or language-model prompts.
    slots=[(i,["known","mid_wrong","known","mid_right"][i%4]) for i in range(48)]
    used=set();data={}
    for i,wanted in sorted(slots,key=lambda v:(v[1]=="known",v[0])):
        for a,b in pairs:
            if a in used or b in used:continue
            x,y=records[a],records[b];lo=y//WIDTH*WIDTH;hi=lo+WIDTH-1
            if x==y or x in (lo,hi) or 2*x==lo+hi:continue
            typ="known" if x<lo or x>hi else ("mid_right" if (x>y)==(2*x>lo+hi) else "mid_wrong")
            if typ==wanted:break
        else:raise ValueError(f"cannot populate fixed {i} {wanted}")
        used.update((a,b));data[i]={"case_id":f"pop-{i:03d}","split":"train" if i<24 else "test","exact":a,"coarse":b,"direction":("higher","lower")[(i+i//4)%2]}
    assert len(used)==96 and not (used&old)
    (ROOT/"tasks.json").write_text(json.dumps([data[i] for i in range(48)],indent=2,sort_keys=True)+"\n")
    print("48 disjoint comparisons; 96 new countries; 72 previous countries excluded")
if __name__=="__main__":main()
