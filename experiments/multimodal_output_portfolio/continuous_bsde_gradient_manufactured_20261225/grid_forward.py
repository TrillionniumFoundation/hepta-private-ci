"""Local periodic three-point propagation with complete parameter tangent."""
from dataclasses import dataclass
import math
from config import T
from contracts import admit
from ledger_store import Tape,retain_vector
from profile import coefficients,terminal,readout
@dataclass
class Trace:
    request:object
    owner:object
    label:str
    steps:int
    h:float
    dx:float
    factor:float
    probabilities:tuple
    profile:dict
    layers:list
    weights:list
    weight_dx:list
    terminal_tangent:list
    result:dict
def forward(theta,context,m,kind,ledger,store,label,tangent):
    request=admit(theta,context,m,kind)
    if not isinstance(tangent,bool):raise ValueError("boolean tangent switch")
    steps=m*m//16;h,dx=T/steps,2*math.pi/m
    tape=Tape(store,label,m,steps,tangent)
    store.json(label+"/REQUEST.json",{"theta":request.theta,"context":context,
        "grid":m,"kind":kind,"steps":steps,"h":h,"dx":dx,"tangent":tangent})
    ledger.add("forward_calls")
    if tangent:ledger.add("tangent_calls")
    store.event("forward_entered",label=label,counts=ledger.snapshot())
    try:
        p=coefficients(request,ledger)
        factor=ledger.math("exp",-p["alpha"]*p["reward"]*h)
        diffusion=h*p["sigma"]**2/(dx*dx);drift=h*p["drift"]/(2*dx)
        pm,p0,pp=diffusion/2-drift,1-diffusion,diffusion/2+drift
        store.json(label+"/COEFFICIENTS.json",{
            "profile":p,"factor":factor,"probabilities":[pm,p0,pp]})
        if min(pm,p0,pp)<0 or not all(math.isfinite(z) for z in (pm,p0,pp,factor)):
            raise FloatingPointError("CFL/nonfinite coefficient")
        initial=[terminal(request,p,j*dx,ledger) for j in range(m)]
        u=[x[0] for x in initial]
        du=[[x[1][k] for x in initial] for k in range(6)]
        terminal_tangent=[row[:] for row in du]
        layers=[u[:]];tape.layer(u,du if tangent else None);jac=p["jacobian"]
        for step in range(steps):
            new=[0.0]*m;nd=[[0.0]*m for _ in range(6)] if tangent else None
            for j in range(m):
                ledger.add("stencil_cells");jm,jp=(j-1)%m,(j+1)%m
                stencil=pm*u[jm]+p0*u[j]+pp*u[jp]
                new[j]=factor*stencil;ledger.done("stencil_cells")
                if tangent:
                    for k in range(6):
                        ledger.add("tangent_cells")
                        local=(h*p["sigma"]*jac["sigma"][k]/(dx*dx)*
                               (u[jm]-2*u[j]+u[jp])+
                               h*jac["drift"][k]/(2*dx)*(u[jp]-u[jm]))
                        nd[k][j]=(factor*(pm*du[k][jm]+p0*du[k][j]+pp*du[k][jp]+local)
                                  -p["alpha"]*h*jac["reward"][k]*new[j])
                        ledger.done("tangent_cells")
            u,du=new,nd;layers.append(u[:]);tape.layer(u,du if tangent else None)
            if (step+1)%32==0 or step+1==steps:
                store.event("forward_prefix",label=label,completed_steps=step+1,
                            counts=ledger.snapshot())
        weights,weight_dx=readout(p,m,dx,ledger)
        moment=ledger.sum(w*v for w,v in zip(weights,u))
        ux=ledger.sum(w*v for w,v in zip(weight_dx,u))
        retain_vector(store,label+"/readout_weights.f64le",weights)
        retain_vector(store,label+"/readout_dx.f64le",weight_dx)
        store.json(label+"/READOUT_BEFORE_LOG.json",{"moment":moment,"x_derivative":ux})
        if not math.isfinite(moment) or moment<=0:
            raise FloatingPointError("nonpositive projected moment")
        utility=-ledger.math("log",moment)/p["alpha"]
        mg=ug=None
        if tangent:
            mg=[ledger.sum(w*v for w,v in zip(weights,du[k]))+ux*jac["x0"][k]
                for k in range(6)]
            ug=[-v/(p["alpha"]*moment) for v in mg]
            retain_vector(store,label+"/moment_gradient.f64le",mg)
            retain_vector(store,label+"/utility_gradient.f64le",ug)
        result={"moment":moment,"utility":utility,"moment_gradient":mg,
            "utility_gradient":ug,"x_derivative":ux,"terminal_min":min(layers[0]),
            "final_min":min(u),"mass_readout":ledger.sum(weights)}
        ledger.done("forward_calls")
        if tangent:ledger.done("tangent_calls")
        store.json(label+"/RETURN.json",{"result":result,"work":ledger.snapshot()})
        store.event("forward_return_retained",label=label,counts=ledger.snapshot())
        return Trace(request,object(),label,steps,h,dx,factor,(pm,p0,pp),p,layers,
                     weights,weight_dx,terminal_tangent,result)
    finally:tape.close()
