"""Find and independently replay finite-volume state-summary collisions from reset."""
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.linalg import expm
from scipy.optimize import minimize
from scipy.special import exprel

from observability import basis, DT
from pricing import Prices


HERE = Path(__file__).resolve().parent
ATOMS = 12
STEPS = 12
BOUNDS = 0.75


class Dynamics:
    def __init__(self):
        rows, _, self.wall_gain, self.law = basis(ATOMS)
        self.x = rows[1]
        self.gain = np.logaddexp(0, -1.5)
        self.reset = np.zeros(ATOMS)
        i = np.searchsorted(self.x, .3)
        self.reset[i] = (.3-self.x[i-1]) / (self.x[i]-self.x[i-1])
        self.reset[i-1] = 1-self.reset[i]
        tables = []
        for factor in (.72, 1.28):
            p = self.law.p
            panel = Prices(replace(p, principal=p.principal * factor))
            equity = [panel.equity(float(v)) for v in self.x]
            put = panel.boundary / panel.gamma * np.exp(-panel.gamma * self.x)
            tables.append(np.stack([equity, put], axis=1))
        self.quote = (tables[1] + tables[0]) / 2
        self.slope = (tables[1] - tables[0]) / 2
        knots = np.linspace(-3, 3, 1501)
        self.interpolant = CubicSpline(knots, np.stack([self.transition(v) for v in knots]),
                                       extrapolate=False)

    def transition(self, mu):
        steps = np.diff(self.x)
        volumes = np.diff(np.r_[0., (self.x[1:] + self.x[:-1]) / 2, self.x[-1] + steps[-1] / 2])
        d = self.law.var / 2
        dist = np.r_[self.x[0], steps]
        left = d / (volumes * dist * exprel(mu*dist/d))
        right = d / (volumes[:-1] * steps * exprel(-mu*steps/d))
        q = np.diag(left, -1) + np.diag(np.r_[0., right], 1)
        q -= np.diag(q.sum(1))
        return expm(DT*q)[1:]

    def path(self, controls, direct=False):
        # J columns index historical controls. Z = refractory, active distribution.
        n = len(controls)
        signals = np.r_[controls, 0., 0.]
        zj = np.zeros((ATOMS+1, n))
        z = np.r_[0., self.reset]
        ej = np.zeros((2,n))
        e = self.reset @ self.quote
        prev_mark = 0.
        prev_j = np.zeros(n)
        err = 0.
        trace = []
        for t, s in enumerate(signals):
            sj = np.zeros(n)
            if t<n:
                sj[t] = 1.
            mark = np.log1p(self.wall_gain*s)
            mj = self.wall_gain / (1+self.wall_gain*s) * sj
            p = z[1:]
            live = p.sum()
            center = p@self.x / live
            cj = (self.x-center) @ zj[1:] / live
            strength = np.tanh(e/20)
            strength_j = (1-strength**2)[:,None]*ej/20
            mu = (self.law.mu-.7*s+self.gain*(strength[0]*(.3-center)-strength[1])
                  +(prev_mark-mark)/DT)
            mu_j = (-.7*sj + self.gain*(strength_j[0]*(.3-center)-strength[0]*cj-strength_j[1])
                    +(prev_j-mj)/DT)
            if not -3 < mu < 3:
                raise ValueError(f'drift outside tabulation: {mu}')
            trans = self.transition(mu) if direct else self.interpolant(mu)
            tj = self.interpolant(mu, 1)
            # The entire old refractory pool returns to the fixed reset distribution.
            new_z = p @ trans
            new_z[1:] += z[0]*self.reset
            new_j = trans.T @ zj[1:] + np.outer(p @ tj, mu_j)
            new_j[1:] += np.outer(self.reset,zj[0])
            z,zj = new_z,new_j
            err=max(err,abs(z.sum()-1))
            assert z.min()>-1e-12
            qt = self.quote+s*self.slope
            e = z[1:] @ qt
            ej = qt.T @ zj[1:] + np.outer(z[1:]@self.slope,sj)
            prev_mark, prev_j = mark,mj
            trace.append(dict(drift=float(mu),fired=float(z[0])))
            if t==n:
                center = z[1:] @ self.x / z[1:].sum()
                cj = (self.x-center) @ zj[1:] / z[1:].sum()
                summary = np.r_[z[0], center, e]
                summary_j = np.vstack([zj[0], cj, ej])
        return summary,summary_j,z[0],zj[0],err,trace


def find(model, seed):
    rng = np.random.default_rng(seed)
    initial = rng.uniform(-.45,.45,STEPS)
    _, j, _, _, _, _ = model.path(initial)
    u,s,vh = np.linalg.svd(j,full_matrices=False)
    white = (u/s).T
    cache = {}
    def eval_both(x):
        key = x.tobytes()
        if key not in cache:
            l, r = model.path(x[:STEPS]), model.path(x[STEPS:])
            cache.clear()
            cache[key] = (white @ (l[0]-r[0]), white @ np.c_[l[1],-r[1]],
                          l[2]-r[2], np.r_[l[3], -r[3]])
        return cache[key]
    result = minimize(lambda x:(-eval_both(x)[2],-eval_both(x)[3]),np.r_[initial,initial],
                      constraints=[dict(type='eq',fun=lambda x:eval_both(x)[0],
                                        jac=lambda x:eval_both(x)[1])],
                      bounds=[(-BOUNDS,BOUNDS)]*(2*STEPS),method='SLSQP',jac=True,
                      options=dict(maxiter=350,ftol=1e-13))
    histories = np.stack([result.x[:STEPS],result.x[STEPS:]])
    # Correct the interpolation error using direct residuals and a small
    # minimum-norm step on coordinates interior to the control bounds.
    for _ in range(5):
        l, r = [model.path(x,direct=True) for x in histories]
        error = l[0]-r[0]
        if np.max(abs(error)) < 1e-12:break
        deriv = np.c_[l[1],-r[1]]
        movable = abs(histories.ravel()) < BOUNDS-1e-6
        histories.ravel()[movable] -= np.linalg.lstsq(deriv[:,movable],error,rcond=None)[0]
    l, r = [model.path(x,direct=True) for x in histories]
    diff = float(l[2]-r[2])
    mism = float(max(abs(l[0]-r[0])))
    merr = float(max(l[4],r[4]))
    assert abs(histories).max() <= BOUNDS+1e-10
    # A pure comparison on the actual raw frame is equivalent here, since
    # prior mark and refractory are matched; fix the scalar projection to
    # cancel .25 times the first population's previous refractory.
    return dict(seed=seed, success=bool(result.success), status=result.message,
                niter=result.nit, controls=histories.tolist(), final_signals=[0.,0.],
                left_summary=l[0].tolist(), right_summary=r[0].tolist(),
                next_firing=[float(l[2]),float(r[2])], gap=diff,
                next_drift=[l[5][-1]['drift'],r[5][-1]['drift']],
                summary_max_error=mism,mass_max_error=merr,
                passes=(mism<1e-7 and abs(diff)>1e-5 and merr<1e-10),
                traces=[l[5],r[5]])


def main():
    model=Dynamics()
    out=[]
    for seed in (17,37,71):
        row = find(model,seed)
        out.append(row)
        print(seed, row['success'],row['status'],row['gap'],row['summary_max_error'],
              row['mass_max_error'], flush=True)
    data=dict(protocol_sha256=hashlib.sha256((HERE/'REACHABILITY_PROTOCOL.md').read_bytes()).hexdigest(),
              summary_order=['refractory','center','equity','american_put'],seeds=out)
    (HERE/'reachable.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
