"""Exact 825327-word layout and one explicitly biased proposal direction."""
import math
import numpy as np
import natural400_input as inp
import natural400_heads as heads
import natural400_core as core
from natural400_common import checked, owned, seal

INPUT_NAMES=tuple(inp.SHAPES)
HEAD_NAMES=tuple(name+str(m) for m in range(4) for name in ("head_w","head_b"))
CONTROL_NAMES=tuple(core.SHAPES)
NAMES=INPUT_NAMES+HEAD_NAMES+CONTROL_NAMES
PARAMETER_WORDS=825327
RATE=1/16
ALPHAS=(.5,.25,.125)

def shapes():
    result=dict(inp.SHAPES)
    for m,d in enumerate(heads.DIMENSIONS):
        result["head_w"+str(m)]=(d,16)
        result["head_b"+str(m)]=(d,)
    result.update(core.SHAPES)
    return result

def admit(parameters,*,bounded=True):
    if type(parameters) is not dict or set(parameters)!=set(NAMES):
        raise ValueError("Complete exact seventeen parameter blocks required")
    for name,shape in shapes().items():
        value=checked(parameters[name],shape,name)
        bound=16 if name in CONTROL_NAMES else 4
        if bounded and np.any(np.abs(value)>bound):
            raise ValueError("Original parameter box exceeded: "+name)
    if sum(parameters[name].size for name in NAMES)!=PARAMETER_WORDS:
        raise ValueError("Complete original 825327-word layout differs")
    return parameters

def identity(parameters):
    admit(parameters)
    return seal("natural400.training.parameters.v1",((name,parameters[name]) for name in NAMES))

def from_owner(owner):
    if type(owner) is not core.Owner:
        raise TypeError("Original complete core owner required")
    owner.validate()
    result={name:owned(getattr(owner.input_weights,name)) for name in INPUT_NAMES}
    for m in range(4):
        result["head_w"+str(m)]=owned(owner.head_owner.weights[m])
        result["head_b"+str(m)]=owned(owner.head_owner.biases[m])
    result.update((name,owned(getattr(owner,name))) for name in CONTROL_NAMES)
    return admit(result)

def make_owner(parameters):
    admit(parameters)
    input_owner=inp.weights(*(parameters[name] for name in INPUT_NAMES))
    head_owner=heads.make_owner(tuple(parameters["head_w"+str(m)] for m in range(4)),
                                tuple(parameters["head_b"+str(m)] for m in range(4)))
    return core.make_owner(input_owner,head_owner,*(parameters[name] for name in CONTROL_NAMES))

def flatten_gradient(gradient):
    expected=set(CONTROL_NAMES)|{"head_weights","head_biases","input_weights"}
    if type(gradient) is not dict or set(gradient)!=expected:
        raise ValueError("Complete original physical VJP parameter layout")
    if type(gradient["input_weights"]) is not dict or set(gradient["input_weights"])!=set(INPUT_NAMES):
        raise ValueError("Complete input VJP parameter blocks")
    if any(type(gradient[key]) is not tuple or len(gradient[key])!=4
           for key in ("head_weights","head_biases")):
        raise ValueError("Four complete head-weight and head-bias gradients")
    result={name:owned(gradient["input_weights"][name]) for name in INPUT_NAMES}
    for m in range(4):
        result["head_w"+str(m)]=owned(gradient["head_weights"][m])
        result["head_b"+str(m)]=owned(gradient["head_biases"][m])
    result.update((name,owned(gradient[name])) for name in CONTROL_NAMES)
    return admit(result,bounded=False)

def pool_gradients(gradients,weights):
    if type(gradients) is not tuple or len(gradients)!=4:
        raise ValueError("Four complete original microbatch VJPs required")
    checked(weights,(4,),"outer proposal tilt")
    if np.any(weights<=0) or abs(math.fsum(map(float,weights))-1)>1e-12:
        raise ValueError("Positive normalized four-batch proposal tilt")
    for item in gradients:admit(item,bounded=False)
    result={name:np.zeros(shapes()[name],dtype="<f8") for name in NAMES}
    for weight,item in zip(weights,gradients):
        for name in NAMES:result[name]+=float(weight)*item[name]
    return {name:owned(value) for name,value in admit(result,bounded=False).items()}

def direction(gradient):
    admit(gradient,bounded=False)
    result={};norms={}
    for name in NAMES:
        value=gradient[name]
        norm=float(np.linalg.norm(value.reshape(-1)))
        if not math.isfinite(norm):
            raise FloatingPointError("Unrepresentable complete gradient norm")
        result[name]=owned(value/max(1.,norm));norms[name]=norm
    admit(result,bounded=False)
    return {"direction":result,"block_norms":norms,"learning_rate":RATE,
            "gradient_layout_words":PARAMETER_WORDS,"optimizer_moments_created":0,
            "is_exact_gradient_of_fixed_epsilon_scalar":False,
            "true_smooth_or_hard_improvement_guaranteed":False}

def trial(parameters,proposal,alpha):
    admit(parameters);admit(proposal,bounded=False)
    if type(alpha) is not float or alpha not in ALPHAS:
        raise ValueError("One of the three frozen trial steps required")
    updated={};clipped={};changed={}
    for name in NAMES:
        bound=16 if name in CONTROL_NAMES else 4
        with np.errstate(over="raise",invalid="raise"):
            raw=parameters[name]+(RATE*alpha)*proposal[name]
        if not np.isfinite(raw).all():
            raise FloatingPointError("Nonfinite proposed parameter before projection")
        value=owned(np.clip(raw,-bound,bound))
        clipped[name]=int(np.count_nonzero(value.view(np.uint64)!=raw.view(np.uint64)))
        changed[name]=int(np.count_nonzero(value.view(np.uint64)!=parameters[name].view(np.uint64)))
        updated[name]=value
    admit(updated)
    return {"parameters":updated,"parameter_identity":identity(updated),"alpha":alpha,
            "clipped_words":clipped,"changed_words":changed,
            "total_changed_words":sum(changed.values()),"updates_committed":0,
            "scope":"Unaccepted proposal; actual hard gate and all trial records still required"}
