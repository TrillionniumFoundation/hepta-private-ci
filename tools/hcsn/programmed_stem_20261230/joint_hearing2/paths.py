"""Exact best competitor over all segmentations, given a fixed span score field."""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Decision:
    words: tuple=()
    # center on the previous single-word threshold, without hiding negative values
    local: float=-1.
    gap: float=-1.
    confidence: float=-1.

    def admit(self,threshold):
        return self.words if self.confidence>=threshold else ()


def rank(edges,a,b,scores,durations):
    n=len(edges)
    span=edges[b]-edges[a]
    penalty=.11*np.log(span[:,None]/durations[None,:])**2
    first=(scores-penalty)*span[:,None]-1.6
    first[b==n-1,10:]=-np.inf
    digits=first[:,:10]
    best=[x.max(1) for x in (first,digits,digits,digits)]
    f=np.full((5,n),-np.inf)
    f[0,0]=0
    for i in range(4):
        np.maximum.at(f[i+1],b,f[i,a]+best[i])
    count=int(np.argmax(f[:,-1]))
    if count==0:
        return Decision()
    value=f[count,-1]
    # Rival paths differ either in length, or in at least one word at fixed length.
    rival=np.delete(f[:,-1],count).max()
    suffix=np.full(n,-np.inf)
    suffix[-1]=0
    end=n-1
    words=[]
    local=np.inf
    for i in range(count-1,-1,-1):
        emit=digits if i else first
        k=int(np.argmax(np.where(b==end,f[i,a]+best[i],-np.inf)))
        idx=int(np.argmax(emit[k]))
        words.append(idx)
        row=scores[k,:10] if i or end==n-1 else scores[k]
        local=min(local,row[idx]-.56,row[idx]-np.delete(row,idx).max()-.05)
        # The best alternative at this position can use *any* valid boundaries.
        alternatives=np.delete(emit,idx,axis=1).max(1)
        rival=max(rival,(f[i,a]+alternatives+suffix[b]).max())
        prior=np.full(n,-np.inf)
        np.maximum.at(prior,a,best[i]+suffix[b])
        suffix=prior
        end=a[k]
    assert end==0 and rival<=value+1.e-8
    gap=max(0.,(value-rival)*count/edges[-1])
    # Keep the original similarity / local-margin screen and also require global separation.
    return Decision(tuple(reversed(words)),float(local),float(gap),float(min(gap,local+.05)))


def agreement(first,second,threshold=.055):
    # Only one distinct transcript, both valid, higher margin supplies affirmative evidence.
    if first.words!=second.words or min(first.confidence,second.confidence)<0:
        return ()
    return first.words if max(first.confidence,second.confidence)>=threshold else ()


def strongest(first,second,threshold=.055):
    winner=max([first,second],key=lambda x:x.confidence)
    return winner.admit(threshold)
