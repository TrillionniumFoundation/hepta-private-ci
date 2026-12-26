"""SOURCE-ONLY explicit natural-media state; old model APIs are not modified.

The owner receives already admitted original NeuralMedia/CarryReference objects.
Body and public-projection tensors remain external, shared optimizer operands.
"""
from dataclasses import dataclass, field
from collections.abc import Mapping
import torch
from neural_media_model import NeuralMedia, SHAPES, DIMENSIONS
import neural_media_codecs as codec
from carry_reference import CarryReference
from carry_torch import carry

CENTER, SCALE = -.2, .1
HORIZON, INITIAL_STEPS, CONTINUATION_STEPS = 2, 4, 4
BODY_SHAPES = {"U_0":(4,1), "bias_0":(4,), "U_1":(4,4), "bias_1":(4,)}
UNUSED_FLOW = frozenset(("flow1_w","flow1_b","flow2_w","flow2_b"))
ACTIVE_BASE_NAMES = tuple(name for name, _ in SHAPES if name not in UNUSED_FLOW)


def checked(value, shape, dtype, name):
    if (not isinstance(value,torch.Tensor) or value.device.type != "cpu"
            or value.layout != torch.strided or value.dtype != dtype
            or tuple(value.shape) != tuple(shape)
            or not bool(torch.isfinite(value).all())):
        raise ValueError(name+" requires finite, exact-shape CPU tensor words")


@dataclass(frozen=True)
class PublicProjection:
    weight: torch.Tensor
    bias: torch.Tensor

    def check(self):
        checked(self.weight,(44,),torch.float64,"projection weight")
        checked(self.bias,(),torch.float64,"projection bias")
        if bool(self.weight.abs().max()>1) or bool(self.bias.abs()>4):
            raise ValueError("External projection parameter box exceeded")


@dataclass(frozen=True)
class PublicObservation:
    action: int
    feedback: torch.Tensor
    kind: str
    payload: object


@dataclass(frozen=True)
class PhaseMediaState:
    owner: object = field(repr=False,compare=False)
    physical: torch.Tensor
    mask: torch.Tensor
    remaining: int
    stopped: bool
    observations: tuple
    physical_macro_steps: int

    @property
    def done(self):
        return self.stopped or self.remaining == 0


@dataclass(frozen=True)
class PhaseMediaStep:
    state: PhaseMediaState
    phase_advanced: bool
    features: object
    held_input: object
    reason: str


def zero_drive_initialization(body24,*,new_requires_grad=True):
    """Explicit deterministic initialization; never called by the constructor.

    Preserve the three supplied old body tensors by identity. Add U_0=1/16
    and a zero 44+1 projection as fresh leaves. Initial and continued held
    inputs are zero, so the real-valued physical forward equals the zero-drive
    equation; the nonzero input coupling can transmit a projection derivative.
    No nonzero gradient, old VectorizedPhaseBridge compatibility, or bitwise
    identity with a different forward implementation is asserted.
    """
    keys = ("bias_0","U_1","bias_1")
    if (not isinstance(body24,Mapping) or set(body24)!=set(keys)
            or type(new_requires_grad) is not bool):
        raise ValueError("Explicit original 24-coordinate F64 body and gradient flag required")
    for name in keys:
        checked(body24[name],BODY_SHAPES[name],torch.float64,name)
        if bool(body24[name].abs().max()>(1 if name=="U_1" else 4)):
            raise ValueError("Original 24-coordinate body box exceeded")
    body = {name:body24[name] for name in keys}
    body["U_0"] = torch.full((4,1),1/16,dtype=torch.float64,
                             requires_grad=new_requires_grad)
    projection = PublicProjection(
        torch.zeros((44,),dtype=torch.float64,requires_grad=new_requires_grad),
        torch.zeros((),dtype=torch.float64,requires_grad=new_requires_grad))
    return body,projection


