"""Frozen routes, with no reference or option inputs. Per-item answer strings or None."""
import hashlib
import json
from pathlib import Path
from program import Reader, direct, observe, CHARS, field, RULES

PREVIOUS="T10_previous"
PRIMARY="protected_short"
MODES=["normal","one","ordered","wrong","weak","none"]


def mix(q, old, proposal):
    packet=observe(q)
    low=packet is not None and len(packet[0])<=2
    eligible=not CHARS.search(q) or low
    parent=old if eligible else None
    return {"previous":old, "protected_short":parent if parent is not None else proposal,
            "protected_all":old if old is not None else proposal,
            "child_first":proposal if proposal is not None else old,
            "short_parent":parent,
            "previous_if_agree":old if old==proposal else None}


def predict(layer,questions,prior):
    readers={k:Reader(layer,k) for k in MODES}
    results={}
    for question,old in zip(questions,prior,strict=True):
        values={k:m.answer(question) for k,m in readers.items()}
        values["direct"]=direct(question)
        assert values["normal"]==values["direct"]
        values.update(mix(question,old,values["normal"]))
        for mode in MODES[1:]:
            values["protected_"+mode]=mix(question,old,values[mode])[PRIMARY]
        for k,v in values.items():results.setdefault(k,[]).append(v)
    return results


def packed(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_data(root):
    q=(root/"heldout.json").read_bytes()
    prev=(root/"once"/"answers"/(PREVIOUS+".json")).read_bytes()
    registry=json.loads((Path(__file__).resolve().parent.parent/"quantity_fresh"/"SUBMITTED.json").read_bytes())
    assert digest(q)==registry["source"]
    assert digest(prev)==registry["runs"][PREVIOUS]["answer"]
    return json.loads(q),json.loads(prev)


def summary(layer,root):
    questions,old=read_data(root)
    answers=predict(layer,questions,old)
    return {k:dict(sha256=digest(packed(v)),attempted=sum(x is not None for x in v),
                   total=len(v)) for k,v in answers.items()}


if __name__=="__main__":
    import numpy as np
    import sys
    root=Path(sys.argv[1])
    layer=np.fromfile(root/"algebra.u8","u1").reshape(2560,28)
    assert np.array_equal(layer,field())
    print(json.dumps(summary(layer,root),sort_keys=True,indent=2))
