"""Explicit multimodal-to-full400 initial probability field.

Independent research profile: a new initial law, exact legacy endpoint,
and one local reverse map. Quality/cost comparisons require a separate
admitted profile. The foundation encoder is not updated by this module.
"""
from dataclasses import dataclass
import re
import numpy as np
import qvi_batch as q
from natural400_common import MAX_BATCH,checked,owned,seal,finite_all

PROFILE="hepta.initial-law.boundary-mass.v1"
MODES=("legacy_exact","trainable_mixture")
ZDIM=4*768+4
MASS=40+8+1
SHAPES={"boundary_w":(8,ZDIM),"boundary_b":(8,),
        "mass_w":(8,MASS,ZDIM),"mass_b":(8,MASS),"mix":(8,)}
PARAMETERS=sum(int(np.prod(s)) for s in SHAPES.values())
DENSE_MACS_PER_EXAMPLE=8*ZDIM+8*MASS*ZDIM

def _prefix(mode):
    return PROFILE+".owner:"+mode

@dataclass(frozen=True)
class Owner:
    boundary_w:np.ndarray
    boundary_b:np.ndarray
    mass_w:np.ndarray
    mass_b:np.ndarray
    mix:np.ndarray
    mode:str
    identity:str
    def arrays(self):
        return tuple((name,getattr(self,name)) for name in SHAPES)
    def validate(self):
        if self.mode not in MODES:raise ValueError("Explicit initial-field mode")
        for name,shape in SHAPES.items():
            a=checked(getattr(self,name),shape,name)
            if name!="mix" and np.any(np.abs(a)>4):
                raise ValueError("Initial-field weight box [-4,4]")
        if np.any(self.mix<0) or np.any(self.mix>1):
            raise ValueError("Eight per-cell mixture coordinates in [0,1]")
        if self.mode=="legacy_exact" and np.any(self.mix!=0):
            raise ValueError("Fixed legacy mode has exactly zero mixture")
        if seal(_prefix(self.mode),self.arrays())!=self.identity:
            raise ValueError("Initial-field owner words changed")
        return self

def make_owner(boundary_w,boundary_b,mass_w,mass_b,mix,*,mode):
    if mode not in MODES:raise ValueError("Explicit initial-field mode")
    values=(boundary_w,boundary_b,mass_w,mass_b,mix)
    for (name,shape),a in zip(SHAPES.items(),values):checked(a,shape,name)
    arrays=tuple(owned(a) for a in values)
    return Owner(*arrays,mode,seal(_prefix(mode),zip(SHAPES,arrays))).validate()

def _state_owned(state):
    return q.State(*(owned(a) for a in state.arrays()))

def _mass(state):
    return np.concatenate((state.active,state.age,state.escape[:,:,None]),axis=2)

_NAMES=("body","encoded","adapter","embedding","missing","z","old_raw",
        "boundary_residual","mass_logits","probability","cold_mass",
        "deposition_derivative","raw")

@dataclass(frozen=True)
class Tape:
    owner:Owner
    source_manifest_sha256:str
    body:np.ndarray
    encoded:np.ndarray
    adapter:np.ndarray
    embedding:np.ndarray
    missing:np.ndarray
    z:np.ndarray
    old_raw:np.ndarray
    boundary_residual:np.ndarray
    mass_logits:np.ndarray
    probability:np.ndarray
    cold_mass:np.ndarray
    deposition_derivative:np.ndarray
    raw:np.ndarray
    state:object
    identity:str
    def arrays(self):
        a=tuple((name,getattr(self,name)) for name in _NAMES)
        return a+tuple(("state_"+name,value) for name,value in
          zip(("boundary","active","age","escape"),self.state.arrays()))
    def prefix(self):
        return PROFILE+".tape:"+self.owner.identity+":"+self.source_manifest_sha256
    def validate(self):
        if type(self.owner) is not Owner or type(self.state) is not q.State:
            raise TypeError("Exact initial-field owner and state")
        self.owner.validate()
        if re.fullmatch(r"[0-9a-f]{64}",self.source_manifest_sha256) is None:
            raise ValueError("Explicit executed-source manifest identity")
        n=len(self.embedding)
        shapes=((76,),(n,5),(8,6),(n,4,768),(n,4),(n,ZDIM),
                (n,8),(n,8),(n,8,MASS),(n,8,MASS),(n,8,MASS),
                (n,8,40),(n,8))
        for name,shape in zip(_NAMES,shapes):checked(getattr(self,name),shape,name)
        if not 1<=n<=MAX_BATCH:raise ValueError("Bounded nonempty batch")
        self.state.validate()
        if seal(self.prefix(),self.arrays())!=self.identity:
            raise ValueError("Initial-field retained words changed")
        return self

