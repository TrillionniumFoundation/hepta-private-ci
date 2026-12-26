"""Exact original 17 blocks plus five separately retained initial-field blocks."""
import numpy as np
import natural400_core as old_core
import initial_field_core as core
import initial_field as initial
import natural400_input as inp
import natural400_heads as heads
from natural400_common import owned,checked,finite_all
INPUT=tuple(inp.SHAPES)
HEAD=tuple(name+str(m) for m in range(4) for name in ("head_w","head_b"))
CONTROL=tuple(core.SHAPES)
ADDED=tuple("initial_"+name for name in initial.SHAPES)
NAMES=INPUT+HEAD+CONTROL+ADDED
ORIGINAL_NAMES=NAMES[:17]
SHAPES={**inp.SHAPES,
    **{"head_w"+str(m):(d,16) for m,d in enumerate(heads.DIMENSIONS)},
    **{"head_b"+str(m):(d,) for m,d in enumerate(heads.DIMENSIONS)},
    **core.SHAPES,**{"initial_"+k:s for k,s in initial.SHAPES.items()}}
WORDS=2056135
H=2.**-13
ATOL,RTOL=1e-8,2e-5

def admit_words(words):
    if type(words) is not dict or tuple(words)!=NAMES:
        raise ValueError("Twenty-two complete ordered parameter blocks")
    if sum(a.size for a in words.values())!=WORDS:raise ValueError("2,056,135 parameter words")
    for name in NAMES:
        a=checked(words[name],SHAPES[name],name)
        lo,hi=(0.,1.) if name=="initial_mix" else (
            (-16.,16.) if name in CONTROL else (-4.,4.))
        if np.any(a<lo) or np.any(a>hi):raise ValueError("Original coordinate box: "+name)
    return words

def original_owner(words):
    if tuple(words)!=ORIGINAL_NAMES:raise ValueError("Original ordered seventeen blocks")
    iw=inp.weights(*(words[k] for k in INPUT))
    ho=heads.make_owner(tuple(words["head_w"+str(m)] for m in range(4)),
                        tuple(words["head_b"+str(m)] for m in range(4)))
    return old_core.make_owner(iw,ho,*(words[k] for k in CONTROL))

def owner(words):
    admit_words(words)
    iw=inp.weights(*(words[k] for k in INPUT))
    ho=heads.make_owner(tuple(words["head_w"+str(m)] for m in range(4)),
                        tuple(words["head_b"+str(m)] for m in range(4)))
    io=initial.make_owner(*(words["initial_"+k] for k in initial.SHAPES),
                          mode="trainable_mixture")
    return core.make_owner(iw,ho,io,*(words[k] for k in CONTROL))

def flatten_gradient(result):
    out={k:result["input_weights"][k] for k in INPUT}
    for m in range(4):
        out["head_w"+str(m)]=result["head_weights"][m]
        out["head_b"+str(m)]=result["head_biases"][m]
    out.update({k:result[k] for k in CONTROL})
    out.update({"initial_"+k:result["initial_weights"][k] for k in initial.SHAPES})
    if tuple(out)!=NAMES:raise ValueError("Complete expanded gradient layout")
    for k in NAMES:checked(out[k],SHAPES[k],k+" bar")
    return out

def sine(shape,phase,frequency):
    index=np.arange(int(np.prod(shape)),dtype="<f8").reshape(shape)
    return np.sin((index+1)*frequency+phase)

def directions(words,embedding):
    """Fixed centered directions; zero at box faces, no post-clamp normalization."""
    admit_words(words);result={};notes={}
    for j,name in enumerate(NAMES):
        a=words[name];raw=sine(a.shape,.71+.037*j,.0173+.00007*j)
        norm=float(np.sqrt(np.sum(raw*raw)))
        if not np.isfinite(norm) or norm<=0:raise ValueError("Fixed direction norm")
        raw=raw/norm
        lo,hi=(0.,1.) if name=="initial_mix" else (
            (-16.,16.) if name in CONTROL else (-4.,4.))
        slack=np.minimum(a-lo,hi-a);limit=np.maximum(0.,slack)/(2*H)
        d=np.copysign(np.minimum(np.abs(raw),limit),raw)
        if not np.any(d!=0):raise ValueError("Unexercised all-zero direction: "+name)
        for sign in (-1.,1.):
            changed=a+sign*H*d
            if np.any(changed<lo) or np.any(changed>hi):
                raise ValueError("Centered direction exceeds original box")
        result[name]=owned(d)
        notes[name]={"nonzero_coordinates":int(np.count_nonzero(d)),
            "word_count":int(d.size),"l2_norm":float(np.sqrt(np.sum(d*d))),
            "box_face_coordinates_held":int(np.count_nonzero(slack==0)),
            "no_post_clamp_renormalization":True}
    e=checked(embedding,(2,4,768),"saved real embedding")
    raw=sine(e.shape,1.79,.023);raw/=np.sqrt(np.sum(raw*raw))
    square=np.sum(e*e,axis=2,keepdims=True)
    if np.any(square<=0):raise ValueError("Nonzero retained embedding rows")
    de=raw-e*(np.sum(e*raw,axis=2,keepdims=True)/square)
    finite_all((de,))
    if not np.any(de!=0):raise ValueError("Unexercised embedding tangent")
    for sign in (-1.,1.):
        changed=e+sign*H*de
        if np.max(np.abs(np.sum(changed*changed,axis=2)-1))>1e-4:
            raise ValueError("Fixed tangent leaves admitted input domain")
    notes["embedding_tangent"]={"projection_uses_actual_saved_squared_norm":True,
        "maximum_pairing_residual":float(np.max(np.abs(np.sum(e*de,axis=2)))),
        "l2_norm":float(np.sqrt(np.sum(de*de))),"no_feature_renormalization":True}
    return result,owned(de),notes

def shifted(words,name,direction,sign,step=H):
    if name not in NAMES or sign not in (-1,1) or step not in (H,H/2):raise ValueError("Fixed signed trial")
    result={k:owned(v+sign*step*direction) if k==name else v for k,v in words.items()}
    return admit_words(result)


def joint_shifted(words,directions,sign,step):
    if sign not in (-1,1) or step not in (H,H/2) or tuple(directions)!=NAMES:
        raise ValueError("Frozen joint direction and two step sizes")
    return admit_words({k:owned(words[k]+sign*step*directions[k]) for k in NAMES})
