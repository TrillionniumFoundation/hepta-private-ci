"""Replay the 36 minimal pairs, preserve old regressions, and verify event-level HIA use."""
from pathlib import Path
import json,sys
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import scope_hold as h
from scope_select import require
PIN="36c8e966014fd7159016a46979a29623e4418ac58318dcf8b85ac19ecb8b93ec"
PRIMARY="8c91233c41a7a7d661d0f34de0accfe2dba9f859be32767f97432b7d59f37473"


def verify(vm=None):
    t=json.loads(h.checked(HERE/"turn_service_topics.json",h.TOPICS,24784))
    ref=[json.loads(line) for line in h.checked(HERE/"turn_service_reference.jsonl",h.REFERENCE,32606).splitlines()]
    p=json.loads(h.checked(HERE/"turn_service_predictions.json",PIN,48795))
    one=json.loads(h.checked(HERE/"turn_service_selected.json",PRIMARY,6135))
    require(one==p["predictions"]["selected"],"consumer")
    if vm:
        h.verify(vm)
        require(h.predict(t)==p,"all predictions")
    r=h.score(t,ref,p)
    require(dict(**r,seal=PIN)==json.loads((HERE/"turn_service_scores.json").read_bytes()),"score")
    bad=set(r["counts"]["selected"]["failures"])
    gains={}
    for key,record in r["counts"].items():
        other=set(record["failures"])
        gains[key]=[len(other-bad),len(bad-other)]
    miss=[j for j,(v,z) in enumerate(zip(ref,one,strict=True)) if v["expected"]["commit"] and not z["commit"]]
    require(miss==[12,29,68] and all(one[j]["intent"]=="query" for j in miss),"binding loss")
    ground=[row["expected"] for row in ref]
    groups=r["groups"]
    cross=[g for g in groups if any(ground[j]["intent"] is None for j in g)]
    require(len(cross)==24,"cross-service pairs")
    pairs={k:sum(all(i not in z["failures"] for i in g) for g in cross) for k,z in r["counts"].items()}
    return dict(missed=miss,gains=gains,cross_service=pairs,vm_events=p["primary_transitions"])


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)==2 else None),sort_keys=True))