def forward(owner,body,encoded,adapter,embedding,missing,*,source_manifest_sha256):
    if type(owner) is not Owner:raise TypeError("Explicit initial-field owner")
    owner.validate()
    if type(embedding) is not np.ndarray or embedding.ndim!=3:
        raise ValueError("N by4 by768 embedding")
    n=len(embedding)
    if not 1<=n<=MAX_BATCH:raise ValueError("Bounded nonempty batch")
    for a,shape,name in ((body,(76,),"body"),(encoded,(n,5),"encoded"),
        (adapter,(8,6),"adapter"),(embedding,(n,4,768),"embedding"),
        (missing,(n,4),"missing")):checked(a,shape,name)
    if np.any(missing<0) or np.any(missing>1):
        raise ValueError("Input-derived missing fractions")
    if np.max(np.abs(np.sum(embedding*embedding,axis=2)-1))>1e-4:
        raise ValueError("Admitted unit-F32-promoted feature domain")
    if not isinstance(source_manifest_sha256,str) or re.fullmatch(
            r"[0-9a-f]{64}",source_manifest_sha256) is None:
        raise ValueError("Executed-source manifest SHA256")
    z=np.concatenate((embedding.reshape(n,3072),missing),axis=1)
    old_raw=np.broadcast_to(body[68:76],(n,8)).copy()
    old_raw+=encoded@adapter[:,:5].T+adapter[:,5]
    if owner.mode=="legacy_exact":
        # Invoke the exact old operations, without evaluating either new affine.
        state=q.initial_state(body,encoded,adapter)
        a=np.zeros((n,8),dtype="<f8")
        logits=np.zeros((n,8,MASS),dtype="<f8")
        probability=np.zeros_like(logits)
        cold=_mass(state)
        _,derivative=q.deposition(state.boundary)
        raw=old_raw.copy()
    else:
        a=z@owner.boundary_w.T+owner.boundary_b
        logits=np.einsum("ni,jki->njk",z,owner.mass_w)+owner.mass_b
        finite_all((a,logits))
        shifted=logits-logits.max(axis=2,keepdims=True)
        probability=np.exp(shifted)
        probability/=probability.sum(axis=2,keepdims=True)
        if np.any(probability<=0) or not np.isfinite(probability).all():
            raise FloatingPointError("Representable strictly positive initial law required")
        raw=old_raw+owner.mix[None,:]*a
        boundary=q.LOW+q.SPAN*q.sigmoid(raw)
        active,derivative=q.deposition(boundary)
        cold=np.concatenate((active,np.zeros((n,8,9),dtype="<f8")),axis=2)
        mass=(1-owner.mix[None,:,None])*cold+owner.mix[None,:,None]*probability
        # Trainable endpoint still has a one-sided mix derivative. Forward words
        # for exactly-zero cells come directly from the old implementation.
        zero=owner.mix==0
        if np.any(zero):
            legacy=q.initial_state(body,encoded,adapter)
            boundary[:,zero]=legacy.boundary[:,zero]
            mass[:,zero]=_mass(legacy)[:,zero]
            raw[:,zero]=old_raw[:,zero]
            cold[:,zero]=_mass(legacy)[:,zero]
            _,derivative=q.deposition(boundary)
        state=q.State(boundary,mass[:,:,:40],mass[:,:,40:48],mass[:,:,48])
        state.validate()
    arrays=tuple(owned(x) for x in
        (body,encoded,adapter,embedding,missing,z,old_raw,a,logits,
         probability,cold,derivative,raw))
    state=_state_owned(state)
    tape=Tape(owner,source_manifest_sha256,*arrays,state,"")
    identity=seal(tape.prefix(),tape.arrays())
    tape=Tape(owner,source_manifest_sha256,*arrays,state,identity).validate()
    return tape.state,tape

