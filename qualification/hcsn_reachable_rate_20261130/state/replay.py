"""Independent raw-input, sparse matrix-action replay of each saved witness."""
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import expm_multiply

from pricing import Contract, Prices


ROOT = Path(__file__).resolve().parent


class ScalarCell:
    def __init__(self):
        self.contract = Contract()
        self.price = Prices(self.contract)
        self.grid = np.linspace(.015, 1.30, 12)
        sub = np.searchsorted(self.grid, .30)
        self.reset = np.zeros(12)
        self.reset[sub] = (.30-self.grid[sub-1])/(self.grid[sub]-self.grid[sub-1])
        self.reset[sub-1] = 1-self.reset[sub]
        loans = [Prices(replace(self.contract, principal=k*self.contract.principal)) for k in (.72, 1.28)]
        self.g = (loans[1].boundary-loans[0].boundary)/(2*self.price.boundary)
        self.tables = []
        for contract in loans:
            self.tables.append(np.array([[contract.equity(float(x)),
                contract.boundary / contract.gamma * np.exp(-contract.gamma*x)] for x in self.grid]))
        self.p = self.reset.copy()
        self.q = self.p @ ((self.tables[0]+self.tables[1])/2)
        self.f, self.mark = 0., 0.

    def step(self, raw):
        s = np.tanh(raw+.10*self.mark+.25*self.f)
        mark = np.log1p(self.g*s)
        center = self.p@self.grid/self.p.sum()
        gains = np.log1p(np.exp(-1.5))
        drift = (self.price.mu-.7*s + gains*np.tanh(self.q[0]/20)*(.30-center)
                 - gains*np.tanh(self.q[1]/20) + (self.mark-mark)/.25)
        src,dst,rates = [],[],[]
        coords = np.r_[0., self.grid]
        faces = np.r_[0.,(self.grid[:-1]+self.grid[1:])/2,1.30+np.diff(self.grid)[-1]/2]
        diffusion = self.contract.sigma**2/2
        for k in range(1,len(coords)):
            vol = faces[k]-faces[k-1]
            for other in (k-1,k+1):
                if other>=len(coords):continue
                dx = coords[other]-coords[k]
                arg = -drift*dx/diffusion
                bernoulli = arg/np.expm1(arg) if arg else 1.
                rate = diffusion*bernoulli/(vol*abs(dx))
                src.extend([k,k]); dst.extend([other,k]); rates.extend([rate,-rate])
        # Column-oriented generator and matrix exponential action agree with row transport.
        gen = coo_matrix((rates,(dst,src)),shape=(13,13)).tocsr()
        prop = expm_multiply(.25*gen,np.r_[0.,self.p])
        self.p = prop[1:] + self.f*self.reset
        self.f, self.mark = prop[0], mark
        self.q = self.p @ ((1-s)/2*self.tables[0]+(1+s)/2*self.tables[1])
        assert abs(self.p.sum()+self.f-1) < 2e-13 and self.p.min()>-1e-13
        return drift

    def history(self, signals):
        raw_history = []
        for s in list(signals)+[0.]:
            raw = float(np.arctanh(s)-.10*self.mark-.25*self.f)
            self.step(raw)
            raw_history.append(raw)
        return raw_history

    def summary(self):
        return np.r_[self.mark,self.f,self.p.sum(),self.grid@self.p/self.p.sum(),self.q]


def run():
    saved = json.loads((ROOT/'reachable.json').read_text())['seeds']
    outputs = []
    for row in saved:
        left, right = ScalarCell(), ScalarCell()
        raw = [left.history(row['controls'][0]),right.history(row['controls'][1])]
        summary = [left.summary(),right.summary()]
        shared_input = -.10*left.mark-.25*left.f
        drift = [cell.step(shared_input) for cell in (left,right)]
        difference = abs(left.f-right.f)
        max_summary_error = float(np.max(abs(summary[0]-summary[1])))
        firing_error = float(np.max(np.abs(np.array([left.f,right.f])-row['next_firing'])))
        assert max_summary_error < 1e-9 and firing_error < 1e-11 and difference > .015
        outputs.append(dict(seed=row['seed'], summary_order=['mark','refractory','mass','center','equity','put'],
                            raw_histories=raw, shared_next_raw_input=shared_input,
                            summaries=[v.tolist() for v in summary], next_drifts=drift,
                            next_firing=[left.f,right.f],gap=difference,
                            max_summary_mismatch=max_summary_error,max_firing_discrepancy=firing_error))
    (ROOT/'raw_replay.json').write_text(json.dumps(outputs,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run()
