"""Exact loss after profiling a multivariate ridge head at each finite grid point."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from model import BOUND, FEATURE_SCALE, forward


class Profile:
    def __init__(self, embeddings, target):
        """embeddings[i,k] is the complete terminal feature row if neuron i emits code k."""
        n, states, width = embeddings.shape
        rows = np.concatenate([embeddings, np.ones((n,states,1))], axis=-1)
        self.d = width + 1
        self.c = target.shape[1]
        self.lower = np.tril_indices(self.d)
        self.upper = self.lower[::-1]
        self.g_len = len(self.lower[0])
        # Only one symmetric triangle is needed, and dyadic encoded features sum exactly here.
        gram = rows[...,self.lower[0]] * rows[...,self.lower[1]]
        cross = (rows[:,:,:,None] * target[:,None,None,:]).reshape(n,states,-1)
        self.stats = np.concatenate([gram,cross],axis=-1)
        self.delta = np.diff(self.stats,axis=1)
        self.rows = np.arange(n)
        self.target_energy = np.square(target).sum()
        self.reg = np.eye(self.d)
        self.reg[-1,-1] = 0.

    def losses(self,offset,slope,cuts,bound):
        base_codes=np.searchsorted(cuts,offset-bound*slope,side='right')
        left_sum = self.stats[self.rows,base_codes].sum(axis=0)
        jumps=np.zeros((2*bound+1,self.stats.shape[-1]))
        for positive in (False,True):
            ids=np.flatnonzero(slope>0 if positive else slope<0)
            if not len(ids):
                continue
            a,x=offset[ids,None],slope[ids,None]
            transition = -((a-cuts)//x) if positive else (a-cuts)//(-x)+1
            rows,levels=np.nonzero((transition>-bound)&(transition<=bound))
            changes = self.delta[ids[rows],levels]
            if not positive:
                changes = -changes
            # Sum all changes at each signed grid index before solving. Partitioning sorted events
            # avoids adding the same d-by-c and triangular Gram arrays with Python loops.
            locations = transition[rows,levels]+bound
            if len(locations):
                order=np.argsort(locations,kind='stable')
                places=locations[order]
                starts=np.r_[0,np.flatnonzero(places[1:]!=places[:-1])+1]
                jumps[places[starts]] += np.add.reduceat(changes[order],starts,axis=0)
        # Entirely unchanged Gram rows have the same profiled value; solve only at a new state.
        active=np.r_[0,np.flatnonzero(np.any(jumps[1:]!=0,axis=1))+1]
        accum=left_sum+np.cumsum(jumps[active],axis=0)
        matrices=np.zeros((len(active),self.d,self.d))
        matrices[:,self.lower[0],self.lower[1]]=accum[:,:self.g_len]
        matrices[:,self.upper[0],self.upper[1]]=accum[:,:self.g_len]
        matrices+=self.reg
        rhs=accum[:,self.g_len:].reshape(len(active),self.d,self.c)
        coef=np.linalg.solve(matrices,rhs)
        loss=self.target_energy-np.einsum('ijk,ijk->i',rhs,coef)
        return np.repeat(loss,np.diff(np.r_[active,len(jumps)]))

    def choose(self,offset,slope,cuts,prior,bound=BOUND):
        losses=self.losses(offset,slope,cuts,bound)
        slack=5e-11*(1+abs(losses.min()))
        winners=np.flatnonzero(losses<=losses.min()+slack)-bound
        return int(winners[np.argmin(np.abs(winners-prior))])


def move_unit(z,x,weights,cost,t,order):
    for k in order.permutation(x.shape[1]):
        other=z-x[:,k]*weights[k]
        weights[k]=cost.choose(other,x[:,k],t.cuts,weights[k])
        z=other+x[:,k]*weights[k]
    return z


def profiled_sweep(x,target,w1,w2,t,order):
    z1,h1,z2,_=forward(x,w1,w2,t)
    for j in order.permutation(w1.shape[1]):
        pair=slice(2*j,2*j+2)
        rest=z2-h1[:,pair]@w2[pair]
        emissions=[]
        for value in t.values:
            candidate=rest+value@w2[pair]
            emissions.append(t.values[t.codes(candidate)].reshape(len(x),-1)/FEATURE_SCALE)
        profile=Profile(np.stack(emissions,axis=1),target)
        z1[:,j]=move_unit(z1[:,j],x,w1[:,j],profile,t,order)
        h1[:,pair]=t.values[t.codes(z1[:,j])]
        z2=rest+h1[:,pair]@w2[pair]
    h2=t.values[t.codes(z2)].reshape(len(x),-1)/FEATURE_SCALE
    for j in order.permutation(w2.shape[1]):
        pair=slice(2*j,2*j+2)
        emissions=np.repeat(h2[:,None,:],len(t.values),axis=1)
        emissions[:,:,pair]=t.values[None,:,:]/FEATURE_SCALE
        profile=Profile(emissions,target)
        z2[:,j]=move_unit(z2[:,j],h1,w2[:,j],profile,t,order)
        h2[:,pair]=t.values[t.codes(z2[:,j])]/FEATURE_SCALE
