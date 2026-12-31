"""Read only sealed bare string arrays, past predictions and a verified parent field."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import sys,json,os
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D.parent/"quantity_external")]
from protocol import check,pack,display,verified,put,BITS,need,sha,lock
from quantity_bridge import image,Cell,mute,SIZE
from quantity_bridge.routes import RULES,STEP

MAIN="protect_prior"
PAGE="0fdfc3a743021991bc7ab219a7d1c8ed41e6495e3951a1e0983cc08f6a542878"
PANELS={
 "primary":("quantity_external/primary","first",116,
 "611e4207962ee5c257fa7450487e3232c6a970b33ed156195bd1a13f5124ee46",
 "174d9526ccec69a8462afe7366ef38aea01e0c156c12cc7f7b9b6f8ba4ca736c"),
 "challenge":("quantity_external/challenge","first",337,
 "05ecb88a362eb075a0ff647f0e7fe5ae1ce3c8eb2cfce88ece2f0d0e08b4991c",
 "91a8c5724e183d9d71f1f2f38575a9a6162f97c0ed0dfe91da140076c564ac05"),
 "previous":("quantity_next","symbolic",272,
 "56323a4812ff1de141549b579c54239d009a1098cdf5705e6c7837e65365e817",
 "ae16793de3824064bdcdb5b7971c4acfc67ef768a1d1d7b075a9f876940bd07b")}
ARMS=("old","guarded","explicit","permissive","formula","zero",MAIN,
      "protect_formula","protect_explicit","protect_permissive","protect_zero")

def fixed(work):
    plan=sha((D/"PLAN.sha256").read_bytes())
    check(D/"PLAN.sha256",plan)
    for task in ("primary","challenge"):lock(work,task)
    need(sha(image())==PAGE and SIZE*8<=15384)
    return plan

def bare(work,key):
    folder,sub,n,questions,prior=PANELS[key]
    q=json.loads(verified(work/folder/"heldout.json",questions))
    old=json.loads(verified(work/folder/sub/(MAIN+".json"),prior))
    need(len(q)==len(old)==n and all(type(t) is str for t in q))
    need(all(v is None or str(F(v))==v for v in old))
    return q,old

def protect(old,new):
    return [a if a is not None else b for a,b in zip(old,new,strict=True)]

def run(work,folder):
    plan=fixed(work)
    bits=verified(work/"binding/symbolic.bin",BITS)
    payload=image()
    folder.mkdir(mode=0o700,exist_ok=False)
    meta={"plan":plan,"field":BITS,"page":PAGE,"primary":MAIN,"panels":{}}
    for key in PANELS:
        questions,old=bare(work,key)
        dest=folder/key
        dest.mkdir(mode=0o700)
        vals={"old":old}
        direct=Cell(None,None)
        weighted=Cell(bits,payload)
        alltraces=[weighted.trace(q) for q in questions]
        need([direct.trace(q) for q in questions]==alltraces)
        vals["guarded"]=[t[0] for t in alltraces]
        vals["formula"]=[direct.answer(q) for q in questions]
        vals["zero"]=[Cell(bits,bytes(SIZE)).answer(q) for q in questions]
        need(not any(vals["zero"]))
        for policy in ("explicit","permissive"):
            variant=Cell(bits,payload,policy)
            reference=Cell(None,None,policy)
            vals[policy]=[variant.answer(q) for q in questions]
            need(vals[policy]==[reference.answer(q) for q in questions])
        for op in ("guarded","explicit","permissive","formula","zero"):
            vals[MAIN if op=="guarded" else "protect_"+op]=protect(old,vals[op])
        need(vals["protect_zero"]==old and vals[MAIN]==vals["protect_formula"])
        stats={"issued_by_opcode":Counter(k for t in alltraces for k in t[2] if t[0] is not None),
               "status":Counter(t[3] for t in alltraces),
               "changed_notation":sum(t[4] for t in alltraces),
               "changed_notation_issued":sum(t[4] and t[0] is not None for t in alltraces),
               "old_field_accessed_distinct_slices":len(weighted.bank.access)}
        # Restore a row at a time. No choices made from the result of the edit.
        sensitivity=[]
        for i,(op,yes,no) in enumerate(RULES):
            edited=mute(payload,i)
            new=Cell(bits,edited)
            at=(i+1)*STEP-1
            need(edited[:at]+payload[at:at+1]+edited[at+1:]==payload)
            need(sum(a!=b for a,b in zip(payload,edited))==1)
            it=[new.answer(q) for q in questions]
            changes=[t for v,t in zip(it,alltraces) if v!=t[0]]
            need(all(op in t[1] for t in changes))
            sensitivity.append([op,len(changes)])
        stats["single_opcode_disabled"]=sensitivity
        runs={}
        for name in ARMS:
            raw=pack(vals[name])
            put(dest/(name+".json"),raw)
            runs[name]={"digest":sha(raw),"issued":sum(v is not None for v in vals[name])}
        meta["panels"][key]={"n":len(questions),"questions":PANELS[key][-2],"runs":runs,"telemetry":stats}
    data=display(meta)
    put(folder/"SEALED.json",data)
    return data

if __name__=="__main__":
    _,work,out=sys.argv
    sys.stdout.buffer.write(run(Path(work).resolve(),Path(out).resolve()))
