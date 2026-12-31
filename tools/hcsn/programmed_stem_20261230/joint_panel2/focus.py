"""Post hoc attribution on the original active subset, no retuning of the two gates."""
from collections import Counter
from pathlib import Path
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from assess import LANGS,SCENES,NEW_WORDS,cases,frame,shrink,Corroborated
from retina import Tile


def run():
    head=Corroborated()
    out={}
    for negative in (False,True):
        modes={}
        for scale in (1.,.68):
            counts=Counter(old=0,oldGuard=0,full=0,strictOnFull=0,guard=0,wrongGuard=0,n=0)
            missed=Counter()
            for i,t in enumerate(cases()[:12]):
                truth=(t[0],NEW_WORDS[i],t[2],t[3]) if negative else t
                for j,lang in enumerate(LANGS):
                    for m,layout in enumerate(SCENES):
                        x=shrink(frame(truth,lang,547980+100*i+10*j+m,layout),scale)
                        first,prior=head.old.observe(x)
                        proposal,mark=head.base.one(x)
                        revised=head.keep(proposal,mark)
                        strict=None
                        if proposal and proposal[1] and head.old.supported(Tile(0,0,mark),proposal[1]):
                            strict=proposal
                        counts['n']+=1
                        for key,v in dict(old=first,oldGuard=prior,full=proposal,strictOnFull=strict,guard=revised).items():
                            counts[key]+=int(bool(v))
                        if revised and revised!=truth:
                            counts['wrongGuard']+=1
                            missed[truth[1]]+=1
            modes[str(scale)]=dict(passed=counts,guardErrors=missed)
        out['near' if negative else 'active']=modes
    return out


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
