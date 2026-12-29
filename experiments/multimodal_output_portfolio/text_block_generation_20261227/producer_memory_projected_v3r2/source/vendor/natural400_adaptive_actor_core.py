"""Expanded initial law and learned-mass observations for routing in full400.

Numerical research profile. The old clock features are retained to isolate the
initial-state change; the old tariff is explicitly unavailable through work().
Walsh and learned-readout arithmetic components are recorded. The separately declared upfront fee
is a numerical qualification input, not measured deployment cost.
"""
from dataclasses import dataclass, field
import numpy as np
import qvi_batch as q
import natural400_input as inp
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_heads as heads
import natural400_learned_composed as composed
import natural400_media as media
from natural400_common import checked,owned,seal,finite_all
from natural400_kernel import FrozenInnovationKernel,SignalStep

PROFILE="hepta.natural400.walsh792.learned-readout3144.actor24.research.v1"
QUALITY_TARIFF_ADMITTED=False
ETA,PRICE,CAP,TICKS,OFFSET=4.,1/2000,52,16,.25
INIT_UNITS,EMIT_UNITS,REFINE_UNITS=7,9,18
FLOOR,INTERIOR=1/16,13/16
DELTA=owned(np.array([.30,-.20,.15,-.25,.35],dtype="<f8"))
SHAPES={"body":(76,),"adapter":(8,6),"driver_raw":(2,5),
        "actor_w":(15,3),"actor_b":(3,),"actor_mass":(8,3)}

@dataclass(frozen=True)
class Owner:
    input_weights:object
    head_owner:object
    initial_weights:object
    readout_weights:object
    body:np.ndarray
    adapter:np.ndarray
    driver_raw:np.ndarray
    actor_w:np.ndarray
    actor_b:np.ndarray
    actor_mass:np.ndarray
    identity:str
    def arrays(self):
        return tuple((name,getattr(self,name)) for name in SHAPES)
    def validate(self):
        if type(self.input_weights) is not inp.Weights:raise TypeError("Exact natural input owner")
        self.input_weights.validate();heads.validate_owner(self.head_owner)
        if type(self.initial_weights) is not initial.Owner:raise TypeError("Explicit initial-field owner")
        self.initial_weights.validate()
        if type(self.readout_weights) is not readout.Owner:raise TypeError("Exact learned readout owner")
        self.readout_weights.validate()
        for name,shape in SHAPES.items():
            value=checked(getattr(self,name),shape,name)
            if np.any(np.abs(value)>16):raise ValueError("Control parameter box [-16,16]")
        prefix="natural400.adaptive-actor.core.owner.v1:"+self.input_weights.identity+":"+self.head_owner.identity+":"+self.initial_weights.identity+":"+self.readout_weights.identity
        if seal(prefix,self.arrays())!=self.identity:raise ValueError("Core owner changed")
        return self

def make_owner(input_weights,head_owner,initial_weights,readout_weights,body,adapter,driver_raw,actor_w,actor_b,*,actor_mass):
    if type(input_weights) is not inp.Weights:raise TypeError("Exact natural input owner")
    input_weights.validate();heads.validate_owner(head_owner)
    if type(initial_weights) is not initial.Owner:raise TypeError("Explicit initial-field owner")
    initial_weights.validate()
    if type(readout_weights) is not readout.Owner:raise TypeError("Exact learned readout owner")
    readout_weights.validate()
    raw=(body,adapter,driver_raw,actor_w,actor_b,actor_mass)
    for (name,shape),a in zip(SHAPES.items(),raw):checked(a,shape,name)
    arrays=tuple(owned(a) for a in raw)
    prefix="natural400.adaptive-actor.core.owner.v1:"+input_weights.identity+":"+head_owner.identity+":"+initial_weights.identity+":"+readout_weights.identity
    return Owner(input_weights,head_owner,initial_weights,readout_weights,*arrays,seal(prefix,zip(SHAPES,arrays))).validate()

def remaining(depth):
    if type(depth) is not int or not 0<=depth<=2:raise ValueError("Depth zero, one or two")
    return CAP-INIT_UNITS-REFINE_UNITS*depth

def work(depth,static=False):
    remaining(depth)
    raise ValueError("Initial-field, learned-readout and routing tariffs are uncalibrated; numerical research only")

def reference_path_units(depth,static=False):
    """Mathematical legacy fee component only; not the uncalibrated new cost."""
    remaining(depth)
    if type(static) is not bool or (static and depth):
        raise ValueError("Exact reference static/dynamic path")
    return 15 if static else INIT_UNITS+REFINE_UNITS*depth+EMIT_UNITS

