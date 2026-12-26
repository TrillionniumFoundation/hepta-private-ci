"""Persistent finite-grid neuron driven by frozen equity and abandonment-option forces."""
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np
from scipy.optimize import minimize

BASE = Path(__file__).resolve().parents[1]/"persistent_passage_20261225"
sys.path.insert(0,str(BASE))
from persistent import Grid, Observation, PersistentWrite
from em import surrogate_value_gradient


class CoupledWrite(PersistentWrite):
    def __init__(self, observation, grid, curves, *, lam=.1, memory="persistent", tail_budget=1e-13):
        features = np.asarray(observation.features,dtype=float)
        if features.ndim != 3:
            raise ValueError("N x K x input features required")
        augmented = np.concatenate((features,np.zeros(features.shape[:2]+(2,))),axis=-1)
        super().__init__(Observation(augmented,observation.durations,observation.symbols,observation.labels),
                         grid,lam=lam,memory=memory,tail_budget=tail_budget)
        call,put,nodes = [np.array(curves[key],dtype=float,copy=True) for key in ("call","put","nodes")]
        if (any(a.shape != (grid.cells,) or not np.isfinite(a).all() for a in (call,put,nodes))
                or np.any(call < 0) or np.any(put <= 0)
                or np.max(abs(nodes-grid.spacing*np.arange(1,grid.cells+1))) > 2e-13):
            raise ValueError("finite fixed financial fields on the exact declared grid required")
        self.input_dim = features.shape[-1]
        field = np.broadcast_to(self.X[:,:,None,:],(self.n,self.steps,grid.cells,self.dim)).copy()
        field[:,:,:,-2],field[:,:,:,-1] = -call,-put
        field.setflags(write=False)
        self.F = field
        self.source_view = SimpleNamespace(X=field.transpose(0,2,1,3).reshape(-1,self.steps,self.dim),
            n=self.n*grid.cells,steps=self.steps,dim=self.dim,grid=grid,lam=self.lam)
        self.source_view.X.setflags(write=False)
        self.call,self.put = call,put
        call.setflags(write=False)
        put.setflags(write=False)

    def _operator(self, value, up, down, mark, diagonal):
        extra = (1,)*(value.ndim-3)
        shape = lambda rate:rate.reshape((self.n,1,rate.shape[1])+extra)
        out = value*shape(diagonal)
        out[:,:,1:,...] += value[:,:,:-1,...]*shape(up[:,:-1])
        out[:,:,:-1,...] += value[:,:,1:,...]*shape(down[:,1:])
        out[:,:,-1,...] += value[:,:,-1,...]*up[:,-1].reshape((self.n,1)+extra)
        crossing = value[:,:,0,...].sum(axis=1)*down[:,0].reshape((self.n,)+extra)
        out[np.arange(self.n),mark,self.grid.reset_index,...] += crossing
        return out

    def drift(self, weights):
        w = np.asarray(weights,dtype=float)
        if w.shape != (self.dim,) or not np.isfinite(w).all() or np.any(w[-2:] < 0):
            raise ValueError("finite weights and nonnegative Call/Put force coefficients required")
        with np.errstate(over="ignore",invalid="ignore"):
            mu = self.F@w
        self.grid.rates(mu)
        return mu

    def _forward(self, weights, mode):
        mu = self.drift(weights)
        channels = self.dim if mode == "gradient" else 3*self.steps*self.grid.cells
        if mode != "none" and self.n*2*self.grid.cells*channels > 8_000_000:
            raise ValueError("forward auxiliary tensor exceeds 8 million element contract")
        value = np.zeros((self.n,2,self.grid.cells))
        value[np.arange(self.n),self.match[:,0],self.grid.reset_index] = 1.
        moment = np.zeros(value.shape+(channels,)) if mode != "none" else None
        index = np.arange(self.grid.cells)
        for j,(chunks,poisson) in enumerate(self.plans):
            if self.memory == "restart" and j:
                mass = value.sum(axis=2)
                value.fill(0)
                value[:,:,self.grid.reset_index] = mass
                if moment is not None:
                    first = moment.sum(axis=2)
                    moment.fill(0)
                    moment[:,:,self.grid.reset_index,:] = first
            up,down,dup,ddown = (r/self.grid.uniform_rate for r in self.grid.rates(mu[:,j]))
            stay,mark = 1-up-down,self.match[:,j+1]
            if np.any(stay <= 0):
                raise ArithmeticError("fixed uniformization margin violated")
            columns = 3*(j*self.grid.cells+index)
            for _ in range(chunks):
                power = value
                value = poisson[:,0,None,None]*power
                if moment is not None:
                    first = moment
                    moment = poisson[:,0,None,None,None]*first
                for k in range(1,poisson.shape[1]):
                    if moment is not None:
                        next_first = self._operator(first,up,down,mark,stay)
                        if mode == "gradient":
                            source = power[:,:,:,None]*self.F[:,j,None,:,:]
                            next_first += self._operator(source,dup,ddown,mark,-dup-ddown)
                        else:
                            next_first[:,:,np.minimum(index+1,self.grid.cells-1),columns] += power*up[:,None,:]
                            next_first[:,:,index[:-1],columns[1:]+1] += power[:,:,1:]*down[:,None,1:]
                            next_first[np.arange(self.n),mark,self.grid.reset_index,columns[0]+1] += (
                                power[:,:,0].sum(axis=1)*down[:,0])
                            next_first[:,:,index,columns+2] += power*stay[:,None,:]
                        first = next_first
                    power = self._operator(power,up,down,mark,stay)
                    value += poisson[:,k,None,None]*power
                    if moment is not None:
                        moment += poisson[:,k,None,None,None]*first
        error = abs(value.sum(axis=(1,2))-1)
        if (not np.isfinite(value).all() or np.any(value < 0)
                or np.any(error > self.tail_bound+2e-11)
                or (moment is not None and not np.isfinite(moment).all())):
            raise ArithmeticError("source-dependent filter invariant failed")
        return value,moment,error

    def state(self, weights, *, gradient=False):
        return self._forward(weights,"gradient" if gradient else "none")

    def source_counts(self, weights):
        value,moment,error = self._forward(weights,"counts")
        evidence = value[:,1,:].sum(axis=1)
        if np.any(evidence < 1e-180) or np.any(moment < 0):
            raise ArithmeticError("source-count posterior outside numerical contract")
        counts = (moment[:,1,:,:].sum(axis=1)/evidence[:,None]).reshape(
            self.n,self.steps,self.grid.cells,3)
        cap = sum(chunks*(poisson.shape[1]-1) for chunks,poisson in self.plans)
        if not np.isfinite(counts).all() or np.any(counts.sum(axis=(1,2,3)) > cap*(1+1e-10)):
            raise ArithmeticError("source-count posterior exceeds finite event cap")
        return dict(counts=counts,evidence=evidence,event_cap=int(cap),max_mass_error=float(error.max()))

    def surrogate(self, weights, counts):
        if np.shape(counts) != (self.n,self.steps,self.grid.cells,3):
            raise ValueError("N x K x source-position x direction counts required")
        local = np.asarray(counts).transpose(0,2,1,3).reshape(-1,self.steps,3)
        return surrogate_value_gradient(self.source_view,weights,local)

    def em_step(self, weights, lower, upper, *, maxiter=100, max_backtracks=30):
        w = np.array(weights,dtype=float,copy=True)
        lower,upper = np.asarray(lower,dtype=float),np.asarray(upper,dtype=float)
        if (w.shape != (self.dim,) or lower.shape != w.shape or upper.shape != w.shape
                or not all(np.isfinite(a).all() for a in (w,lower,upper))
                or np.any(lower > upper) or np.any(w < lower) or np.any(w > upper)
                or np.any(lower[-2:] < 0)):
            raise ValueError("finite valid force parameter box required")
        if any(isinstance(a,bool) or not isinstance(a,int) or a < 1 for a in (maxiter,max_backtracks)):
            raise ValueError("positive integer solve budgets required")
        with np.errstate(over="ignore",invalid="ignore"):
            bound = np.maximum(abs(np.minimum(self.F*lower,self.F*upper).sum(axis=-1)),
                               abs(np.maximum(self.F*lower,self.F*upper).sum(axis=-1)))
        if not np.isfinite(bound).all() or np.any(bound > self.grid.drift_limit*(1+2e-14)):
            raise ValueError("entire coefficient box must fit the original fixed Lambda")
        posterior = self.source_counts(w)
        counts = posterior["counts"]
        before,q_before = self.objective(w),self.surrogate(w,counts)[0]
        solved = minimize(lambda p:self.surrogate(p,counts),w,jac=True,method="L-BFGS-B",
            bounds=list(zip(lower,upper)),options={"maxiter":maxiter,"ftol":1e-13,"gtol":1e-9,"maxls":30})
        proposal = np.asarray(solved.x)
        if not np.isfinite(proposal).all() or np.any(proposal < lower) or np.any(proposal > upper):
            raise ArithmeticError("invalid conditional optimizer proposal")
        q_proposed,g_proposed = self.surrogate(proposal,counts)
        stationarity = float(np.max(abs(proposal-np.clip(proposal-g_proposed,lower,upper))))
        updated,after,q_after,alpha,accepted,trials = w.copy(),before,q_before,0.,False,0
        for bt in range(max_backtracks):
            amount = .5**bt
            trial = w+amount*(proposal-w)
            qt,ft = self.surrogate(trial,counts)[0],self.objective(trial)
            trials += 1
            if qt <= q_before and ft <= before:
                updated,after,q_after,alpha,accepted = trial,ft,qt,amount,True
                break
        converged = bool(solved.success and stationarity <= 1e-7 and accepted and alpha == 1.)
        return updated,dict(before=before,after=after,q_before=q_before,q_after=q_after,
            q_proposed=q_proposed,accepted=accepted,step_alpha=alpha,
            m_step_solver_success=bool(solved.success),m_step_converged=converged,
            m_step_message=str(solved.message),m_step_iterations=int(getattr(solved,"nit",0)),
            m_step_projected_gradient=stationarity,posterior_event_total=float(counts.sum()),
            surrogate_calls=int(solved.nfev)+2+trials,observed_calls=1+trials,
            update_kind="conditional_M_step" if converged else "GEM_or_no_progress")


def load_curves(path=None):
    path = Path(path) if path else Path(__file__).with_name("CURVES.json")
    value = json.loads(path.read_text())
    if value.get("schema") != "hepta.hcsn.coupled-force.frozen-financial-curves.v1":
        raise ValueError("declared financial curve schema required")
    return value
