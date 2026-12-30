"""Regression test for the 16-token trace buffer. No corpus needed."""
from cell import without_theta, np
from intent.route import state_scores
from intent_fast.fast import MODEL

for n in (1,7,16,17,32,33,64,511,512):
    x=np.random.default_rng(n).integers(0,17,(n,7)).astype(float)
    a,c=without_theta(x)
    b,_=state_scores(x,MODEL,'no_theta')
    if not (np.max(abs(a-b))<1e-11 and c==378*n):
        raise ValueError('broken trace boundary',n)
