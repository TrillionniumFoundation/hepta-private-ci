"""Add the most violated comparison and leave one multiplier at a time."""
import numpy as np


def active(a,b):
    if (a.ndim!=2 or b.shape!=(len(a),) or not len(a) or
            not np.isfinite(a).all() or not np.isfinite(b).all()):
        raise ValueError("bad comparison matrix")
    rhs = b+2.**-32
    lam = np.zeros(len(a))
    working = []
    moves = 0
    while moves<512:
        x = a.T@lam
        residual = rhs-a@x
        j = int(residual.argmax())
        if residual[j]<=2.**-36:
            return x,lam,moves
        if j in working:
            raise ArithmeticError("stalled")
        working.append(j)
        moves += 1
        while moves<=512:
            h = a[working]
            gram = h@h.T
            if np.linalg.cond(gram)>1.e12:
                # Entering constraint lies in the span of the others. A dual
                # null direction can remove an older row without changing x.
                co = np.linalg.lstsq(h[:-1].T,-h[-1],rcond=1.e-12)[0]
                direction = np.r_[co,1.]
                ix = np.flatnonzero(direction < -1.e-12)
                if (not len(ix) or np.linalg.norm(h.T@direction)>1.e-11
                        or rhs[working]@direction<=0.):
                    raise ArithmeticError("unresolved dependence")
                old = lam[working]
                take = int(ix[np.argmin(-old[ix]/direction[ix])])
                lam[working] = np.maximum(0.,old-(old[take]/direction[take])*direction)
                lam[working.pop(take)] = 0.
                moves += 1
                continue
            trial = np.linalg.solve(gram,rhs[working])
            if not np.isfinite(trial).all():
                raise ArithmeticError("nonfinite solution")
            if min(trial)>=0:
                lam[working] = trial
                break
            old = lam[working]
            neg = np.flatnonzero(trial<0)
            step = old[neg]/(old[neg]-trial[neg])
            idx = int(np.argmin(step))
            lam[working] = np.maximum(0.,old+step[idx]*(trial-old))
            lam[working.pop(int(neg[idx]))] = 0.
            moves += 1
            if not working:
                raise ArithmeticError("empty face")
    raise ArithmeticError("working set limit")
