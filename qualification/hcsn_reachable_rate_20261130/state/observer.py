"""Observe hidden population directions with ordinary streamed marks or controlled repeated probes."""
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm, expm_frechet, null_space
from scipy.special import exprel

from replay import ScalarCell


HERE = Path(__file__).resolve().parent
PROBE = np.linspace(-.75,.75,17)
NAMES = ('zero_stream','alternating_stream','dithered_stream','restart_bank')


def bernoulli_prime(z):
    out = np.empty_like(z)
    small = abs(z)<1e-3
    x = z[small]
    out[small] = -.5+x/6-x**3/180+x**5/5040
    x = z[~small]
    em = np.expm1(x)
    out[~small] = (em-x*np.exp(x))/em**2
    return out


class Observer:
    def __init__(self):
        model = ScalarCell()
        self.x = model.grid
        self.g = model.g
        self.base = model.price.mu
        self.diffusion = model.contract.sigma**2/2
        self.gain = np.logaddexp(0,-1.5)
        self.quote = (model.tables[1]+model.tables[0])/2
        self.slope = (model.tables[1]-model.tables[0])/2
        self.reset = model.reset
        self.steps = np.diff(self.x)
        self.vol = np.diff(np.r_[0.,(self.x[1:]+self.x[:-1])/2,self.x[-1]+self.steps[-1]/2])
        self.leftdist = np.r_[self.x[0],self.steps]
        raw_rows = np.vstack([np.ones(12),self.x,self.quote.T])
        self.subspace = null_space(raw_rows / np.max(abs(raw_rows),axis=1,keepdims=True))
        assert self.subspace.shape == (12,8)

    def generator(self, mu, derivative):
        d = self.diffusion
        zl = mu*self.leftdist/d
        zr = -mu*self.steps/d
        if derivative:
            left = bernoulli_prime(zl)/self.vol
            right = -bernoulli_prime(zr)/self.vol[:-1]
        else:
            left = d/(self.vol*self.leftdist*exprel(zl))
            right = d/(self.vol[:-1]*self.steps*exprel(zr))
        q = np.diag(np.r_[0.,right],1)+np.diag(left,-1)
        return q-np.diag(q.sum(axis=1))

    def observe(self, p, f, mark, controls, grad):
        e = p@self.quote
        ej = self.quote.T@self.subspace
        pj = self.subspace
        fj = np.zeros(8)
        mj = np.zeros(8)
        values, jacobian = [], []
        for raw in controls:
            signal = np.tanh(raw+.10*mark+.25*f)
            new_mark = np.log1p(self.g*signal)
            center = p@self.x/p.sum()
            strength = np.tanh(e/20)
            mu = (self.base-.7*signal+self.gain*(strength[0]*(.3-center)-strength[1])
                  +(mark-new_mark)/.25)
            generator = .25*self.generator(mu,False)
            if grad:
                sj = (1-signal**2)*(.10*mj+.25*fj)
                new_mj = self.g*sj/(1+self.g*signal)
                cj = (self.x-center)@pj/p.sum()
                strength_j = (1-strength**2)[:,None]*ej/20
                muj = (-.7*sj + self.gain*(strength_j[0]*(.3-center)-strength[0]*cj-strength_j[1])
                       +(mj-new_mj)/.25)
                trans, derivative = expm_frechet(generator,.25*self.generator(mu,True))
                propagated_j = trans[1:].T@pj + np.outer(p@derivative[1:],muj)
                new_pj = propagated_j[1:] + np.outer(self.reset,fj)
                fj = propagated_j[0]
                mj = new_mj
                jacobian.append(mj)
            else:
                trans = expm(generator)
            prop = p@trans[1:]
            p = prop[1:]+f*self.reset
            f,mark = prop[0],new_mark
            qt = self.quote + signal*self.slope
            e = p@qt
            if grad:
                pj = new_pj
                ej = qt.T@pj + np.outer(p@self.slope,sj)
            values.append(mark)
        return np.array(values),np.array(jacobian)

    def output(self,p,f,m,scheme,grad):
        if scheme == 'restart_bank':
            # Raw branch settings are fixed functions of the observed f and m.
            raw = np.arctanh(PROBE)-.10*m-.25*f
            runs = [self.observe(p,f,m,[v,0.],grad) for v in raw]
            return np.array([a[-1] for a,_ in runs]),np.array([b[-1] for _,b in runs]) if grad else None
        streams = {'zero_stream':np.zeros(32),'alternating_stream':np.resize([.60,-.60],32),
                   'dithered_stream':np.random.default_rng(1049).uniform(-.8,.8,32)}
        return self.observe(p,f,m,streams[scheme],grad)


