"""Fixed, target-free N=2 sine fixtures and admissible directions."""
import numpy as np

N=2
H=2.0**-13
ATOL=1e-8
RTOL=2e-5
DEPTH=16

def sine(shape,phase,frequency):
    index=np.arange(int(np.prod(shape)),dtype=np.float64).reshape(shape)
    return np.sin((index+1)*frequency+phase).astype("<f8",copy=False)

def direction(shape,phase,frequency):
    value=sine(shape,phase,frequency)
    length=np.sqrt(np.sum(value*value))
    if not np.isfinite(length) or length<=0:
        raise ValueError("Fixed direction has no finite nonzero norm")
    return np.array(value/length,dtype="<f8",order="C",copy=True)

def unit_modalities(value):
    norms=np.sqrt(np.sum(value*value,axis=2,keepdims=True))
    if not np.isfinite(norms).all() or np.any(norms<=0):
        raise ValueError("Fixed feature normalization is undefined")
    return np.array(value/norms,dtype="<f8",order="C",copy=True)

def tangent(embedding,phase,frequency):
    raw=sine(embedding.shape,phase,frequency)
    projected=raw-np.sum(raw*embedding,axis=2,keepdims=True)*embedding
    length=np.sqrt(np.sum(projected*projected))
    if not np.isfinite(length) or length<=0:
        raise ValueError("Fixed embedding tangent is undefined")
    return np.array(projected/length,dtype="<f8",order="C",copy=True)

def zero_sum(shape,phase,frequency):
    value=sine(shape,phase,frequency)
    value-=value.mean(axis=2,keepdims=True)
    return np.array(value/np.sqrt(np.sum(value*value)),dtype="<f8",order="C",copy=True)

def build():
    embedding=unit_modalities(sine((N,4,768),.11,.013))
    missing=np.array([[.125,.25,.375,.5],[.625,.75,.875,.25]],dtype="<f8")
    weights={"stem_w":.08*sine((4,4,768),.17,.019),
             "stem_b":.04*sine((4,4),.23,.31),
             "fusion_w":.06*sine((5,20),.29,.071),
             "fusion_b":.03*sine((5,),.37,.43)}
    boundary=-.25+.04*sine((N,8),.41,.37)
    active=2+sine((N,8,40),.43,.17)
    age=2+sine((N,8,8),.47,.23)
    active=.65*active/active.sum(axis=2,keepdims=True)
    age=.20*age/age.sum(axis=2,keepdims=True)
    escape=np.full((N,8),.15,dtype="<f8")
    body=.12*sine((76,),.53,.23)
    adapter=.08*sine((8,6),.59,.29)
    input_directions={
        "stem_w":direction((4,4,768),.61,.031),
        "stem_b":direction((4,4),.67,.41),
        "fusion_w":direction((5,20),.71,.113),
        "fusion_b":direction((5,),.73,.47),
        "embedding":tangent(embedding,.79,.023),
        "missing":direction((N,4),.83,.53)}
    readout_directions={
        "boundary":{"boundary":direction((N,8),.89,.31),
                    "active":np.zeros_like(active),"age":np.zeros_like(age),
                    "escape":np.zeros_like(escape)},
        "active_zero_sum":{"boundary":np.zeros_like(boundary),
                    "active":zero_sum(active.shape,.97,.137),"age":np.zeros_like(age),
                    "escape":np.zeros_like(escape)},
        "age_zero_sum":{"boundary":np.zeros_like(boundary),
                    "active":np.zeros_like(active),"age":zero_sum(age.shape,1.01,.211),
                    "escape":np.zeros_like(escape)}}
    escape_direction=direction((N,8),1.07,.41)
    readout_directions["escape_compensated"]={
        "boundary":np.zeros_like(boundary),
        "active":np.broadcast_to(-escape_direction[:,:,None]/40,active.shape).copy(),
        "age":np.zeros_like(age),"escape":escape_direction}
    chain_directions={
        "body":direction((76,),1.13,.17),
        "adapter":direction((8,6),1.19,.31),
        "stem_w":direction((4,4,768),1.23,.027),
        "fusion_w":direction((5,20),1.29,.097),
        "embedding":tangent(embedding,1.31,.037)}
    return {"embedding":embedding,"missing":missing,"weights":weights,
        "state":{"boundary":boundary,"active":active,"age":age,"escape":escape},
        "body":body,"adapter":adapter,
        "input_cotangent":.3*sine((N,5),1.37,.29),
        "readout_cotangent":.4*sine((N,16),1.41,.23),
        "chain_cotangent":.2*sine((N,16),1.43,.31),
        "input_directions":input_directions,
        "readout_directions":readout_directions,
        "chain_directions":chain_directions}

def arrays(fixture):
    result={}
    def visit(prefix,value):
        if type(value) is dict:
            for key,item in value.items():visit(prefix+"__"+key if prefix else key,item)
        elif type(value) is np.ndarray:result[prefix]=value
        else:raise TypeError("Only fixed array fixtures may be retained")
    visit("",fixture)
    return result

def changed_embedding(embedding,delta):
    # The retraction derivative is the admitted tangent. Perturbed inputs
    # retain unit norm rather than using an unnormalized embedding probe.
    return unit_modalities(embedding+delta)
