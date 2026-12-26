"""Certified inference for a two-prompt, four-word, 64-feature readout."""

import numpy as np

A=1<<22
C=1<<27
LIMIT=C//A


def pack(a):
    if a.dtype!=np.float64 or not np.isfinite(a).all():
        raise ValueError("finite binary64")
    if (np.abs(a)>LIMIT).any():
        return None
    return (np.rint(A*a)+C).astype("<u4").tobytes()


class Words:
    def __init__(self,gate,model):
        w=model["text.weight"]
        b=model["text.bias"]
        if w.shape!=(8,64) or b.shape!=(8,) or w.dtype!=np.float64 or b.dtype!=np.float64:
            raise ValueError("word head")
        self.gate=gate
        self.w=w.copy()
        self.b=b.copy()
        self.w.flags.writeable=self.b.flags.writeable=False
        self.matrix=tuple(pack(a) for a in np.column_stack((w,b)).reshape(2,4,65))
        self.certified=self.undecided=self.range_miss=0

    def counts(self):
        return dict(certified=self.certified,undecided=self.undecided,range_miss=self.range_miss)

    def choose(self,x,q):
        if type(q) is not int or q not in (0,1) or x.shape!=(64,):
            raise ValueError("prompt and features")
        raw=pack(x)
        w=self.matrix[q]
        if raw is None or w is None:
            self.range_miss+=1
        else:
            index=self.gate.admit(raw+w)
            if index!=4:
                self.certified+=1
                return index
            self.undecided+=1
        # Preserve the original 8-row batch-of-one readout and its first-index tie rule.
        z=(x[None,:]@self.w.T+self.b).reshape(2,4)[q]
        if not np.isfinite(z).all():
            raise ArithmeticError("fallback scores")
        return int(z.argmax())

    def batch(self,h,cue):
        if h.shape!=(len(cue),64) or cue.shape!=(len(h),) or cue.dtype!=np.int64:
            raise ValueError("batch layout")
        return np.array([self.choose(x,int(q)) for x,q in zip(h,cue,strict=True)],dtype=np.int64)
