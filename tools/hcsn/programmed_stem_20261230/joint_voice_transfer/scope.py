"""Frozen synthetic trials. No files on disk are speech inputs."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_speech'))
from open_lm import Full
from listen import Listener,SPEECH
from tasks import DIGITS,STATES
import speech,organ

DEV=('wait one','held one','void two','denied two','wait three','held four',
     'void five','denied nine','one day','five days')
HOLD=(0,6,10,23,34,55,67,89)
EXTRA=(2,3,4,6,7,8,9)


def clauses():
    return tuple(' '.join([s]+[DIGITS[int(c)] for c in str(n)]) for n in HOLD for s in STATES)


def natural():
    return tuple(start+DIGITS[i]+' days' for i in EXTRA for start in ('','wait '))


class Weakened(Full):
    def __init__(self):
        super().__init__()
        self.args+=['-lw','1.0','-fwdflatlw','1.0','-bestpathlw','1.0']


def cost(a,b):
    prev=list(range(len(b)+1))
    for i,left in enumerate(a,1):
        row=[i]
        for j,right in enumerate(b,1):
            row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+(left!=right)))
        prev=row
    return prev[-1]


def metrics(refs,hyps):
    # Report exact homophone substitutions only as a separate diagnostic.
    pairs={'to':'two','too':'two','for':'four','fore':'four','won':'one',
           'weight':'wait','ate':'eight'}
    totals=dict(n=len(refs),exact=0,first=0,digit_string=0,edits=0,tokens=0,
                empty=0,homophone_exact=0)
    for ref,out in zip(refs,hyps,strict=True):
        r,h=ref.split(),out.split()
        totals['exact']+=int(r==h)
        totals['empty']+=int(not h)
        totals['first']+=int(bool(h) and r[0]==h[0])
        totals['digit_string']+=int([k for k in r if k in DIGITS]==[k for k in h if k in DIGITS])
        totals['edits']+=cost(r,h)
        totals['tokens']+=len(r)
        totals['homophone_exact']+=int(r==[pairs.get(k,k) for k in h])
    return totals
