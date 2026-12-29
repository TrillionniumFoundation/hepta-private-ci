"""Book-fitted comparison. No counts are serialized or updated during evaluation."""
from collections import Counter,defaultdict
import numpy as np


class Interpolated:
    """Interpolated Witten–Bell models at every suffix depth 0 through 5."""

    def __init__(self,windows):
        d=[defaultdict(Counter) for _ in range(6)]
        self.bigram=np.full((256,256),.1,dtype=np.float64)
        self.training_targets=0
        for row in windows:
            if not isinstance(row,bytes) or not 2<=len(row)<=65:
                raise ValueError("train window")
            for j in range(1,len(row)):
                self.training_targets+=1
                y=row[j]
                self.bigram[row[j-1],y]+=1
                for k in range(min(j,5)+1):
                    d[k][row[j-k:j]][y]+=1
        if not self.training_targets:
            raise ValueError("no train targets")
        self.bigram/=self.bigram.sum(1,keepdims=True)
        self.bigram.flags.writeable=False
        self.tables=[]
        self.sizes=[]
        for k,layer in enumerate(d):
            compact={}
            support=0
            observed=0
            for history,hist in layer.items():
                tokens=np.fromiter(hist,dtype=np.uint8)
                counts=np.fromiter(hist.values(),dtype=np.uint32)
                n=int(counts.sum())
                m=len(tokens)
                if n!=sum(hist.values()) or n<1:
                    raise ValueError("count")
                tokens.flags.writeable=counts.flags.writeable=False
                compact[history]=(tokens,counts,m,n+m)
                support+=m
                observed+=n
            self.tables.append(compact)
            # Accounting for a compact sorted representation: suffix, u16 fan-out,
            # then a u8 symbol and u32 count for each nonzero continuation.
            self.sizes.append(dict(suffix=k,histories=len(layer),distinct_edges=support,
                                   observed=observed,packed_bytes=(k+2)*len(layer)+5*support))
            layer.clear()

    def predict_all(self,context):
        if not isinstance(context,bytes) or not 1<=len(context)<=64:
            raise ValueError("prefix")
        probabilities=np.full(256,1./256)
        out=[]
        for k,layer in enumerate(self.tables):
            row=layer.get(context[-k:] if k else b"") if k<=len(context) else None
            if row is not None:
                ids,freq,distinct,denominator=row
                probabilities=probabilities*distinct
                probabilities[ids]+=freq
                probabilities/=denominator
            out.append(probabilities)
        return out
