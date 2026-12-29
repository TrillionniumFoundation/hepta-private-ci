"""Optional passive recorder for a new, explicitly labelled local HCSN experiment.

After train_arm constructs its NumPy Generator, pass ObservedStarts(generator,
seed, steps) in place of the sampling RNG only. No draws are initiated here:
integers forwards each sampler call once and returns the exact same array.
Call finish() after the training loop; record its result in the new receipt.
Do not attach this record retrospectively to old runs.
"""
from pathlib import Path
import runpy
from operator import index

v=runpy.run_path(str(Path(__file__).with_name("verify438.py")))
need=v["need"]

class ObservedStarts:
    def __init__(self,rng,seed,steps):
        need((seed,steps) in ((2911,100),(2931,400)),"frozen schedule")
        self.rng=rng
        self.seed=seed
        self.steps=steps
        self.observed=[]

    def integers(self,bound,*,size):
        need(bound==103557 and size==8 and len(self.observed)<8*self.steps,"declared training sampler")
        pos=self.rng.integers(bound,size=size)
        row=[index(n) for n in pos]
        need(len(row)==size and all(0<=n<bound for n in row),"chapter addresses")
        self.observed.extend(row)
        return pos

    def finish(self):
        need(len(self.observed)==8*self.steps,"full training tape")
        r,_=v["support"](self.observed)
        planned=v["schedule"](self.seed,self.steps)
        return dict(seed=self.seed,steps=self.steps,starts=r["starts"],visits=r['visit_histogram'],
                    same_sequence_as_reference=self.observed==planned,exposures=r['visits'],
                    distinct_targets=r["seen"],location_digest=v["location_digest"](self.observed))