def actor(owner,boundary_features,mass_features,encoded,depth,static):
    n=len(encoded)
    mass_features=checked(mass_features,(n,8),"Current learned mass observations")
    # Static stores this common dynamic-reference clock, not its true balance.
    # The current C0 contract consumes only the first eight boundary features.
    clock=np.broadcast_to([depth/2,remaining(depth)/CAP],(n,2))
    features=owned(np.concatenate((boundary_features,encoded,clock),axis=1))
    if static or depth==2:
        logits=np.zeros((n,3),dtype="<f8");soft=np.zeros_like(logits)
        policy=np.zeros_like(logits);policy[:,0]=1.
        logs=np.full_like(logits,-np.inf);logs[:,0]=0.
    else:
        logits=features@owner.actor_w+owner.actor_b
        # Preserve the old arithmetic path at the zero residual. The derivative
        # with respect to actor_mass is still mass_features.T @ rawbar there.
        if np.any(owner.actor_mass!=0):
            logits=logits+mass_features@owner.actor_mass
        shifted=logits-logits.max(axis=1,keepdims=True)
        soft=np.exp(shifted);soft/=soft.sum(axis=1,keepdims=True)
        policy=FLOOR+INTERIOR*soft;logs=np.log(policy)
    finite_all((features,logits,soft,policy))
    return tuple(owned(a) for a in (features,logits,soft,policy,logs))

def state_id(state):
    return seal("natural400.core.state.v1",
                zip(("boundary","active","age","escape"),state.arrays()))

def trace_id(trace):
    entries=[("parameters",trace.parameters),("inputs",trace.inputs)]
    entries.extend(("initial_"+str(i),a) for i,a in enumerate(trace.initial.arrays()))
    for t,step in enumerate(trace.steps):
        entries.extend(("step_"+str(t)+"_state_"+str(i),a)
                       for i,a in enumerate(step.state.arrays()))
        entries.extend(("step_"+str(t)+"_"+name,getattr(step,name))
                       for name in ("observations","drive","target","velocity","events"))
    return seal("natural400.core.trace.v1",entries)

def _same_words(actual,expected,label):
    """Exact retained F64 contents, including signed zero; no model replay."""
    if (type(actual) is not np.ndarray or type(expected) is not np.ndarray
            or actual.dtype!=expected.dtype or actual.shape!=expected.shape
            or actual.tobytes(order="C")!=expected.tobytes(order="C")):
        raise ValueError(label+" words differ")

def _same_state(actual,expected,label):
    if type(actual) is not q.State or type(expected) is not q.State:
        raise TypeError("Exact retained QVI state")
    for name,a,b in zip(("boundary","active","age","escape"),
                        actual.arrays(),expected.arrays()):
        _same_words(a,b,label+" "+name)

def _validate_head_tape(tape,owner,features,n):
    if type(tape) is not heads.HeadTape or tape.owner_identity!=owner.identity:
        raise ValueError("Head tape belongs to a different owner")
    checked(tape.features,(n,16),"retained head features")
    _same_words(tape.features,features,"Head/readout feature binding")
    if (type(tape.raws) is not tuple or type(tape.outputs) is not tuple
            or len(tape.raws)!=4 or len(tape.outputs)!=4):
        raise ValueError("Four complete retained head blocks required")
    for m,d in enumerate(heads.DIMENSIONS):
        checked(tape.raws[m],(n,d),"retained head raw")
        shape=(n,64,257) if m==0 else (n,d)
        checked(tape.outputs[m],shape,"retained head output")
    if heads._tape_seal(owner.identity,tape.features,tape.raws,tape.outputs)!=tape.identity:
        raise ValueError("Retained head tape words changed")

def tree_id(tree):
    """Bind factory-produced operands and metadata without recomputing them."""
    metadata=(tree.profile,tree.static,tree.owner.identity,
              tree.input_tape.identity,tree.initial_tape.identity,tree.kernel.source_id,
              tuple(packet.identity for packet in tree.packets),
              tuple((path,node.identity) for path,node in sorted(tree.nodes.items())),
              tuple(sorted(tree.ledger.items())))
    arrays=[("offset_"+repr(key),value) for key,value in sorted(tree.offsets.items())]
    arrays.append(("qualification_initial_fee",tree.qualification_initial_fee))
    return seal("natural400.adaptive-actor.tree.v1:"+repr(metadata),arrays)

