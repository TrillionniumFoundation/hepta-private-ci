"""Ranks in. No record index, label, speaker, task, or calendar privileges."""
from hia_feedback.native import Native
from digit_pipeline.pipeline import ranked,check


class PulseGate:
    """Clipped integer readout with shared excitatory weights and HIA rectification."""
    def __init__(self):
        self.op=Native()
        self.weights=tuple(tuple(int(j%10==d) for j in range(60)) for d in range(10))

    def read(self,rows,threshold):
        check(type(rows) in (list,tuple) and type(threshold) is int and
              (len(rows),threshold) in ((3,3),(6,6),(6,5)))
        # The vector of midranks must be a fixed point of ranking.
        for v in rows:
            check(type(v) in (list,tuple) and len(v)==10 and
                  all(type(x) is int and 0<=x<=18 for x in v) and tuple(v)==ranked(v))
        active=[self.op.gate(x,17) for row in rows for x in row]
        score=[sum(w[i]*a for i,a in enumerate(active)) for w in self.weights]
        mask=[self.op.gate(s,threshold-1)-self.op.gate(s,threshold) for s in score]
        check(sum(mask)<=1)
        return mask.index(1) if 1 in mask else None
