"""SOURCE-ONLY actual count16/codec consumer for the new persistent F64 model.

This does not call the old build_tree or inherit its completed qualification.
Generation is target-free and no-grad; exact scoring is a separate function.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import math
import struct
import torch
import neural_media_codecs as codec
from neural_media_model import tensor_words
from neural_media_tree import integer_policy
from stateful_phase_media import StatefulPhaseMedia, PublicProjection, checked

PROFILE = "stateful-f64-count16-actual-two-step-v1"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False)+"\n").encode("ascii")


def digest_word(value):
    need(type(value) is str and len(value)==64
         and all(c in "0123456789abcdef" for c in value), "Full lowercase source SHA required")


def words(value, dtype, shape, name):
    checked(value, shape, dtype, name)
    if dtype == torch.float32:
        return tensor_words(value)
    values = value.detach().contiguous().reshape(-1).tolist()
    return struct.pack("<%dd" % len(values), *values)


@dataclass(frozen=True)
class ParameterWordIdentity:
    name: str
    dtype: str
    shape: tuple
    bytes: int
    sha256: str
    requires_grad: bool


@dataclass(frozen=True)
class ModelIdentity:
    source_profile_sha256: str
    physical_profile: str
    physical_signature: str
    parameters: tuple
    sha256: str


@dataclass(frozen=True)
class ActualPayload:
    mode: int
    source_node: int
    private_innovation: int
    raw: bytes
    decoded: tuple
    feedback_f64: bytes
    head_shape: tuple
    head_bytes: int
    head_f32_sha256: str


@dataclass(frozen=True)
class ActualState:
    physical_f64: bytes
    readout_f32: bytes
    mask_f32: bytes
    remaining: int
    stopped: bool
    macro_steps: int
    cache: tuple
    history: tuple
    public_key_sha256: str


@dataclass(frozen=True)
class ActualNode:
    state: ActualState
    policy_f32: bytes
    normalized_probabilities: tuple
    counts: tuple


@dataclass(frozen=True)
class ActualLeaf:
    state: ActualState
    depth: int
    private_path: tuple
    count: int

    @property
    def probability(self):
        return F(self.count, 1024)


@dataclass(frozen=True)
class ActualEdge:
    source_node: int
    action: int
    kernel_index: int
    kernel_denominator: int
    action_count: int
    child_node: object
    terminal_leaf: object

    @property
    def conditional_probability(self):
        return F(self.action_count, 16*self.kernel_denominator)


@dataclass(frozen=True)
class ActualContinuation:
    source_node: int
    child_node: int
    payload: int
    features_f64: bytes
    held_input_f64: bytes


@dataclass(frozen=True)
class ActualTree:
    identity: ModelIdentity
    identity_after: ModelIdentity
    input_after_sha256: tuple
    input_embedding_f32: bytes
    input_mask_f32: bytes
    payloads: tuple
    nodes: tuple
    leaves: tuple
    edges: tuple
    continuations: tuple


def model_identity(model, body, projection, source_profile_sha256):
    digest_word(source_profile_sha256)
    model.engine._guard()
    records = []
    named = model.named_optimizer_tensors(body, projection)
    need(len(named)==18 and len({name for name,_ in named})==18,
         "12 active base blocks, body4 and projection2 required")
    for name, value in named:
        dtype = torch.float32 if name.startswith("base.") else torch.float64
        shape = tuple(value.shape)
        raw = words(value, dtype, shape, name)
        records.append(ParameterWordIdentity(name, "<f4" if dtype==torch.float32 else "<f8",
                         shape, len(raw), sha(raw), bool(value.requires_grad)))
    need(sum(r.bytes//(4 if r.dtype=="<f4" else 8) for r in records)==825228,
         "Complete active parameter coordinate count")
    profile, signature = model.engine.profile, repr(model.engine.signature)
    need(type(profile) is str and len(signature)<=32768, "Bounded physical identity")
    description = {"profile": PROFILE, "source": source_profile_sha256,
                   "physical_profile": profile, "physical_signature": signature,
                   "parameters": [r.__dict__ for r in records]}
    return ModelIdentity(source_profile_sha256, profile, signature, tuple(records),
                         sha(canonical(description)))


def public_key(identity, root_physical, mask_words, initial_cache, payloads, state,
               physical, cache, history):
    # Occurrence indices and innovation labels never enter this key.
    # Complete initial outputs and every observed payload are bound by raw bytes.
    pieces = [PROFILE.encode(), identity.sha256.encode(), root_physical, mask_words]
    for pid in initial_cache:
        pieces.extend((bytes([payloads[pid].mode]), payloads[pid].raw))
    for action,pid in history:
        pieces.extend((bytes([action]), payloads[pid].raw))
    pieces.extend((physical, bytes([state.remaining, int(state.stopped)])))
    for pid in cache:
        pieces.extend((bytes([payloads[pid].mode]), payloads[pid].raw))
    h = hashlib.sha256()
    for part in pieces:
        h.update(len(part).to_bytes(8,"big")); h.update(part)
    return h.hexdigest()


@torch.no_grad()
def generate_actual_two_step(model, embedding, mask, body, projection, *,
                             source_profile_sha256, shared_public=None):
    """Generate complete physical/codec law before any target or price is read.

    shared_public is an optional caller-owned registry keyed only by the new
    complete public history and model identity. It is not an old F32 quotient.
    No RNG, target callback, quality, fee, optimizer or old tree is invoked.
    """
    need(type(model) is StatefulPhaseMedia and type(projection) is PublicProjection,
         "Exact source-admitted stateful model and projection required")
    if shared_public is None:
        shared_public = {}
    need(type(shared_public) is dict, "Explicit public registry must be a dict")
    embedding_words = words(embedding, torch.float32, (4,768), "encoder embedding")
    mask_words = words(mask, torch.float32, (4,), "availability mask")
    identity = model_identity(model, body, projection, source_profile_sha256)
    root = model.begin(embedding, mask, body)
    root_physical = words(root.physical, torch.float64, (1,2,4,2), "root physical")
    payloads, nodes, leaves, edges, continuations = [],[],[],[],[]

    def emission(state, node_index, mode, innovation):
        head = model.head(state, mode, innovation)
        head_raw = tensor_words(head)
        values = head.argmax(-1).tolist() if mode==0 else head.tolist()
        raw = codec.emit(mode, values)
        decoded = codec.decode(mode, raw)
        feedback = codec.feedback(mode, decoded)
        need(len(feedback)==16 and all(type(v) is float and math.isfinite(v) for v in feedback),
             "Actual decoded public feedback")
        p = ActualPayload(mode, node_index, innovation, raw, decoded,
                          struct.pack("<16d",*feedback), tuple(head.shape),
                          len(head_raw), sha(head_raw))
        index = len(payloads); payloads.append(p)
        return index

    initial = tuple(emission(root,0,mode,0) for mode in range(4))

    def snapshot(state, cache, history):
        model._state(state)
        need(type(cache) is tuple and len(cache)==4 and all(
            type(pid) is int and 0<=pid<len(payloads) and payloads[pid].mode==mode
            for mode,pid in enumerate(cache)), "Complete ordered actual cache")
        need(type(history) is tuple and len(history)==len(state.observations),
             "Complete public observation sequence")
        for (action,pid), event in zip(history,state.observations):
            need(type(action) is int and action in range(4)
                 and type(pid) is int and 0<=pid<len(payloads)
                 and payloads[pid].mode==action and event.action==action
                 and event.kind=="serialized_feedback" and event.payload==payloads[pid].raw,
                 "Actual payload/action binding, without private innovation")
            need(words(event.feedback,torch.float64,(16,),"saved public feedback")
                 ==payloads[pid].feedback_f64, "Full decoded F64 feedback words")
        physical = words(state.physical,torch.float64,(1,2,4,2),"physical state")
        current_mask = words(state.mask,torch.float32,(4,),"state mask")
        need(current_mask==mask_words, "Unchanged public mask")
        key = public_key(identity,root_physical,mask_words,initial,payloads,state,
                         physical,cache,history)
        return ActualState(physical,words(model.readout32(state),torch.float32,(16,),
                           "F32 readout"),current_mask,state.remaining,state.stopped,
                           state.physical_macro_steps,cache,history,key)

    def node(state,cache,history):
        need(not state.done, "Only live decision states have actors")
        s = snapshot(state,cache,history)
        probability = model.policy(state)
        counts, normalized = integer_policy(probability)
        represented = tuple(F(int(n),int(d)) for n,d in normalized)
        need(len(counts)==5 and all(type(k) is int and k>=1 for k in counts)
             and sum(counts)==16 and sum(represented,F(0))==1, "Original count16 policy")
        policy_words = tensor_words(probability)
        actor = (s.physical_f64,s.readout_f32,policy_words,tuple(counts))
        previous = shared_public.setdefault(s.public_key_sha256,actor)
        need(previous==actor,"Identical complete public history must give the same actor")
        index=len(nodes)
        nodes.append(ActualNode(s,policy_words,represented,tuple(counts)))
        return index,tuple(counts)

    def terminal(state,cache,history,depth,path,count):
        need(state.done and type(count) is int and count>0,"Terminal state and positive mass")
        s = snapshot(state,cache,history)
        need(len(history)==depth and s.remaining==2-depth,"Terminal depth and public budget")
        index=len(leaves)
        leaves.append(ActualLeaf(s,depth,tuple(path),count))
        return index

    root_index,k = node(root,initial,())
    need(root_index==0,"Root occurrence")
    stop = terminal(model.stop(root),initial,(),0,(4,),64*k[4])
    edges.append(ActualEdge(0,4,0,1,k[4],None,stop))
    for action in range(4):
        for ei,sign in enumerate((-1,1)):
            first = emission(root,0,action,sign)
            cache1=list(initial);cache1[action]=first;cache1=tuple(cache1)
            history1=((action,first),)
            feedback=torch.tensor(struct.unpack("<16d",payloads[first].feedback_f64),
                                  dtype=torch.float64)
            step=model.observe(root,action,feedback,body,projection,
                               kind="serialized_feedback",payload=payloads[first].raw)
            need(step.phase_advanced and step.state.remaining==1 and not step.state.done,
                 "One live carry after the first actual observation")
            child,ell=node(step.state,cache1,history1)
            continuations.append(ActualContinuation(0,child,first,
                words(step.features,torch.float64,(44,),"public drive features"),
                words(step.held_input,torch.float64,(1,1),"held public input")))
            edges.append(ActualEdge(0,action,ei,2,k[action],child,None))
            stop=terminal(model.stop(step.state),cache1,history1,1,
                          (action,sign,4),2*k[action]*ell[4])
            edges.append(ActualEdge(child,4,0,1,ell[4],None,stop))
            for last in range(4):
                for ej,innovation in enumerate((-1,1)):
                    pid=emission(step.state,child,last,innovation)
                    cache2=list(cache1);cache2[last]=pid;cache2=tuple(cache2)
                    history2=history1+((last,pid),)
                    feedback2=torch.tensor(struct.unpack("<16d",payloads[pid].feedback_f64),
                                           dtype=torch.float64)
                    final=model.observe(step.state,last,feedback2,body,projection,
                           kind="serialized_feedback",payload=payloads[pid].raw)
                    need(not final.phase_advanced and final.features is None
                         and final.held_input is None and final.state.remaining==0
                         and final.state.done, "Last output has no unused physical step")
                    leaf=terminal(final.state,cache2,history2,2,
                                  (action,sign,last,innovation),k[action]*ell[last])
                    edges.append(ActualEdge(child,last,ej,2,ell[last],None,leaf))
    need((len(nodes),len(payloads),len(leaves),len(edges),len(continuations))
         ==(9,76,73,81,8),"Complete new actual two-step graph")
    need(sum(leaf.count for leaf in leaves)==1024
         and sum((leaf.probability for leaf in leaves),F(0))==1,"Exact physical terminal mass")
    for i in range(9):
        outgoing=[e for e in edges if e.source_node==i]
        need(len(outgoing)==9 and sum((e.conditional_probability for e in outgoing),F(0))==1,
             "All five actions and both innovation atoms have conditional mass one")
    after_identity=model_identity(model,body,projection,source_profile_sha256)
    after_embedding=words(embedding,torch.float32,(4,768),"encoder embedding")
    after_mask=words(mask,torch.float32,(4,),"mask")
    need(after_identity==identity,
         "Active model/physical/projection identity changed during actual generation")
    need(after_embedding==embedding_words and after_mask==mask_words,"Observed inputs changed")
    return ActualTree(identity,after_identity,(sha(after_embedding),sha(after_mask)),
                      embedding_words,mask_words,tuple(payloads),tuple(nodes),
                      tuple(leaves),tuple(edges),tuple(continuations))