@dataclass
class Node:
    path:tuple
    state:object
    readout_tape:object
    head_tape:object
    actor_features:np.ndarray
    actor_logits:np.ndarray
    soft_policy:np.ndarray
    policy:np.ndarray
    log_policy:np.ndarray
    log_reach:np.ndarray
    state_identity:str
    signals:dict=field(default_factory=dict)
    segments:dict=field(default_factory=dict)
    segment_identities:dict=field(default_factory=dict)
    segment_inputs:dict=field(default_factory=dict)
    identity:str=""

def node_id(node,owner):
    arrays=[("actor_features",node.actor_features),("actor_logits",node.actor_logits),
            ("soft_policy",node.soft_policy),("policy",node.policy),
            ("log_policy",node.log_policy),("log_reach",node.log_reach)]
    for action,step in sorted(node.signals.items()):
        arrays.extend((("signal_raw_"+str(action),step.raw),
                       ("signal_plus_"+str(action),step.probability_plus)))
    arrays.extend(("segment_input_"+repr(key),value)
                  for key,value in sorted(node.segment_inputs.items()))
    edges=tuple(sorted(node.segment_identities.items()))
    return seal("natural400.core.node.v2:"+owner.identity+":"+repr(node.path)
                +":"+node.state_identity+":"+node.readout_tape.identity
                +":"+node.head_tape.identity+":"+repr(edges),arrays)

@dataclass
class Tree:
    owner:Owner
    input_tape:object
    initial_tape:object
    packets:tuple
    kernel:object
    static:bool
    nodes:dict
    ledger:dict  # Immutable-by-seal forward-only counts; excludes later emit calls.
    qualification_initial_fee:np.ndarray
    profile:str=PROFILE
    offsets:dict=field(default_factory=dict)
    identity:str=""
    def validate(self):
        if type(self.owner) is not Owner or type(self.static) is not bool or self.profile!=PROFILE:
            raise ValueError("Exact expanded owner and initial-law numerical profile")
        if type(self.input_tape) is not inp.Tape or type(self.kernel) is not FrozenInnovationKernel:
            raise TypeError("Exact retained input tape and innovation kernel")
        if type(self.input_tape.owner) is not inp.Weights:raise TypeError("Exact retained input-tape owner")
        self.owner.validate();self.input_tape.validate();self.kernel.check()
        if type(self.initial_tape) is not initial.Tape:raise TypeError("Exact expanded initial tape")
        self.initial_tape.validate()
        if self.initial_tape.owner.identity!=self.owner.initial_weights.identity:
            raise ValueError("Initial tape owner differs")
        for actual,expected,label in ((self.initial_tape.body,self.owner.body,"body"),
             (self.initial_tape.adapter,self.owner.adapter,"adapter"),
             (self.initial_tape.encoded,self.input_tape.output,"encoded"),
             (self.initial_tape.embedding,self.input_tape.embedding,"embedding"),
             (self.initial_tape.missing,self.input_tape.missing,"missing")):
            _same_words(actual,expected,"Initial tape "+label)
        if self.input_tape.owner.identity!=self.owner.input_weights.identity:
            raise ValueError("Input tape belongs to a different input owner")
        if type(self.packets) is not tuple or not self.packets:
            raise ValueError("Complete retained observed packet batch")
        n=len(self.packets)
        checked(self.input_tape.output,(n,5),"retained encoded input")
        checked(self.qualification_initial_fee,(n,),"explicit qualification upfront fee")
        if np.any(self.qualification_initial_fee<0) or np.any(self.qualification_initial_fee>1):
            raise ValueError("Bounded declared numerical fee, not measured hardware cost")
        for packet in self.packets:media.validate_packet(packet)
        all_edges={(a,s) for a in (1,2) for s in (-1,1)}
        if type(self.offsets) is not dict or set(self.offsets)!=all_edges:
            raise ValueError("All four factory-produced driver offsets required")
        for offset in self.offsets.values():checked(offset,(5,),"retained driver offset")
        expected={()}
        if not self.static:
            for action in (1,2):
                for sign in (-1,1):
                    path=((action,sign),);expected.add(path)
                    expected.update(path+((b,s),) for b in (1,2) for s in (-1,1))
        if type(self.nodes) is not dict or set(self.nodes)!=expected:
            raise ValueError("Complete declared tree membership")
        for path,node in self.nodes.items():
            if type(node) is not Node or type(node.state) is not q.State:
                raise TypeError("Exact retained node and physical state")
            if node.path!=path or state_id(node.state)!=node.state_identity:
                raise ValueError("Retained physical state changed")
            if (type(node.readout_tape) is not readout.Tape
                    or type(node.readout_tape.state) is not readout.StateWords):
                raise TypeError("Exact retained readout tape")
            node.readout_tape.validate()
            if node.readout_tape.owner.identity!=self.owner.readout_weights.identity:
                raise ValueError("Node readout owner differs from complete core owner")
            for name,a in zip(("boundary","active","age","escape"),node.state.arrays()):
                _same_words(a,getattr(node.readout_tape.state,name),"State/readout "+name)
            _validate_head_tape(node.head_tape,self.owner.head_owner,
                                node.readout_tape.output,n)
            edges=set() if self.static or len(path)==2 else all_edges
            actions=set() if not edges else {1,2}
            if type(node.signals) is not dict or set(node.signals)!=actions:
                raise ValueError("Exact retained innovation actions")
            for action,step in node.signals.items():
                if (type(step) is not SignalStep or step.owner is not self.kernel
                        or type(step.action) is not int or step.action!=action):
                    raise ValueError("Innovation step owner/action differs")
                checked(step.raw,(n,),"retained innovation raw")
                checked(step.probability_plus,(n,),"retained innovation probability")
                if np.any(step.probability_plus<1/16) or np.any(step.probability_plus>15/16):
                    raise ValueError("Retained innovation support differs")
            if (type(node.segments) is not dict or type(node.segment_identities) is not dict
                    or type(node.segment_inputs) is not dict or set(node.segments)!=edges
                    or set(node.segment_identities)!=edges or set(node.segment_inputs)!=edges):
                raise ValueError("Complete retained physical edges and input snapshots")
            if node_id(node,self.owner)!=node.identity:
                raise ValueError("Node words or edge identities changed")
            for key,trace in node.segments.items():
                if type(trace) is not q.Rollout or len(trace.steps)!=TICKS:
                    raise ValueError("Original complete sixteen-tick trace required")
                driven=checked(node.segment_inputs[key],(n,5),"retained driven input")
                _same_words(trace.parameters,self.owner.body,"Trace/body binding")
                _same_state(trace.initial,node.state,"Trace/parent binding")
                _same_words(trace.inputs,np.broadcast_to(driven,(TICKS,n,5)),
                            "Trace/factory encoded-plus-offset binding")
                _same_state(trace.state(TICKS),self.nodes[path+(key,)].state,
                            "Trace/child binding")
                if trace_id(trace)!=node.segment_identities[key]:
                    raise ValueError("Physical trace words changed")
        _same_state(self.initial_tape.state,self.nodes[()].state,"Expanded initial/root binding")
        if tree_id(self)!=self.identity:
            raise ValueError("Tree owner/input/kernel/packet/operand binding changed")
        return self