def pullback(tape,cotangent):
    """Consume the fully aggregated root-state cotangent exactly once."""
    if type(tape) is not Tape or type(cotangent) is not q.State:
        raise TypeError("Exact retained tape and explicit full-state cotangent")
    tape.validate();n=len(tape.embedding)
    for name,a,ref in zip(("boundary","active","age","escape"),
                         cotangent.arrays(),tape.state.arrays()):
        checked(a,ref.shape,name+" cotangent")
    if tape.owner.mode=="legacy_exact":
        bp,xp,ap=q.initial_pullback(tape.body,tape.encoded,tape.adapter,
                                   tape.state,cotangent)
        initial={name:np.zeros_like(value) for name,value in tape.owner.arrays()}
        result={"body":bp,"encoded":xp,"adapter":ap,"initial_weights":initial,
                "embedding":np.zeros_like(tape.embedding),
                "missing":np.zeros_like(tape.missing)}
        finite_all((bp,xp,ap,*initial.values(),result["embedding"],result["missing"]))
        return result
    lam=tape.owner.mix[None,:]
    qbar=_mass(cotangent)
    beta=cotangent.boundary+(1-lam)*np.sum(
             cotangent.active*tape.deposition_derivative,axis=2)
    rbar=beta*q.SPAN*q.sigmoid_derivative(tape.raw)
    abar=lam*rbar
    pbar=qbar-np.sum(qbar*tape.probability,axis=2,keepdims=True)
    vbar=lam[:,:,None]*tape.probability*pbar
    # Includes the boundary-residual term; omitting it gives a wrong endpoint VJP.
    lbar=np.sum(qbar*(tape.probability-tape.cold_mass),axis=2)
    lbar+=rbar*tape.boundary_residual
    initial={
        "boundary_w":abar.T@tape.z,"boundary_b":abar.sum(axis=0),
        "mass_w":np.einsum("njk,ni->jki",vbar,tape.z),
        "mass_b":vbar.sum(axis=0),"mix":lbar.sum(axis=0)}
    direct=abar@tape.owner.boundary_w+np.einsum(
               "njk,jki->ni",vbar,tape.owner.mass_w)
    body=np.zeros_like(tape.body);body[68:76]=rbar.sum(axis=0)
    adapter=np.concatenate((rbar.T@tape.encoded,rbar.sum(axis=0)[:,None]),axis=1)
    result={"body":body,"encoded":rbar@tape.adapter[:,:5],
            "adapter":adapter,"initial_weights":initial,
            "embedding":direct[:,:3072].reshape(n,4,768),
            "missing":direct[:,3072:]}
    finite_all((body,result["encoded"],adapter,*initial.values(),
                result["embedding"],result["missing"]))
    return result

def work(tape):
    tape.validate()
    dense=0 if tape.owner.mode=="legacy_exact" else len(tape.embedding)*DENSE_MACS_PER_EXAMPLE
    return {"initial_field_examples":len(tape.embedding),
            "initial_field_parameters":PARAMETERS,
            "initial_field_dense_MACs":dense,
            "extra_tariff_calibrated":False,
            "warm_initial_law":tape.owner.mode=="trainable_mixture" and bool(np.any(tape.owner.mix>0)),
            "foundation_encoder_updated":False}
