"""Hindsight feasibility of simultaneous improvement, separate from training-only choice."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys

from tied_domain import MODEL,TRAIN,FUTURE,SEEDS,S,L,W,pin,encoded,prepare,require,minus
from untied_domain import ORIGIN,singleton,evaluate


def main(root):
    path = root/"t4/source/ndu_model.py"
    pin(path,MODEL)
    spec = importlib.util.spec_from_file_location("frozen_model",path)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    families = {s:model.family(s) for s in SEEDS}
    train = {s:model.worlds(families[s],s+17000000,12) for s in SEEDS}
    test = {s:model.worlds(families[s],s+51000000,32) for s in SEEDS}
    require(sha256(encoded(dict(families=families,worlds=train,new_family_data=True))).hexdigest()==TRAIN)
    require(sha256(encoded(test)).hexdigest()==FUTURE)
    seed = 276012
    rows = [list(map(prepare,v[seed])) for v in (train,test)]
    first = [evaluate(group,singleton(ORIGIN)) for group in rows]
    def change(x):
        require(all(abs(t)<=L for t in x))
        diffs = [minus(evaluate(group,singleton(x))[0],ref[0]) for group,ref in zip(rows,first,strict=True)]
        return dict(point=x,values=diffs,lower=[v[0]/(W*len(group)) for v,group in zip(diffs,rows,strict=True)])
    corners = [change((i,j)) for i in (-L,0,L) for j in (-L,0,L) if (i,j)!=ORIGIN]
    # Rational common ascent ray. For x0 fixed at +1 or -1 collect exact
    # strict bounds on x1 for both *lower* dot products in each quadrant.
    from fractions import Fraction
    samples = []
    for i in (-1,1):
        for j in (-1,1):
            left,right = Fraction(0),Fraction(1)
            for _,gradient in first:
                a,b = [s*pair[int(s<0)] for s,pair in zip((i,j),gradient,strict=True)]
                if b<0:
                    right = min(right,Fraction(-a,b))
                elif b>0:
                    left = max(left,Fraction(-a,b))
                elif a<=0:
                    right = left
            if right<=left:
                continue
            ratio = (left+right)/2
            for level in range(5,33):
                top = S>>level
                x = (i*top,j*round(top*ratio))
                result = change(x)
                if min(result["lower"])>0:
                    samples.append(result)
                    break
    return dict(seed=seed,at_zero=[g for v,g in first],vertices=corners,
                witnesses=samples,uses_assessment=True,deployable=False)


if __name__=="__main__":
    sys.stdout.buffer.write(encoded(main(Path(sys.argv[1]))))