def forward(owner,embedding,packets,innovation_kernel,*,source_manifest_sha256,
            qualification_initial_fee,static=False):
    if type(owner) is not Owner or type(static) is not bool:raise TypeError("Exact core owner/profile")
    owner.validate()
    if type(innovation_kernel) is not FrozenInnovationKernel:
        raise TypeError("Explicit frozen internal-innovation law")
    innovation_kernel.check()
    if type(packets) is not tuple or not packets or len(packets)!=len(embedding):
        raise ValueError("One input-only packet per embedding row")
    missing=np.stack([media.missing_fraction(packet) for packet in packets])
    x,input_tape=inp.forward(owner.input_weights,embedding,missing)
    n=len(x)
    fee=checked(qualification_initial_fee,(n,),"explicit qualification upfront fee")
    if np.any(fee<0) or np.any(fee>1):raise ValueError("Bounded qualification fee")
    initial_state,initial_tape=initial.forward(owner.initial_weights,
        owner.body,x,owner.adapter,input_tape.embedding,input_tape.missing,
        source_manifest_sha256=source_manifest_sha256)
    ledger={"input_adapter_examples":n,"initial_state_examples":n,
            "controller_examples":0,"terminal_head_examples":0,
            "readout_examples":0,"innovation_kernel_examples":0,
            "qvi_tick_examples":0,"physical_edges":0,"codec_calls":0,
            "foundation_encoder_calls_in_this_module":0}
    initial_work=initial.work(initial_tape)
    for name in ("initial_field_examples","initial_field_parameters","fixed_projection_add_sub",
                 "fixed_projection_scale","new_affine_multiplications","new_affine_additions"):
        ledger[name]=initial_work[name]
    ledger["quality_tariff_admitted"]=False
    ledger["learned_readout_parameter_words"]=readout.PARAMETER_WORDS
    ledger["actor_mass_parameter_words"]=24
    ledger["actor_mass_matmul_rows"]=0
    ledger["actor_mass_multiplications"]=0
    ledger["actor_mass_additions"]=0
    readout_work_names=("learned_dot_multiplications","learned_dot_additions",
        "learned_scale_divisions","mixture_multiplications","mixture_additions",
        "mixture_scalar_complements","mixture_unit_endpoint_copies",
        "exact_F64_mass_decodes","exact_absolute_mass_accumulations")
    for name in readout_work_names:ledger[name]=0
    tree=Tree(owner,input_tape,initial_tape,packets,innovation_kernel,static,{},ledger,owned(fee))
    offsets={(a,s):owned(OFFSET*np.tanh(owner.driver_raw[a-1]+s*DELTA))
             for a in (1,2) for s in (-1,1)}
    tree.offsets=offsets
    def visit(path,state,reach):
        depth=len(path)
        state_words=readout.state_words(*state.arrays())
        # The new provenance entry performs one actual readout and the same
        # complete head arithmetic; the old feature-box entry stays unchanged.
        combined=composed.forward(owner.head_owner,owner.readout_weights,state_words)
        rtape,htape=combined.readout_tape,combined.head_tape
        features=rtape.output
        readout_work=readout.work(rtape)
        for name in readout_work_names:ledger[name]+=readout_work[name]
        state=q.State(*(getattr(state_words,k) for k in ("boundary","active","age","escape")))
        af,logits,soft,policy,logs=actor(owner,features[:,:8],features[:,8:],x,depth,static)
        if not static and depth<2 and np.any(owner.actor_mass!=0):
            ledger["actor_mass_matmul_rows"]+=n
            ledger["actor_mass_multiplications"]+=24*n
            # Three 8-term products:21 reductions plus3 base-logit additions.
            ledger["actor_mass_additions"]+=24*n
        node=Node(path,state,rtape,htape,af,logits,soft,policy,logs,
                  owned(reach),state_id(state))
        tree.nodes[path]=node
        ledger["readout_examples"]+=n;ledger["terminal_head_examples"]+=4*n
        if not static:ledger["controller_examples"]+=n
        if not static and depth<2:
            if remaining(depth)<REFINE_UNITS+EMIT_UNITS:
                raise ValueError("Continuation would spend the output reserve")
            for action in (1,2):
                signal=innovation_kernel.evaluate(af,action);node.signals[action]=signal
                ledger["innovation_kernel_examples"]+=n
                for sign in (-1,1):
                    driven=owned(x+offsets[action,sign])
                    node.segment_inputs[action,sign]=driven
                    trace=q.rollout(owner.body,driven,TICKS,state=state)
                    node.segments[action,sign]=trace
                    node.segment_identities[action,sign]=trace_id(trace)
                    ledger["qvi_tick_examples"]+=TICKS*n;ledger["physical_edges"]+=n
                    mass=signal.probability_plus if sign==1 else 1-signal.probability_plus
                    visit(path+((action,sign),),trace.state(TICKS),
                          reach+logs[:,action]+np.log(mass))
        node.identity=node_id(node,owner)
    visit((),initial_state,np.zeros(n,dtype="<f8"))
    mass=sum(np.exp(node.log_reach+node.log_policy[:,0]) for node in tree.nodes.values())
    if not np.allclose(mass,1.,rtol=0,atol=3e-14):
        raise FloatingPointError("Terminal physical path law is not normalized")
    tree.identity=tree_id(tree)
    return tree.validate()

def emit(tree,path):
    """Emit media; callers retain actual codec counts separately from forward ledger."""
    tree.validate()
    if path not in tree.nodes:raise ValueError("Node outside the frozen physical tree")
    outputs=tree.nodes[path].head_tape.outputs
    return tuple(media.compose(packet,tuple(output[i] for output in outputs))
                 for i,packet in enumerate(tree.packets))

def emit_all(tree):
    """Offline emission; no targets; forward ledger does not count these codec calls."""
    tree.validate()
    return {path:tuple(media.compose(packet,tuple(output[i] for output in node.head_tape.outputs))
                       for i,packet in enumerate(tree.packets))
            for path,node in tree.nodes.items()}
