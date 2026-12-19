#!/usr/bin/env python3
"""Independent NumPy/SciPy frozen Hepta/residual forward; no parameter updates."""
import math
import numpy as np
from scipy.special import erfcx, expit, log_ndtr

class FrozenForward:
    def __init__(self,state,adapter,mode,arm):
        self.s={k:np.asarray(v,dtype="float64") for k,v in state.items()}
        self.drive={k:np.asarray(v,dtype="float64") for k,v in adapter["drive"].items()}
        self.delta={k:np.asarray(v,dtype="float64") for k,v in adapter["delta"].items()}
        if mode not in ("hepta","ordinary") or arm not in ("latest","initial_only"):
            raise ValueError("model identity")
        self.mode,self.arm,self.linear_macs=mode,arm,0
    def affine(self,x,key,table=None):
        table=self.s if table is None else table
        w=table[key+".weight"]; b=table.get(key+".bias",0.)
        self.linear_macs+=len(x)*w.shape[0]*w.shape[1]
        return x@w.T+b
    def core(self,x,state):
        c,v,a,e=state; s=self.s; dt=.5
        centered=x-x.mean(1,keepdims=True)
        signal=centered/np.sqrt((centered**2).mean(1,keepdims=True)+1e-5)
        signal=signal*s["core.norm.weight"]+s["core.norm.bias"]
        recovery,regen=np.split(expit(self.affine(np.concatenate([signal,c],1),"core.gates")),2,1)
        sp=lambda key:np.logaddexp(0.,s["core."+key])
        mu=s["core.bias"]+np.tanh(self.affine(signal,"core.drift"))-sp("recovery")*recovery*v+sp("regeneration")*regen*e-a
        sigma,barrier=sp("diffusion")+1e-4,sp("boundary")+1e-4
        d=barrier-v
        if self.mode=="hepta":
            safe=np.where(d>0,d,1.); scale=sigma*math.sqrt(dt)
            z,rz=(mu*dt-safe)/scale,(-mu*dt-safe)/scale
            mills=-math.log(2.)-.5*z*z+np.log(erfcx(np.maximum(-rz/math.sqrt(2.),0.)))
            direct=2*mu*safe/(sigma*sigma)+log_ndtr(rz)
            ilog=np.where(rz<=0,mills,direct)
            logcdf=np.minimum(np.logaddexp(log_ndtr(z),ilog),0.)
            event=np.where(d>0,np.exp(logcdf),1.)
            survive=np.where(d>0,-np.expm1(logcdf),0.)
            image=np.where(d>0,np.exp(ilog),0.)
            nv=(v+mu*dt)*survive-2*np.maximum(d,0)*image
        else:
            event=expit((dt*mu-d)/(sigma*math.sqrt(dt)))
            nv=(1-event)*(v+dt*mu)
        na=a*np.exp(-sp("decay")*dt)+sp("adaptation")*event
        candidate=np.tanh(self.affine(signal,"core.cin")+self.affine(c,"core.cs"))
        write=1-(1-event)*np.exp(-sp("rate")*dt)
        nc=(1-write)*c+write*candidate
        return x+self.affine(nc,"core.out"),(nc,nv,na,event)

    def initial(self,observations):
        encoded=[np.tanh(self.affine(x,f"enc.{m}")) for m,x in enumerate(observations)]
        h=np.tanh(self.affine(np.concatenate(encoded,1),"fuse")); zero=np.zeros_like(h)
        z,state=self.core(h,(h,zero,zero,zero))
        return [z.copy() for _ in range(4)],[tuple(x.copy() for x in state) for _ in range(4)],[z.copy() for _ in range(4)]
    def advance(self,state,action,noise):
        z,cores,anchor=list(state[0]),list(state[1]),state[2]
        others=z if self.arm=="latest" else anchor
        context=np.concatenate([z[action],*cores[action],*[others[j] for j in range(4) if j!=action]],1)
        proposed,cores[action]=self.core(np.tanh(self.affine(context,str(action),self.drive)),cores[action])
        z[action]=z[action]+np.tanh(self.affine(proposed,str(action),self.delta))+noise
        return z,cores,anchor
    def tree(self,observations,directions,nodes,noise=.2):
        xs=[np.asarray(x,dtype="float32").astype("float64") for x in observations]
        vectors=np.asarray(directions,dtype="float32")
        states=[self.initial(xs)]
        for row in nodes[1:]:
            eps=(np.float32(row["sign"]*noise)*vectors[row["action"]]).astype("float64")
            states.append(self.advance(states[row["parent"]],row["action"],eps))
        z=np.stack([np.stack(s[0],1) for s in states])
        cores=np.stack([np.stack([np.stack(t,1) for t in s[1]],1) for s in states])
        if not np.isfinite(z).all() or not np.isfinite(cores).all():
            raise ArithmeticError("nonfinite frozen forward")
        return z,cores

def head_features(z,state):
    return [np.tanh(z[:,m]@np.asarray(state[f"heads.{m}.0.weight"],dtype="float64").T+
                    np.asarray(state[f"heads.{m}.0.bias"],dtype="float64")) for m in range(4)]

def quality(features,theta,targets,split_parameters):
    raw=[h@w.T+b for h,(w,b) in zip(features,split_parameters(theta))]
    logits=raw[0].reshape(-1,4,8)
    top=logits.max(2); lse=top+np.log(np.exp(logits-top[:,:,None]).sum(2))
    label=targets[0].reshape(-1,4,8).argmax(2)
    picked=np.stack([logits[:,k,:][:,label[:,k]] for k in range(4)],2)
    ce=(lse[:,None,:]-picked).mean(2)/math.log(8)
    pred=[raw[0],np.tanh(raw[1]),expit(raw[2]),expit(raw[3])]
    losses=np.stack([ce]+[((pred[m][:,None,:]-targets[m][None,:,:])**2).mean(2)/(1. if m==1 else .25) for m in range(1,4)],2)
    q=np.exp(-losses); u=.55*q.mean(2)+.45*q.prod(2)
    return u,losses,pred

def request_head_vjp(features,pred,losses,targets,cotangent):
    q=np.exp(-losses); du=-(.55/4*q+.45*q.prod(2)[:,:,None])
    logits=pred[0].reshape(-1,4,8); shifted=logits-logits.max(2,keepdims=True)
    prob=np.exp(shifted); prob/=prob.sum(2,keepdims=True)
    parts=[]
    for m in range(4):
        g=cotangent*du[:,:,m]
        if m==0:
            raw=(prob.reshape(-1,32)*g.sum(1)[:,None]-g@targets[0])/(4*math.log(8))
        else:
            out=pred[m]; derivative=1-out*out if m==1 else out*(1-out)
            scale=2/(out.shape[1]*(1. if m==1 else .25))
            raw=scale*derivative*(out*g.sum(1)[:,None]-g@targets[m])
        parts.extend(((raw[:,:,None]*features[m][:,None,:]).reshape(len(raw),-1),raw))
    return np.concatenate(parts,1)