class StatefulPhaseMedia:
    """Single-context, two-refinement consumer; complete F64 state is explicit.

    The public output cache belongs to the caller/rollout, never to a tensor
    attribute. Physical state is not claimed a sufficient statistic of history.
    Tensors in live states and shared parameters must not be mutated in place.
    """
    def __init__(self,base,engine):
        if type(base) is not NeuralMedia or type(engine) is not CarryReference:
            raise TypeError("Exact source-admitted NeuralMedia and CarryReference required")
        if base.static:
            raise ValueError("This new feedback profile is not the original static arm")
        self.base,self.engine = base,engine
        self._owner = object()
        self._base_shapes = dict(SHAPES)
        engine._guard()

    def active_base_named_tensors(self):
        # No automatic optimizer construction and no inclusion of unused flow.
        return tuple(("base."+name,self.base.weights[name]) for name in ACTIVE_BASE_NAMES)

    def named_optimizer_tensors(self,body,projection):
        self._body(body)
        if type(projection) is not PublicProjection:
            raise TypeError("Explicit external projection required")
        projection.check()
        return (self.active_base_named_tensors()
                + tuple(("phase."+name,body[name]) for name in BODY_SHAPES)
                + (("projection.weight",projection.weight),("projection.bias",projection.bias)))

    def _body(self,body):
        if not isinstance(body,Mapping) or set(body) != set(BODY_SHAPES):
            raise ValueError("All 28 external affine body coordinates are explicit")
        for name,shape in BODY_SHAPES.items():
            checked(body[name],shape,torch.float64,name)
            bound = 1 if name.startswith("U_") else 4
            if bool(body[name].abs().max()>bound):
                raise ValueError("External physical parameter box exceeded")

    def _base(self):
        for name in ACTIVE_BASE_NAMES:
            value = self.base.weights[name]
            checked(value,self._base_shapes[name],torch.float32,name)
            if bool(value.abs().max()>4):
                raise ValueError("Original active base parameter box exceeded")

    def _state(self,state,*,live=False):
        if type(state) is not PhaseMediaState or state.owner is not self._owner:
            raise ValueError("Use this wrapper's explicit state objects")
        checked(state.physical,(1,2,4,2),torch.float64,"physical state")
        checked(state.mask,(4,),torch.float32,"public mask")
        if (state.mask.requires_grad or not bool(((state.mask==0)|(state.mask==1)).all())
                or not bool(state.mask.sum()>0)):
            raise ValueError("Non-differentiated nonempty four-bit availability mask required")
        if (type(state.remaining) is not int or not 0<=state.remaining<=2
                or type(state.stopped) is not bool or type(state.observations) is not tuple
                or len(state.observations) != HORIZON-state.remaining
                or state.physical_macro_steps != INITIAL_STEPS+(CONTINUATION_STEPS if state.observations else 0)):
            raise ValueError("Explicit public budget/history/schedule differs")
        if live and state.done:
            raise ValueError("No generation or policy call after termination")
        self.engine._guard()
        return state

    def begin(self,embedding,mask,body):
        checked(embedding,(4,768),torch.float32,"saved encoder embedding")
        checked(mask,(4,),torch.float32,"public mask")
        if (mask.requires_grad or not bool(((mask==0)|(mask==1)).all())
                or not bool(mask.sum()>0)):
            raise ValueError("Original nonempty binary mask required")
        self._base(); self._body(body)
        h = self.base.initial(embedding,mask)
        checked(h,(16,),torch.float32,"original stem output")
        if bool(h.abs().max()>1):
            raise ValueError("Original encoder-initial contract exceeded")
        initial = CENTER+SCALE*h.to(torch.float64).reshape(1,2,4,2)
        physical = carry(self.engine,initial,torch.zeros((1,1),dtype=torch.float64),
                         body,steps=INITIAL_STEPS)
        return self._state(PhaseMediaState(self._owner,physical,mask.clone(),
                           HORIZON,False,(),INITIAL_STEPS))

    def readout64(self,state):
        self._state(state)
        value = (state.physical.reshape(16)-CENTER)/SCALE
        checked(value,(16,),torch.float64,"complete physical readout")
        return value

    def readout32(self,state):
        value = self.readout64(state).to(torch.float32)
        checked(value,(16,),torch.float32,"generation readout")
        return value

    def policy(self,state):
        self._state(state,live=True)
        value = self.base.policy(self.readout32(state),state.remaining,state.mask)
        checked(value,(5,),torch.float32,"original F32 policy")
        if not bool((value>0).all()):
            raise ValueError("Original represented policy must remain positive")
        return value

    def policy_logits(self,state):
        """Original F32 effective logits, before its F32 softmax.

        The recursive connector uses their F64 cast and a declared F64 softmax.
        This is explicitly different from actual 16-count quantization.
        """
        self._state(state,live=True)
        h = self.readout32(state)
        extra = h.new_tensor([state.remaining/2,(2-state.remaining)/2])
        value = 1.5*torch.tanh(self.base.linear("policy",torch.cat((h,extra,state.mask))))
        checked(value,(5,),torch.float32,"original effective policy logits")
        return value

    def head(self,state,mode,innovation=0):
        self._state(state,live=True)
        if type(mode) is not int or mode not in range(4) or type(innovation) is not int or innovation not in (-1,0,1):
            raise ValueError("Original mode and private head innovation domain required")
        value = self.base.head(self.readout32(state),mode,innovation)
        shape = (64,257) if mode==0 else (DIMENSIONS[mode],)
        checked(value,shape,torch.float32,"original generated head")
        return value

    def observe(self,state,action,feedback,body,projection,*,kind,payload=None):
        """Consume one already observed output; innovation is not an argument.

        kind is serialized_feedback (payload bytes required) or differentiable_feedback
        (payload must be None). The caller binds actual bytes to decoded feedback;
        this thin model does not replay codecs or authenticate that external binding.
        """
        self._state(state,live=True)
        if type(action) is not int or action not in range(4):
            raise ValueError("STOP uses stop(); only non-STOP refinements have feedback")
        checked(feedback,(16,),torch.float64,"public observed feedback")
        if kind == "serialized_feedback":
            if type(payload) is not bytes or len(payload)>codec.PAYLOAD_CAP:
                raise ValueError("Bounded original serialized payload bytes required")
        elif kind == "differentiable_feedback":
            if payload is not None:
                raise ValueError("A differentiable surrogate is not an actual serialized observation")
        else:
            raise ValueError("Declare the feedback semantics explicitly")
        self._body(body)
        if type(projection) is not PublicProjection:
            raise TypeError("Explicit external public-projection tensors required")
        projection.check()
        event = PublicObservation(action,feedback.clone(),kind,payload)
        history = state.observations+(event,)
        remaining = state.remaining-1
        if remaining == 0:
            # Original finite tree has no next generation/policy after its last output.
            final = PhaseMediaState(self._owner,state.physical,state.mask,0,False,
                                    history,state.physical_macro_steps)
            return PhaseMediaStep(self._state(final),False,None,None,
                                  "terminal refinement: no future physical step")
        features = torch.cat((self.readout64(state),
            torch.tensor([int(i==action) for i in range(5)],dtype=torch.float64),
            feedback,
            torch.tensor([int(i==remaining) for i in range(3)],dtype=torch.float64),
            state.mask.to(torch.float64)))
        checked(features,(44,),torch.float64,"public drive features")
        preactivation = features @ projection.weight + projection.bias
        checked(preactivation,(),torch.float64,"projection preactivation")
        held = torch.tanh(preactivation).reshape(1,1)
        physical = carry(self.engine,state.physical,held,body,steps=CONTINUATION_STEPS)
        next_state = PhaseMediaState(self._owner,physical,state.mask,remaining,False,
                                    history,state.physical_macro_steps+CONTINUATION_STEPS)
        return PhaseMediaStep(self._state(next_state),True,features,held,
                              "full F64 continuation, no encoder call or readout reset")

    def stop(self,state):
        self._state(state,live=True)
        return self._state(PhaseMediaState(self._owner,state.physical,state.mask,
            state.remaining,True,state.observations,state.physical_macro_steps))
