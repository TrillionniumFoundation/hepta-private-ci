"""Pure training-side operations. No independent law or new public inputs."""
from fractions import Fraction as F
from hashlib import sha256
import numpy as np
from ..reproduce import require

PRICES = tuple(F(k,100) for k in (0,1,3,10,25))
SCHEMES = ("uniform","mixed")


def targets(w, world, premium):
    """For each residual, price *downstream* calls including terminal, never the current call twice."""
    require(premium >= 0,"negative premium")
    price = w.risk.COST+premium
    keys = world["augmented"]["keys"]
    n = len(keys)
    value = [None]*n
    actions = bytearray(n)
    labels = [[None]*3 for _ in keys]
    for j in reversed(range(n)):
        i,fee = keys[j]
        scale,_,baseline = w.risk.terms(fee,F(1))
        p = world["posterior"][i]
        # Reuse the exact terminal action selected by the original binary64 decoder.
        d = float(2*p-1)
        shift = float(world["phi"][j,51])
        terminal = (0,4,5)[int(np.argmax([0.,-d-shift,d-shift]))]
        require(world["law"]["masks"][i][terminal],"illegal terminal")
        if terminal == 0:
            best = baseline
        else:
            good = p if terminal == 5 else 1-p
            best = good*(1-fee)+(1-good)*(-1-fee-5*fee)
        chosen = terminal
        for a in (1,2,3):
            if not world["law"]["masks"][i][a]:
                continue
            expected = sum((mass*value[k] for mass,k,_ in world["augmented"]["edges"][j][a]),F(0))
            labels[j][a-1] = (expected-baseline)/scale
            if expected > best or expected == best and a < chosen:
                chosen,best = a,expected
        actions[j],value[j] = chosen,best-price
    if premium == 0:
        require(actions == world["teacher"] and labels == world["targets"]
                and value[0] == world["restricted_value"], "zero price control")
    return bytes(actions),labels,value[0]


def occupancy(augmented, actions):
    masses = [F(0)]*len(actions)
    masses[0] = F(1)
    leaves = F(0)
    for j,action in enumerate(actions):
        if action in (0,4,5):
            leaves += masses[j]
        else:
            row = augmented["edges"][j][action]
            require(sum(p for p,_,_ in row)==1,"sum of probabilities")
            for p,k,_ in row:
                require(p>=0 and j<k<len(actions),"graph or probability")
                masses[k] += p*masses[j]
    require(leaves == 1, "lost probability")
    return masses


def weights(allowed, masses, worlds):
    count = int(allowed.sum())
    require(count > 0 and worlds > 0, "no training targets")
    flat = 1./(worlds*count)
    occ = np.asarray([float(p) for p in masses])
    total = float(occ @ allowed.sum(axis=1))
    mixed = np.full(len(masses),flat) if not total else .5*(flat+occ/(worlds*total))
    require(abs(float(mixed @ allowed.sum(axis=1))-1./worlds)<1e-12,"mixed weights")
    return flat,mixed


def system():
    return dict(gram=np.zeros((3,53,53)),rhs=np.zeros((3,53)),constant=0.)


def add(accum, world, labels, allowed, weight):
    for a in range(3):
        ix = np.flatnonzero(allowed[:,a])
        x = world["phi"][ix]
        y = np.asarray([float(labels[j][a]-F(float(world["out"][world["augmented"]["keys"][j][0],a])))
                        for j in ix])
        if np.ndim(weight)==0:
            accum["gram"][a] += weight*(x.T@x)
            accum["rhs"][a] += weight*(x.T@y)
            accum["constant"] += weight*float(y@y)
        else:
            wx = x.T*weight[ix]
            accum["gram"][a] += wx@x
            accum["rhs"][a] += wx@y
            accum["constant"] += float((weight[ix]*y)@y)


def seal(delta, radius):
    raw = np.asarray(delta,dtype="<f8")
    require(raw.shape==(3,53) and np.isfinite(raw).all(),"delta")
    norm = sum((F(float(x))**2 for x in raw.flat),F(0))
    require(norm<=radius**2,"outside radius")
    return sha256(raw.tobytes()).hexdigest()
