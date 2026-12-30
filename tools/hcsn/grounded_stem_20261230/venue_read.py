"""Deterministic HIA venue reranking. No access to the evaluator, IDs, time, labels or other users."""
import json
from pathlib import Path
from functools import lru_cache
from hia_action import choose
import booking_strict as strict
import booking_policy as first
import venue_sensor as v

D=Path(__file__).resolve().parent
spec=json.loads((D/"venue_coefficients.json").read_bytes())
if spec["feature_order"]!=list(v.FEATURES):
    raise ValueError("coefficient schema")
PROFILES={k:tuple(w) for k,w in spec["weights"].items()}
for row in PROFILES.values():
    if len(row)!=len(v.FEATURES) or any(type(z)!=int or abs(z)>12 for z in row):
        raise ValueError("weight bounds")


@lru_cache(maxsize=4096)
def classify(choices,weights):
    if not choices or len(choices)>64:
        return -1
    # Fixed number of candidates for an observation, all derived from visible text.
    out,values=choose(choices,weights,1,1)
    scores=[sum(a*b for a,b in zip(x,weights,strict=True)) for x in choices]
    expected=scores.index(max(scores)) if max(scores)>0 and scores.count(max(scores))==1 else -1
    if out!=expected or scores!=list(values):
        raise ValueError("readout mismatch")
    return out


def select(history,utterance,mode):
    if mode=="first":
        return first.predict(history,utterance)
    if mode in ("tail","current","never","previous"):
        return strict.query(history,utterance,"memory" if mode=="previous" else mode)
    y=strict.predict(history,utterance)
    if not y["commit"]:
        return y
    which="prior" if mode in ("primary","agree") else mode
    options=v.observe(history,utterance,y["intent"],y["name"])
    i=classify(tuple(x for name,x in options),PROFILES[which])
    if i<0:
        y["commit"]=False
    elif mode=="agree":
        if v.key(options[i][0])!=v.key(y["name"]):
            y["commit"]=False
    else:
        y["name"]=options[i][0]
    return y
