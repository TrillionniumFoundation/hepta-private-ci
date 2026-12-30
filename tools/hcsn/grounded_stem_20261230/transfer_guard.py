"""New synthetic study. No browser, device action or writes to the previous studies."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE if (HERE/"motor.py").exists() else HERE/"tools/hcsn/grounded_stem_20261230"
sys.path.insert(0, str(OLD))
from motor import GRID, command, solve
from repair import emulator, DOMAINS
from certificate import PANEL, HALF, DEN, coefficients, bounds, grid_checks

PLAN = 'a819a66f68c159da6bc1dc9987bf5fb7f78b170cc8d2b08aeee01bce3426b22d'
TRAIN = ('coupled', 'uncoupled', 'cubic')
TEST = DOMAINS + ('twist', 'tensor', 'snap')
BUDGET = {**HALF, 'twist':1, 'tensor':1, 'snap':5}
STATIC = ('identity', 'translation', 'affine', 'inverse_ridge',
          'quadratic', 'pure_cubic', 'total_cubic', 'tensor16')
ANCHOR = 'quadratic'
LO, HI = PANEL[0], PANEL[-1]
FULL = np.stack(np.meshgrid(np.arange(LO[0],HI[0]+1), np.arange(LO[1],HI[1]+1),
                            indexing='ij'), axis=-1).reshape(-1,2)
LAGRANGE = coefficients(FULL) / DEN
DIFFS = np.array(sorted(((x,y) for x in range(-3,4) for y in range(-3,4)),
                        key=lambda p: p[0]*p[0]+p[1]*p[1]))


def environment(name, seed):
    """Evaluator-owned observation source. Called only for source panel and final scoring."""
    if name in DOMAINS:
        return emulator(name, seed)
    if name == 'snap':
        base = emulator('uncoupled', seed)
        return lambda u: 3*np.rint(base(u)/3).astype(np.int64) + 1 - 2*(u % 2)
    if name not in ('twist','tensor'):
        raise ValueError(name)
    a,b = np.random.default_rng(seed).uniform(-1,1,2)
    def observe(u):
        x,y = ((u-[80,130])/64).T
        if name == 'twist':
            d = np.c_[8*a*x*x*y+4*b*y**3, 7*b*x*y*y-5*a*x**3]
        else:
            d = np.c_[5*a*x**3*y*y+3*b*x*x*y**3, 6*b*x**3*y**3-4*a*x*y]
        return u + np.rint(d).astype(np.int64)
    return observe


@dataclass(frozen=True)
class Editor:
    moment: np.ndarray

    def writer(self):
        # Solve for a linear denoiser with an isotropic ridge. No target loss queries.
        return np.linalg.solve(self.moment + .125*np.eye(32), self.moment)

    def update(self, panel_batch):
        m = np.asarray(panel_batch)
        if m.shape != (24,16,2) or m.dtype != np.int64 or np.any(m < -256) or np.any(m>512):
            raise ValueError("invalid source panel batch")
        residual = (m - PANEL).reshape(24,32)
        gram = residual.T @ residual
        return Editor(.25*self.moment + .75*(gram/24)), gram


def derive():
    state = Editor(np.eye(32))
    weights = {"g0":state.writer()}
    grams = []
    for t in range(3):
        # The editor never receives domain, seed, coefficients or evaluation feedback.
        panels = [environment(f,720000+1000*t+100*j+i)(PANEL)
                  for j,f in enumerate(TRAIN) for i in range(8)]
        state, gram = state.update(panels)
        grams.append(gram)
        weights[f'g{t+1}'] = state.writer()
    weights['pooled'] = Editor(sum(grams)/72).writer()
    rnd = np.random.default_rng(724401).normal(size=(32,32))
    weights['random'] = (weights['g0'] + rnd * np.linalg.norm(weights['g3']-weights['g0'])
                         / np.linalg.norm(rnd))
    return weights, grams


def positions(c):
    return (c[...,0] - LO[0]) * (HI[1]-LO[1]+1) + c[...,1] - LO[1]


def clip(c):
    return np.clip(c, LO, HI).astype(np.int64)


def invert(offset):
    """Same deterministic bounded inverse for every forward readout."""
    if offset.shape != (16,2) or not np.isfinite(offset).all():
        raise ValueError("nonfinite or misshaped readout")
    current = GRID.copy()
    for _ in range(12):
        predicted_shift = LAGRANGE[positions(current)] @ offset
        current = clip(np.rint(GRID - predicted_shift))
    nearby = clip(current[:,None,:] + DIFFS)
    flat = nearby.reshape(-1,2)
    estimate = (flat + LAGRANGE[positions(flat)]@offset).reshape(nearby.shape)
    distance = np.sum((estimate-GRID[:,None,:])**2, axis=-1)
    return nearby[np.arange(len(GRID)),distance.argmin(axis=1)]


def projectors():
    x,y = ((PANEL-[80,130])/64).T
    basis = np.c_[np.ones(16), x, y, x*y, x*x, y*y, x**3, y**3, x*x*y, x*y*y]
    return {label:basis[:,:n] @ np.linalg.pinv(basis[:,:n])
            for label,n in [('quadratic',6),('pure_cubic',8),('total_cubic',10)]}


PROJECT = projectors()


def proposals(samples, weights):
    residual = samples - PANEL
    rows = np.c_[PANEL, samples]
    out = dict(identity=GRID.copy(), translation=clip(GRID-np.rint(residual.mean(0))),
               affine=clip(command(GRID,solve(rows,None))),
               inverse_ridge=clip(command(GRID,solve(rows,25*np.eye(12)))))
    for name,proj in PROJECT.items():
        out[name] = invert(proj @ residual)
    out['tensor16'] = invert(residual)
    for name,weight in weights.items():
        field = (weight @ residual.ravel()).reshape(16,2)
        out[name] = invert(field)
    return out


def interval(samples, commands, half):
    if half is None:
        raise ValueError("no approved host assumptions")
    lo,hi = bounds(samples, commands, half)
    if (lo>hi).any():
        raise ValueError("empty landing interval")
    minimum = np.maximum(np.maximum(lo-GRID,GRID-hi),0)
    maximum = np.maximum(abs(hi-GRID),abs(lo-GRID))
    return (minimum**2).sum(1), (maximum**2).sum(1), (maximum<=3).all(1)


def approve(old, new, old_bounds, new_bounds):
    """Return an integer residual field, with zero rows for every rejected update."""
    if old_bounds is None or new_bounds is None:
        return np.zeros_like(old), np.zeros(len(old),bool)
    accepted = new_bounds[1] < old_bounds[0]
    return (new-old)*accepted[:,None], accepted


def counterexample():
    def nominal(u):
        return u+np.c_[np.rint(8*((u[:,0]-80)/64)**3).astype(int),np.zeros(len(u),int)]
    m = nominal(PANEL)
    prop = proposals(m, {})
    old, new = prop[ANCHOR], prop['tensor16']
    ib, ic = interval(m,old,1), interval(m,new,1)
    patch, mask = approve(old, new, ib, ic)
    i = next(i for i in np.flatnonzero(mask) if not (new[i] == PANEL).all(1).any())
    def alternate(u):
        return nominal(u)+np.c_[40*(u==new[i]).all(1),np.zeros(len(u),int)]
    assert np.array_equal(nominal(PANEL),alternate(PANEL))
    assert not approve(old,new,None,None)[1].any()
    allowed = old + patch
    def loss(fn,c):
        return int(np.sum((fn(c)[i] - GRID[i])**2))
    before = loss(nominal,old)
    after = loss(nominal,allowed)
    bad = loss(alternate,allowed)
    assert after < before == loss(alternate,old) < bad
    return dict(goal=GRID[i].tolist(), old=old[i].tolist(), new=allowed[i].tolist(),
                lower_old=int(ib[0][i]), upper_new=int(ic[1][i]), old_sse=before,
                approved_sse=after, false_host_sse=bad, unknown_host_approved=0)


def measure_device(plant, half, weights):
    samples = plant(PANEL)
    methods = proposals(samples, weights)
    info = {name:interval(samples,c,half) for name,c in methods.items()}
    patches = {}
    for name in (*weights, 'tensor16', 'total_cubic', 'pure_cubic'):
        b,c = info[ANCHOR],info[name]
        delta, keep = approve(methods[ANCHOR],methods[name],b,c)
        label = 'protected_'+name
        methods[label] = methods[ANCHOR]+delta
        patches[label] = keep
        info[label] = tuple(np.where(keep, new, old) for new,old in zip(c,b))
    # No scoring happens until all proposals and acceptance masks have been materialized.
    results = {}
    for name,cmd in methods.items():
        error = plant(cmd)-GRID
        sse = (error**2).sum(1)
        low,high,allow = info[name]
        if (sse<low).any() or (sse>high).any():
            raise ArithmeticError("invalid loss bound")
        fail = (abs(error)>3).any(1)
        if (allow & fail).any():
            raise ArithmeticError("accepted command outside action window")
        keep = patches.get(name)
        if keep is not None:
            previous = results[ANCHOR][0]
            if not np.array_equal(sse[~keep],previous[~keep]) or (sse[keep]>=previous[keep]).any():
                raise ArithmeticError("pointwise protection failed")
        results[name] = (sse, int(allow.sum()), int(fail.sum()),
                         int(keep.sum()) if keep is not None else 0)
    return results


def compare(a,b):
    delta = a-b
    return [int((delta<0).sum()),int((delta==0).sum()),int((delta>0).sum())]


def stats(rows):
    methods = list(rows[0])
    sums = {k:np.array([e[k][0].sum() for e in rows]) for k in methods}
    fixed = min(STATIC,key=lambda k:sums[k].sum())
    fixed_guard = min((*STATIC,'protected_pure_cubic','protected_total_cubic','protected_tensor16'),
                      key=lambda k:sums[k].sum())
    metrics = {}
    for k in methods:
        n=len(rows)*len(GRID)
        tot=int(sums[k].sum())
        metrics[k]=dict(sse=tot, mse=tot/n, max_point_sse=int(max(e[k][0].max() for e in rows)),
            authorized=sum(e[k][1] for e in rows), outside_three=sum(e[k][2] for e in rows),
            edits=sum(e[k][3] for e in rows) if k.startswith('protected_') else None,
            wtl={q:compare(sums[k],sums[q]) for q in dict.fromkeys(
                 (ANCHOR,fixed,fixed_guard,'pooled','protected_pooled','g0','protected_g0'))})
    paired = {k:sums[k].tolist() for k in dict.fromkeys(
              (ANCHOR,fixed,fixed_guard,'pooled','protected_pooled','g3','protected_g3'))}
    return dict(points=n, strongest_static=fixed, strongest_static_with_guard=fixed_guard,
                results=metrics, device_sse=paired)


def run():
    if sha256((HERE/"transfer_plan_zh.md").read_bytes()).hexdigest()!=PLAN:
        raise ValueError("plan changed")
    grid_checks()
    examples=counterexample()
    weights, grams=derive()
    output, combined, novel = {}, [], []
    for j,f in enumerate(TEST):
        trials=[measure_device(environment(f,810000+1000*j+i), BUDGET[f], weights)
                for i in range(64)]
        output[f]=stats(trials)
        combined.extend(trials)
        if f not in DOMAINS:
            novel.extend(trials)
    output['new_three']=stats(novel)
    output['all']=stats(combined)
    # Store exact sufficient statistics for the three editor generations.
    return dict(plan=PLAN, feedback=dict(source_per_generation=384,source_total=1152,
                target_per_device=16,total_devices=len(combined),goals_per_device=len(GRID)),
                collision=examples, upper_triangular_grams=[g[np.triu_indices(32)].tolist() for g in grams],
                distances_from_g0={k:float(np.linalg.norm(w-weights['g0'])) for k,w in weights.items()},
                outcomes=output)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
