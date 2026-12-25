"""SOURCE-ONLY candidate: carry full fixed-H state with a bounded nonzero input.
Uses the original scalar PhaseNetwork and its complete discrete VJP unchanged.
This is a new input/body contract, not the old zero-U0 batched qualification.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
import numpy as np

CENTER, SCALE = -.2, .1
PROFILE = "hepta.phase.carry.input1.scalar-reference.v1"
SHAPES = MappingProxyType({"U_0": (4, 1), "bias_0": (4,), "U_1": (4, 4), "bias_1": (4,)})

def snapshot(value, shape, name):
    x = np.asarray(value, dtype=np.float64, order="C")
    if x.shape != tuple(shape) or not np.isfinite(x).all():
        raise ValueError(name+" requires finite binary64 words with the exact shape")
    return np.frombuffer(x.tobytes(), dtype=np.float64).reshape(x.shape)

def sealed(value, shape, name):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float64
            or value.shape != tuple(shape) or value.flags.writeable or not np.isfinite(value).all()):
        raise ValueError(name+" is not an immutable finite binary64 array")
    owner=value
    while isinstance(owner,np.ndarray): owner=owner.base
    if not isinstance(owner,bytes):
        raise ValueError(name+" is not backed by immutable bytes")

@dataclass(frozen=True)
class CarryTransition:
    owner: object = field(repr=False, compare=False)
    profile: str
    signature: str
    initial: np.ndarray
    final: np.ndarray
    held_input: np.ndarray
    parameters: object
    traces: tuple
    steps: int
    work: object

@dataclass(frozen=True)
class CarryPullback:
    terminal: np.ndarray
    initial: np.ndarray
    held_input: np.ndarray
    input_sequence: np.ndarray
    parameters: object
    parameters_per_sample: object
    work: object

class CarryReference:
    """Source-admitted reference module required; this class does not hash files."""
    profile=PROFILE
    def __init__(self, reference):
        self.reference=reference
        self.network=reference.PhaseNetwork(widths=(4,4),input_dim=1,dt=.1,substeps=2,
                                            risk_weights=6.2594850859985565)
        self.signature=self.network.signature()
        self._trace_type=reference.Trace
        self._guard()

    def _guard(self):
        n=self.network
        if (n.signature()!=self.signature or n.widths!=(4,4) or n.input_dim!=1
                or n.dt!=.1 or n.substeps!=2 or n.parameter_shapes()!=SHAPES):
            raise ValueError("The retained fixed physical configuration changed")
        for layer in n.cells:
            for c in layer:
                if c.scalar._precision_fields:
                    raise ValueError("Only the fixed analytic scalar channel profile is admitted")

    @staticmethod
    def initial_from_encoder(hidden):
        h=np.asarray(hidden,dtype=np.float64)
        if h.ndim!=2 or not 0<len(h)<=128 or h.shape[1]!=16 or np.max(np.abs(h))>1:
            raise ValueError("Only the first encoder state uses the bounded initial map")
        h=snapshot(h,h.shape,"encoder hidden")
        return snapshot(CENTER+SCALE*h.reshape(len(h),2,4,2),(len(h),2,4,2),"initial state")

    @staticmethod
    def readout(state):
        if (not isinstance(state,np.ndarray) or state.ndim!=4
                or not 0<len(state)<=128 or state.shape[1:]!=(2,4,2)):
            raise ValueError("The readout keeps all sixteen physical coordinates")
        sealed(state,state.shape,"carried state")
        return snapshot((state.reshape(len(state),16)-CENTER)/SCALE,(len(state),16),"readout")

    @staticmethod
    def encoder_pullback(initial_cotangent):
        z=np.asarray(initial_cotangent,dtype=np.float64)
        if z.ndim!=4 or not 0<len(z)<=128 or z.shape[1:]!=(2,4,2):
            raise ValueError("All encoder-initialized physical cotangents are required")
        return snapshot(SCALE*z.reshape(len(z),16),(len(z),16),"encoder cotangent")

    @staticmethod
    def readout_pullback(latent_cotangent):
        h=np.asarray(latent_cotangent,dtype=np.float64)
        if h.ndim!=2 or not 0<len(h)<=128 or h.shape[1]!=16:
            raise ValueError("All sixteen readout cotangents are required")
        return snapshot((h/SCALE).reshape(len(h),2,4,2),(len(h),2,4,2),"readout cotangent")

    @staticmethod
    def check_body(parameters):
        if set(parameters)!=set(SHAPES):
            raise ValueError("All twenty-eight affine coordinates are required")
        result={k:snapshot(parameters[k],shape,k) for k,shape in SHAPES.items()}
        for k,value in result.items():
            bound=1 if k.startswith("U_") else 4
            if np.max(np.abs(value))>bound:
                raise ValueError("New bounded-input profile parameter box exceeded")
        return MappingProxyType(result)

    def step(self, state, held_input, parameters, *, steps=4):
        self._guard()
        if type(steps) is not int or not 0<=steps<=64:
            raise ValueError("Integer macro-step count in [0,64]")
        if (not isinstance(state,np.ndarray) or state.ndim!=4
                or not 0<len(state)<=128 or state.shape[1:]!=(2,4,2)):
            raise ValueError("A complete carried state [N,2,4,2] is required")
        n=len(state);sealed(state,state.shape,"physical state; no F32 readout substitution")
        initial=state
        control=snapshot(held_input,(n,1),"held public input")
        if np.max(np.abs(control))>1:
            raise ValueError("The externally produced public control must be in [-1,1]")
        body=self.check_body(parameters)
        traces=tuple(self.network.run(np.repeat(control[i:i+1],steps,axis=0),body,
                     tuple(initial[i])) for i in range(n))
        final=snapshot(np.asarray([t.final_state for t in traces]),(n,2,4,2),"carried final")
        work={k:sum(t.work[k] for t in traces) for k in
              ("cell_rhs_evaluations","scalar_channel_evaluations","rk4_cell_substeps")}
        work.update(logical_trajectories=n,macro_steps_per_trajectory=steps,
                    ambient_affine_coordinates=28,batched_kernel_implementation=False)
        self._guard()
        return CarryTransition(self,PROFILE,self.signature,initial,final,control,body,traces,steps,
                               MappingProxyType(work))

    def pullback(self, transition, terminal):
        self._guard()
        if (type(transition) is not CarryTransition or transition.owner is not self
                or transition.profile!=PROFILE or transition.signature!=self.signature
                or type(transition.steps) is not int or not 0<=transition.steps<=64):
            raise ValueError("Only this engine's actual retained carry transition is admitted")
        t=transition;n=len(t.initial)
        for k,value,shape in (("initial",t.initial,(n,2,4,2)),("final",t.final,(n,2,4,2)),
                              ("held_input",t.held_input,(n,1))):
            sealed(value,shape,k)
        if type(t.traces) is not tuple or len(t.traces)!=n:
            raise ValueError("Every sample's complete reference trace is required")
        self.check_body(t.parameters)
        for k,shape in SHAPES.items(): sealed(t.parameters[k],shape,k)
        bar=snapshot(terminal,(n,2,4,2),"all-layer terminal cotangent")
        adjoints=[]
        for i,trace in enumerate(t.traces):
            if type(trace) is not self._trace_type or trace.signature!=self.signature:
                raise ValueError("Exact original reference trace type and configuration")
            expected=np.repeat(t.held_input[i:i+1],t.steps,axis=0)
            if trace.inputs.shape!=expected.shape or trace.inputs.tobytes()!=expected.tobytes():
                raise ValueError("Actual held-input words differ")
            for l in (0,1):
                if (trace.states[l][0].tobytes()!=t.initial[i,l].tobytes()
                        or trace.final_state[l].tobytes()!=t.final[i,l].tobytes()):
                    raise ValueError("Complete initial/final state words differ")
            if any(trace.parameters[k].tobytes()!=t.parameters[k].tobytes() for k in SHAPES):
                raise ValueError("Actual parameter snapshots differ")
            adjoints.append(self.network.pullback(trace,terminal=tuple(bar[i])))
        per={k:snapshot(np.asarray([a.parameters[k] for a in adjoints]),(n,)+shape,k)
             for k,shape in SHAPES.items()}
        shared={k:snapshot(v.sum(axis=0),SHAPES[k],k) for k,v in per.items()}
        sequence=snapshot(np.stack([a.inputs for a in adjoints],axis=1),(t.steps,n,1),"input VJP")
        initial=snapshot(np.asarray([a.initial for a in adjoints]),(n,2,4,2),"initial VJP")
        held=snapshot(sequence.sum(axis=0),(n,1),"shared held-input VJP")
        work={k:sum(a.work[k] for a in adjoints) for k in
              ("cell_jacobian_transposes","new_scalar_channel_evaluations","affine_pullbacks")}
        self._guard()
        return CarryPullback(bar,initial,held,sequence,MappingProxyType(shared),
                             MappingProxyType(per),MappingProxyType(work))