def main():
    data = json.loads((HERE/'raw_replay.json').read_text())
    model = Observer()
    results = []
    for row in data:
        states=[]
        for raw in row['raw_histories']:
            cell = ScalarCell()
            for input_value in raw:cell.step(input_value)
            states.append(cell)
        l,r=states
        p0=(l.p+r.p)/2
        f,m=(l.f+r.f)/2,(l.mark+r.mark)/2
        dp=l.p-r.p
        reduced=model.subspace.T@dp
        assert np.max(abs(dp-model.subspace@reduced))<1e-10
        for scheme in NAMES:
            scores = []
            for cell in states:
                y,j=model.output(cell.p,cell.f,cell.mark,scheme,True)
                u,s,v=np.linalg.svd(j,full_matrices=False)
                scores.append(dict(singular_values=s.tolist(), absolute_rank={
                    str(t):int((s>t).sum()) for t in (1e-8,1e-6,1e-4)}, exact_output=y.tolist()))
            ydiff=np.array(scores[0]['exact_output'])-np.array(scores[1]['exact_output'])
            _,jm=model.output(p0,f,m,scheme,True)
            u,s,v=np.linalg.svd(jm,full_matrices=False)
            check=[]
            for k in (0,2,4):
                direction=model.subspace@v[k]
                h=min(1e-5, .1*float(np.min(p0[abs(direction)>1e-12]/abs(direction[abs(direction)>1e-12]))))
                plus=model.output(p0+h*direction,f,m,scheme,False)[0]
                minus=model.output(p0-h*direction,f,m,scheme,False)[0]
                check.append(dict(index=k,step=h,absolute_directional_error=float(
                    np.linalg.norm((plus-minus)/(2*h)-jm@v[k]))))
            sims=[]
            noise=np.random.default_rng(71).normal(size=len(ydiff))
            noise/=np.sqrt(np.mean(noise**2))
            for rms in (0.,1e-8,1e-6,1e-4):
                # unit mass-L2 radius used in threshold; do not use true pair displacement
                cutoff=max(1e-10,rms*np.sqrt(len(ydiff)))
                keep=s>cutoff
                meas=ydiff+rms*noise
                estimate=v[keep].T@((u[:,keep].T@meas)/s[keep])
                sims.append(dict(rms_wall_noise=rms, modes=int(keep.sum()),
                                 mass_difference_error_l2=float(np.linalg.norm(reduced-estimate)),
                                 mass_difference_relative_error=float(np.linalg.norm(reduced-estimate)/np.linalg.norm(reduced))))
            results.append(dict(seed=row['seed'],scheme=scheme,states=scores,
                mass_difference_l2=float(np.linalg.norm(dp)),observed_wall_max_difference=float(np.max(abs(ydiff))),
                midpoint_linearization_error_l2=float(np.linalg.norm(jm@reduced-ydiff)),
                directional_checks=check, reconstructions=sims))
    out=HERE/'observer.json'
    out.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    for scheme in NAMES:
        rows=[r for r in results if r['scheme']==scheme]
        spectra=np.array([s['singular_values'] for r in rows for s in r['states']])
        print(scheme,spectra.min(0),spectra.max(0))
        print('relative errors',np.array([[s['mass_difference_relative_error'] for s in r['reconstructions']]
                                         for r in rows]).round(4))
        print('wall gaps', [r['observed_wall_max_difference'] for r in rows])


if __name__=='__main__':
    main()
