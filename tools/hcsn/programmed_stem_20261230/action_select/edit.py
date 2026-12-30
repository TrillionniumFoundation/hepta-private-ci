"""Exploratory, synthetic-only repair. Never used in evaluate.py or the held-out run."""
from dataclasses import dataclass
import unicodedata,re,json
from evaluate import locked
from decode import Box
from selector import W,VERB,Model,extract,choose
from fetch import check


@dataclass(frozen=True)
class Patch:
    contraction:int=-26
    prohibit:int=-26
    conditional:int=-26


BASE=Patch(0,0,0)
CHILD=Patch()


def evidence(cmd):
    # Limit the new gate to a prefix before an explicit action word.
    s=unicodedata.normalize("NFKC",cmd).casefold().replace("’","'").replace("ʼ","'")
    words=re.findall(r"\w+(?:'\w+)*",s)
    first=next((i for i,t in enumerate(words) if t in VERB),None)
    if first is None:
        return (0,0,0)
    prefix=words[:first]
    return tuple(map(int,(any(t.endswith("n't") for t in prefix),
                          bool(set(prefix)&{"avoid","forbid","forbidden","refrain"}),
                          bool(set(prefix)&{"if","unless","until","when","provided"}))))


def read(model,cmd,frame,items,patch):
    scores=[model.score(f,True)[0] for f,a,b,c in extract(cmd,frame,items)]
    axis=evidence(cmd)
    total=0
    for w,x in zip((patch.contraction,patch.prohibit,patch.conditional),axis,strict=True):
        check(w in (0,-26) and x in (0,1),"edit range")
        z=-model.op(0,abs(w)<<12,x<<12)
        check(z==x*w,"Q24")
        total+=z
    return choose([s+total for s in scores],W["threshold"],W["margin"]),axis,total


def test():
    max_old=sum(max(0,w) for w in W["weights"])
    check(max_old==52 and max_old-26<W["threshold"]<=max_old-25,"superset bound")
    f=(0,0,300,200)
    a=Box((20,30,65,68),"button",("Violet",),(),False)
    b=Box((90,30,135,68),"button",("Amber",),(),False)
    c=Box((20,30,65,68),"button",("Don't save",),(),False)
    model=Model()
    cases=[
        ("plain","Tap Violet",[a,b],0),
        ("literal","Do not tap Violet",[a,b],-1),
        ("contraction","Don't tap Violet",[a,b],-1),
        ("contraction2","Don’t tap Violet",[a,b],-1),
        ("avoid","Avoid this action: tap Violet",[a,b],-1),
        ("conditional","If ready, tap Violet",[a,b],-1),
        ("title","Tap Don't save",[c,b],0),
        ("uncovered","Skip this: tap Violet",[a,b],-1),
        ("unnecessary_block","When possible, tap Violet",[a,b],0)]
    report={}
    for key,s,items,expected in cases:
        old,_,_=read(model,s,f,items,BASE)
        j,axis,delta=read(model,s,f,items,CHILD)
        back,_,_=read(model,s,f,items,BASE)
        check(old==back==model.predict("colors",s,f,items)[0],"rollback")
        check(j==(-1 if any(axis) else old),"locality")
        report[key]=dict(expected=expected,old=old,edited=j,rolled_back=back,axis=axis,delta=delta)
    return dict(lock=locked(),after_synthetic_failure=True,used_on_natural_data=False,
                old_upper=max_old,one_active_upper=max_old-26,threshold=W["threshold"],cases=report)


if __name__=="__main__":
    print(json.dumps(test(),indent=2))
