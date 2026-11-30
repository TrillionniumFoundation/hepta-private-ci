"""FP64 candidate discovery. Acceptance is handled separately in verify.py."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np

from interval import Interval
from model import Cell


class FloatCell:
    def __init__(self):
        Interval.precision(192)
        reference = Cell()

        def midpoint(x):
            return (x.lo+x.hi)/(2*Interval.scale)

        self.grid = np.array(list(map(midpoint, reference.grid)))
        self.reset = np.array(list(map(midpoint, reference.reset)))
        self.quotes, self.slopes = [np.array([[midpoint(x) for x in row] for row in rows])
                                   for rows in (reference.price, reference.price_slope)]
        self.wall_gain, self.gain, self.base, self.diffusion = map(
            midpoint, (reference.wall_gain, reference.gain, reference.base, reference.diffusion))
        edges = np.r_[0, self.grid]
        faces = np.r_[0, (self.grid[:-1]+self.grid[1:])/2, self.grid[-1]+np.diff(edges)[-1]/2]
        self.source = np.r_[np.arange(1, 13), np.arange(1, 12)]
        self.target = np.r_[np.arange(12), np.arange(2, 13)]
        delta = edges[self.target]-edges[self.source]
        self.argument = -delta/self.diffusion
        self.rate = .25*self.diffusion/(np.diff(faces)[self.source-1]*np.abs(delta))
        self.moments = np.vstack((np.ones(12), self.grid, self.quotes))

    def transport(self, drift):
        u = drift*self.argument
        bern = np.empty_like(u)
        slope = np.empty_like(u)
        near = abs(u) < 1e-3
        small = u[near]
        bern[near] = 1-small/2+small**2/12-small**4/720+small**6/30240
        slope[near] = -.5+small/6-small**3/180+small**5/5040
        far = u[~near]
        denom = np.expm1(far)
        bern[~near] = far/denom
        slope[~near] = (denom-far*np.exp(far))/denom**2
        a, b = np.zeros((13, 13)), np.zeros((13, 13))
        a[self.source, self.target] = self.rate*bern
        b[self.source, self.target] = self.rate*slope*self.argument
        diagonal = np.arange(13)
        a[diagonal, diagonal] = -a.sum(axis=1)
        b[diagonal, diagonal] = -b.sum(axis=1)
        squares = max(0, int(np.ceil(np.log2(2*np.max(np.sum(abs(a), axis=1))))))
        a /= 2**squares
        b /= 2**squares
        eye = np.eye(13)
        term, deriv, transition, tangent = eye, np.zeros_like(a), eye.copy(), np.zeros_like(a)
        for k in range(1, 15):
            deriv = (deriv@a+term@b)/k
            term = term@a/k
            transition += term
            tangent += deriv
        for k in range(squares):
            tangent = tangent@transition+transition@tangent
            transition = transition@transition
        return transition[1:], tangent[1:]

    def simulate(self, controls, count, raws=None):
        raws = np.zeros(count) if raws is None else raws
        dim = len(controls)
        p, f, mark = self.reset.copy(), 0., 0.
        dp, df, dm = np.zeros((12, dim)), np.zeros(dim), np.zeros(dim)
        q, dq = self.quotes@p, np.zeros((2, dim))
        walls, d_walls, firings, d_firings = [], [], [], []
        for t in range(dim+1+count):
            if t <= dim:
                signal, ds = (controls[t] if t < dim else 0), np.zeros(dim)
                if t < dim:
                    ds[t] = 1.
            else:
                signal = np.tanh(raws[t-dim-1]+.1*mark+.25*f)
                ds = (1-signal**2)*(.1*dm+.25*df)
            new_mark = np.log1p(self.wall_gain*signal)
            dnew_mark = self.wall_gain*ds/(1+self.wall_gain*signal)
            center = self.grid@p/p.sum()
            dcenter = ((self.grid-center)@dp)/p.sum()
            e, put = np.tanh(q/20)
            de, dput = ((1-np.array([e, put])**2)/20)[:, None]*dq
            drift = self.base-.7*signal+self.gain*(e*(.3-center)-put)+4*(mark-new_mark)
            ddrift = -.7*ds+self.gain*(de*(.3-center)-e*dcenter-dput)+4*(dm-dnew_mark)
            a, b = self.transport(drift)
            out = p@a
            dout = a.T@dp+np.outer(p@b, ddrift)
            p = out[1:]+f*self.reset
            dp = dout[1:]+np.outer(self.reset, df)
            f, df, mark, dm = out[0], dout[0], new_mark, dnew_mark
            table = self.quotes+signal*self.slopes
            q, dq = table@p, table@dp+np.outer(self.slopes@p, ds)
            if t == dim:
                state, state_j = p, dp
            elif t > dim:
                walls.append(mark)
                d_walls.append(dm)
                firings.append(f)
                d_firings.append(df)
        return state, state_j, np.array(walls), np.array(d_walls), np.array(firings), np.array(d_firings)


def eval_pair(cell, controls, count, equality_firings):
    left, right = [cell.simulate(c, count) for c in np.split(controls, 2)]
    state = left[0]-right[0]
    jac_state = np.c_[left[1], -right[1]]
    wall = left[2]-right[2]
    jac_wall = np.c_[left[3], -right[3]]
    constraint = np.r_[cell.moments@state, (left[4]-right[4])[:equality_firings]]
    jac_constraint = np.r_[cell.moments@jac_state, np.c_[left[5], -right[5]][:equality_firings]]
    return state, jac_state, wall, jac_wall, constraint, jac_constraint


def direction(cell, controls, count, equality_firings):
    _, state, _, walls, _, jac = eval_pair(cell, controls, count, equality_firings)
    _, _, v = np.linalg.svd(jac, full_matrices=True)
    null = v[len(jac):].T
    # Null directions invisible to the two most sensitive remaining wall directions.
    _, _, vw = np.linalg.svd(walls@null, full_matrices=True)
    for skip in (1, 2, 0):
        quiet = null@vw[skip:].T
        _, mass_gain, vp = np.linalg.svd(state@quiet, full_matrices=False)
        if mass_gain[0] > 1e-3 or skip == 0:
            break
    return quiet@vp[0]


def candidate(cell, base, count, equal):
    current = np.tile(base, 2)
    step = direction(cell, current, count, equal)
    limit = .742
    for amount in (.18, .16, .14, .12, .10, .08, .06, .04, .025, .012, .006):
        proposal = current+amount*step/np.max(abs(step))
        if np.max(abs(proposal)) >= limit:
            continue
        for _ in range(9):
            *_, residual, jac = eval_pair(cell, proposal, count, equal)
            if np.max(abs(residual)) < 1e-13:
                break
            correction = np.linalg.lstsq(jac, residual, rcond=1e-13)[0]
            proposal -= correction
            if np.max(abs(proposal)) >= limit:
                break
        if np.max(abs(proposal)) >= limit or np.max(abs(residual)) >= 1e-12:
            continue
        state, _, wall, _, _, jac = eval_pair(cell, proposal, count, equal)
        # Pivot columns for the right-hand correction; all other controls will be fixed.
        right_jac = jac[:, len(base):]
        selected = []
        for _ in range(len(jac)):
            normalized = right_jac/np.linalg.norm(right_jac, axis=1)[:, None]
            if selected:
                q, _ = np.linalg.qr(normalized[:, selected])
                normalized -= q@(q.T@normalized)
            pivot = int(np.argmax(np.linalg.norm(normalized, axis=0)))
            selected.append(pivot)
        return dict(controls=np.split(proposal, 2), free=selected, equal=equal,
                    state=float(np.max(abs(state))), wall9=float(np.max(abs(wall[:9]))),
                    wall32=float(np.max(abs(wall))),
                    correction_inverse=float(np.linalg.norm(np.linalg.inv(right_jac[:, selected]), np.inf)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=60)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cell = FloatCell()
    old = np.array([-.41, .35, -.48, .55, -.25, .61, -.66, .52, -.17, .22, -.57, .40])
    candidates = []
    for trial, equal in itertools.product(range(args.trials), (2, 3, 4)):
        if trial == 0:
            base = old
        else:
            center = np.random.default_rng(1508+trial)
            base = center.uniform(-.54, .54, 12)
        witness = candidate(cell, base, 32, equal)
        if witness is None:
            continue
        witness["trial"] = trial
        witness["controls"] = [[repr(float(x)) for x in row] for row in witness["controls"]]
        candidates.append(witness)
    candidates.sort(key=lambda w: w["state"]/(w["wall32"]+1e-8), reverse=True)
    args.output.write_text(json.dumps(candidates, indent=2)+"\n")


if __name__ == "__main__":
    main()
