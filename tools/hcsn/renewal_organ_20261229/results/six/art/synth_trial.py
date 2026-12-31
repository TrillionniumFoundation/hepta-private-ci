"""100 prespecified synthetic commands. No audio file input."""
import numpy as np
from synth_words import VOCAB
def suite():
    # Each round uses one voice, every letter once, and optimally balanced margins.
    rng=np.random.default_rng(4102901)
    rows=[]
    for v in range(4):
        slot=[]
        for j,t in enumerate(VOCAB):
            if len(t)==4: a=[0,1,2,3]*6+[(v+j)%4]
            elif len(t)==10:a=list(range(10))*2+list(range(5*(v%2),5*(v%2)+5))
            else:a=list(range(25))
            slot.append(rng.permutation(a).tolist())
        for j,y in enumerate(zip(*slot)):
            rows.append((v,y))
    rows=[rows[i] for i in rng.permutation(len(rows))]
    if len(set(y for _,y in rows))!=100:raise ValueError('duplicate tuple')
    for k in range(-1,4):
        subset=np.array([y for v,y in rows if k<0 or v==k])
        for j,t in enumerate(VOCAB):
            counts=np.bincount(subset[:,j],minlength=len(t))
            if counts.min()<1 or counts.max()-counts.min()>(k>=0):raise ValueError('unbalanced')
    return rows
