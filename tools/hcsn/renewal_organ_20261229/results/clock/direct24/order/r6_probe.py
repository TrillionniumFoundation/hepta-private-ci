"""Development only. Match the primary absolute endpoint at a fixed correction budget."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_tight as t
import r5_abs as a
import r5_frontier as f
import r4_exact as r
from fractions import Fraction as F
ALPHAS=(.64,.65,.66,.67,.68,.69,.70,.71,.72)
def scan(alphas=ALPHAS,w=6):
    for alpha in alphas:
        X=t.compute(alpha,w)
        print(alpha,[f.out((F(x,r.DEN),F(y,r.DEN))) for _,(x,y) in X],flush=True)
        for eps in (0.,.00025,.00075,.00125):
            try:a.suggest(X,.81,eps,strict=True)
            except AssertionError:print('not solved',eps,flush=True)
if __name__=='__main__':scan()
