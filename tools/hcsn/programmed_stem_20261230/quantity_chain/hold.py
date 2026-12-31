"""Read back the three deployed slots. Preserve old questions, old models and old arrays."""
from pathlib import Path
import sys,hashlib,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent),str(D.parent/"quantity_bridge")]
from quantity_chain import Chain,image,verify
from quantity_chain.page import need
from quantity_bridge.readback import unpack,bitset,LAYER,SEALED
from replay import bare,MAIN,verified,sha,PANELS,BITS,PAGE,pack,fixed
from tests import direct_text,suite,combinations

CHAIN="b334c2d8f2956ff5266b6a39da354d5172f911a05d349abb8997da87a77d0bf4"
STREAM="018d5b94b365ae728e9582def8473a66d1ff3da140821ab12efb05f9a60f85cf"

def read(work):
    root=work/"binding"
    bits=verified(root/"chain34.u8",STREAM)
    before=verified(root/"bridge34.u8",LAYER)
    need(len(bits)==len(before)==71680 and set(bits)=={0,1})
    fields=[]
    for file,digest,start,length in [("symbolic",BITS,35840,1062),("bridge",PAGE,56296,486),
                                    ("chain",CHAIN,60184,160)]:
        b=unpack(bits,start,length)
        need(b==verified(root/(file+".bin"),digest) and bits.count(bitset(b))==1)
        fields.append(b)
    need(fields[-1]==image())
    return fields,dict(bits=len(bits),different_inside=sum(a!=b for a,b in zip(bits[60184:61464],before[60184:61464])),
                        different_outside=sum(a!=b for i,(a,b) in enumerate(zip(bits,before)) if not 60184<=i<61464),
                        source=STREAM,prior=LAYER,parent=BITS,bridge=PAGE,chain=CHAIN)


def run(work):
    pin=sha((D/"PLAN.sha256").read_bytes())
    from protocol import check
    check(D/"PLAN.sha256",pin)
    b,identity=read(work)
    engine=Chain(*b)
    for name,fn in (("BASIC",suite),("PAIRS",combinations)):
        y=(json.dumps(fn(b),indent=2,sort_keys=True)+"\n").encode()
        need(y==(D/(name+".json")).read_bytes())
        identity[name.lower()]=sha(y)
    past=json.loads(verified(D.parent/"quantity_bridge/SEALED.json",SEALED))
    need(past["plan"]==fixed(work))
    report={}
    for key in PANELS:
        q,old=bare(work,key)
        src=past["panels"][key]["runs"][MAIN]["digest"]
        before=json.loads(verified(work/"quantity_bridge"/key/(MAIN+".json"),src))
        need(len(q)==len(before))
        after=[]
        reasons=Counter()
        direct_mismatch=0
        for text,prior in zip(q,before):
            value,why,tree=engine.prove(text)
            if value is not None:need(verify(text,tree)==value)
            direct_mismatch+=int(direct_text(text)!=value)
            result=engine.apply(text,prior)
            need(result==(prior if why=="outside" else value))
            after.append(result)
            reasons[why]+=1
        report[key]={"n":len(q),"status":reasons,"formula_mismatch":direct_mismatch,
          "before":src,"after":sha(pack(after)),
          "issued":sum(x is not None for x in after),
          "changed_existing":sum(a is not None and a!=c for a,c in zip(before,after)),
          "new_answers":sum(a is None and c is not None for a,c in zip(before,after))}
    return dict(plan=pin,slots=identity,panels=report,used_answers=False,used_cached_priors=True,
                matrix_multiply=False)

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
