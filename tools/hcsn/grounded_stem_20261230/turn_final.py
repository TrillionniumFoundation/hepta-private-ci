"""Frozen clients with no access to dialogue reference data."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_resolve as new,turn_transaction as policy,turn_patch as patch,turn_policy as old
RECEIPT=json.loads((HERE/"turn_resolve_physical.json").read_bytes())
WEIGHTS=patch.mask_for(RECEIPT["table"])
if WEIGHTS!=255 or RECEIPT["mask"]!=WEIGHTS:
    raise ValueError("readout")
ARMS=("theta","single","recent","current","last","never","null","old","previous","before","base","full","plain")
# old = frozen dev model. previous = preceding role. before = before the contextual discard edit.
# base = same final logic with only three fixed events. full = hand enable all. plain = unconditioned discard.


def apply(arm,history,text):
    if arm not in ARMS:
        raise ValueError("arm")
    if arm=="old":
        return old.evaluate(history,text)
    if arm=="null":
        return old.clear()
    if arm=="previous":
        return patch.evaluate(history,text,231)
    if arm in ("before","plain"):
        return policy.evaluate(history,text,247 if arm=="before" else WEIGHTS)
    mode=arm if arm in ("single","recent","never") else "theta"
    mask=patch.BASE if arm=="base" else patch.FULL if arm=="full" else WEIGHTS
    return new.evaluate(history,text,mask,mode)


def one(arm,h,t):
    return apply(arm,[] if arm=="current" else h[-1:] if arm=="last" else h,t)


def check():
    h=[("USER","Prepare an alarm for 8:25 am."),("SYSTEM","Should I save this alarm now?")]
    orig=apply("theta",h,"Yes please.")
    if orig!=dict(intent="set",time="08:25",reply="accept",correct=False,commit=True):
        raise ValueError("approval")
    if apply("theta",h,"No, discard it.")!=dict(intent="other",time=None,reply="reject",correct=False,commit=False):
        raise ValueError("cancel")
    if apply("theta",h,"No, cancel that one and set it for 6:30 pm.")!=dict(intent="set",time="18:30",reply="reject",correct=True,commit=False):
        raise ValueError("replace")
    holds=["Yes, find me a taxi","Yes, check the weather","Yes, book a flight","I might","No",
           "Stop","Only if you can","Yes, at 5:50 am","Yes, but wait","Yes?","Yes, not yet","Yes, or maybe 10 am"]
    if any(apply("theta",h,t)["commit"] for t in holds):
        raise ValueError("unsafe")
    if apply("theta",h+[("USER","Yes please"),("SYSTEM","Okay it is set.")],"Yes again")["commit"]:
        raise ValueError("repeat")
    if apply("theta",[("SYSTEM","Would you like me to create an alarm?")],"I agree")["commit"]:
        raise ValueError("empty")
    return dict(positive=1,negative=len(holds)+4)


if __name__=="__main__":
    if len(sys.argv)==1:
        print(json.dumps(check(),sort_keys=True))
    else:
        topics=json.loads(Path(sys.argv[1]).read_bytes())
        if len(topics)!=72 or any(len(x)!=2 for x in topics):
            raise ValueError("probe input")
        print(json.dumps({a:[one(a,h,t) for h,t in topics] for a in ARMS},sort_keys=True))
