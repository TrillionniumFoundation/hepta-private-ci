"""No credit for fitting alone. Exact checks apply to saved, rather than proposed, weights."""
from collections import Counter
from hashlib import sha256
import numpy as np
from ..causal.tree import cut
from ..order.resident import head,fast
from ..order.solve import planes,solve
from ..writeback.compile import design
from ..writeback.study import timed
from ..reproduce import require
from .minimum import active
from .proof import certify

WRITES = ("active","dual","hinge")
ARMS = ("e6","target","cut",*WRITES)


def reference(a,b):
    from scipy.optimize import minimize
    v = np.zeros(147)
    obj = minimize(lambda z:.5*(z@z),v,jac=lambda z:z,
                   constraints={"type":"ineq","fun":lambda z:a@z-b,"jac":lambda z:a},
                   method="SLSQP",options=dict(maxiter=200,ftol=1.e-12))
    require(obj.success and np.max(b-a@obj.x)<1.e-8,"development check")
    return obj.x


def assemble(ctx,actor,publics,radius,clock,exposed):
    rows,stats,seal,proofs = [],{k:Counter() for k in WRITES},sha256(),[]
    before = head(actor)
    for i,pub in enumerate(publics):
        orig,target,x,_ = timed(clock,"design",design,ctx,actor,pub)
        plans = dict(e6=orig,cut=cut(orig),target=target)
        trials = {}
        for k in WRITES:
            plans[k] = orig
        if orig!=target:
            a,b = timed(clock,"planes",planes,ctx,actor,pub,target,x)
            cert = dict(index=i,comparisons=len(b))
            if exposed:
                ref = timed(clock,"scipy",reference,a,b)
            for k in WRITES[i%3:]+WRITES[:i%3]:
                cnt = stats[k]
                cnt["proposals"] += 1
                if k=="active":
                    try:
                        v,lam,changes = timed(clock,"active_solve",active,a,b)
                    except (ArithmeticError,np.linalg.LinAlgError) as ex:
                        cert["failure"] = type(ex).__name__
                        cnt["solver_failure"] += 1
                        continue
                    cert.update(moves=changes,dual={str(j):float(lam[j]).hex() for j in np.flatnonzero(lam)})
                    if exposed:
                        cert["reference_distance"] = float(np.linalg.norm(v-ref))
                        cert["reference_norm"] = float(np.linalg.norm(ref))
                    delta = v.reshape(3,49)
                    if np.linalg.norm(delta)>float(radius):
                        cert["failure"] = "proposal exceeds radius"
                        cnt["radius_failure"] += 1
                        continue
                else:
                    delta,n,_ = timed(clock,k+"_solve",solve,a,b,radius,k)
                    cnt["sweeps"] += n
                saved,actual,n = timed(clock,k+"_resident",fast,ctx,actor,pub,delta,radius)
                match = actual==target
                if k=="active":
                    try:
                        cert.update(timed(clock,"proof",certify,a,b,lam,before,saved,radius))
                    except ValueError as ex:
                        cert["failure"] = str(ex)
                        cnt["proof_failure"] += 1
                        match = False
                    cert["saved"] = sha256(saved).hexdigest()
                if not match:
                    cert[k+"_miss"] = True
                cnt["accepted" if match else "fallback"] += 1
                cnt["states"] += n
                if match:
                    require(before!=saved,"unchanged proposal")
                    plans[k] = target
                trials[k] = (delta,saved,actual,match)
                seal.update(k.encode()+saved+ctx.canonical(actual).encode())
            proofs.append(cert)
        seal.update(ctx.canonical([pub,plans]).encode())
        rows.append((plans,trials))
    return rows,stats,seal.hexdigest(),proofs
