"""Two HIA selections for a functional fallback. No changes to the frozen strict prefix."""
from semantic_trial import gate,need
from semantic_field import D,REL,WEIGHTS

MIN=2368
PENALTY=4096
MAX_R=sum(max(0,x) for x in WEIGHTS[3])
MIN_R=sum(min(0,x) for x in WEIGHTS[3])


def attest():
    need(D==19 and WEIGHTS[3][9:]==REL and MAX_R==3136 and MIN_R==-8192,'raw score interval')
    need([a-b for a,b in zip(WEIGHTS[3],WEIGHTS[2],strict=True)]==
         [PENALTY if i==8 else 0 for i in range(D)],'unexpected status term')
    need(MAX_R-PENALTY<MIN,'status penalty too small')


def checked(raw,masked,blocked,choose):
    """Return (old masking, unmasked pointer, agreed proposal) for one unchanged candidate set."""
    attest()
    need(len(raw)==len(masked)==len(blocked)<=64,'unaligned list')
    for r,s,b in zip(raw,masked,blocked,strict=True):
        need(type(r) is type(s) is type(b) is int and b in (0,1),'integer rows only')
        need(MIN_R<=r<=MAX_R and s==r-PENALTY*b,'mismatched row or state')
    prior=choose(list(masked),MIN)
    pointer=choose(list(raw),MIN)
    accepted=pointer if pointer>=0 and pointer==prior else -1
    return prior,pointer,accepted


def agree(raw,masked,blocked):
    return checked(raw,masked,blocked,gate)
