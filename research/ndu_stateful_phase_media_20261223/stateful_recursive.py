"""SOURCE-ONLY two-step continuous-floor recursive NDU connection.

Generate the complete target-free head/state tree first. Private quality and
terminal-reward callbacks run only afterward. No codec/optimizer is invoked.
"""
from dataclasses import dataclass
import math
import torch
import recursive_ndu as backend
import ndu_torch
from neural_media_model import soft_feedback
from stateful_phase_media import StatefulPhaseMedia, PublicProjection, checked


@dataclass(frozen=True)
class RecursivePreference:
    c: tuple
    gamma: tuple
    kappa: tuple
    continuation_beta: float

    def check(self):
        for value in (self.c,self.gamma,self.kappa):
            if type(value) is not tuple or len(value)!=2 or any(type(x) not in (int,float) for x in value):
                raise ValueError("Two fixed native scalar preferences, not learned tensors")
        if type(self.continuation_beta) not in (int,float):
            raise ValueError("The continuation scale is a fixed preference")



@dataclass(frozen=True)
class FixedPathPrices:
    """Fixed research prices; not inferred MAC or wall-time measurements.

    initial covers stem, initial phase, four heads, root policy and codecs.
    transition covers observed-feedback preparation, projection, continuation
    phase and next policy. emission[m] covers one refined head and its codec.
    stop covers termination overhead. Utility callbacks exclude these charges.
    """
    initial: float
    transition: float
    emission: tuple
    stop: float
    units: str
    description: str

    def check(self):
        if type(self.emission) is not tuple or len(self.emission)!=4:
            raise ValueError("One fixed emission price per modality is required")
        for value in (self.initial,self.transition,self.stop)+self.emission:
            if type(value) not in (int,float) or not math.isfinite(value) or value<0:
                raise ValueError("Path prices are finite nonnegative native constants")
        if (type(self.units) is not str or not self.units.strip()
                or type(self.description) is not str or not self.description.strip()):
            raise ValueError("Declare research units and cost coverage assumptions")

    def charge(self,terminal):
        self.check()
        path,depth = terminal.path,terminal.depth
        if type(path) is not tuple or any(type(x) is not int for x in path):
            raise ValueError("Generated public action/innovation path required")
        if depth==0:
            valid = path==(4,);actions=()
        elif depth==1:
            valid = len(path)==3 and path[0] in range(4) and path[1] in (-1,1) and path[2]==4
            actions = path[:1]
        elif depth==2:
            valid = (len(path)==4 and path[0] in range(4) and path[2] in range(4)
                     and path[1] in (-1,1) and path[3] in (-1,1))
            actions = path[::2]
        else:
            valid=False;actions=()
        if not valid:
            raise ValueError("Terminal path and refinement depth differ")
        value = (self.initial+sum(self.emission[a] for a in actions)
                 +(self.transition if depth>=1 else 0)+(self.stop if depth<2 else 0))
        if not math.isfinite(value):
            raise ValueError("Accumulated research price is nonfinite")
        return float(value)

@dataclass(frozen=True)
class GeneratedOutput:
    mode: int
    raw: torch.Tensor


@dataclass(frozen=True)
class TerminalCache:
    payload_indices: tuple
    depth: int
    path: tuple


@dataclass(frozen=True)
class GeneratedTree:
    states: tuple
    policy_logits: tuple
    outputs: tuple
    terminals: tuple
    edge_destinations: tuple
    steps: tuple


@dataclass(frozen=True)
class RecursiveValue:
    value: torch.Tensor
    layout: object
    parameters: torch.Tensor
    qualities: tuple
    terminal_utilities: tuple
    terminal_charges: tuple
    terminal_rewards: tuple
    pricing: FixedPathPrices


def child_key(action,sign):
    return "child_%d_%s" % (action,"minus" if sign==-1 else "plus")


def _continuous_floor_logits(model,state):
    effective = model.policy_logits(state).to(torch.float64)
    # Mean/floor relaxation of the original 1+largest_remainder(11*p) scheme.
    # This does not compute that integer scheme or pretend its gradient exists.
    p = torch.softmax(effective,dim=0)
    mass = 1/16+(11/16)*p
    value = torch.log(mass)
    checked(value,(5,),torch.float64,"continuous floor-policy logits")
    return value


def generate_two_step(model,embedding,mask,body,projection):
    if type(model) is not StatefulPhaseMedia or type(projection) is not PublicProjection:
        raise TypeError("Explicit stateful model and external projection required")
    root = model.begin(embedding,mask,body)
    states = [("root",root)]
    logits = [("root",_continuous_floor_logits(model,root))]
    outputs,terminals,steps,destinations = [],[],[],[]

    def emission(state,mode,sign):
        index = len(outputs)
        outputs.append(GeneratedOutput(mode,model.head(state,mode,sign)))
        return index

    def terminal(cache,depth,path):
        index = len(terminals)
        terminals.append(TerminalCache(tuple(cache),depth,tuple(path)))
        return index

    cache0 = tuple(emission(root,mode,0) for mode in range(4))
    root_stop = terminal(cache0,0,(4,))
    destinations.append(("root",4,0,None,root_stop))
    for action in range(4):
        for ei,sign in enumerate((-1,1)):
            payload = emission(root,action,sign)
            cache1 = list(cache0);cache1[action]=payload
            # The original soft feedback has no target or context-ID argument.
            feedback = soft_feedback(action,outputs[payload].raw).to(torch.float64)
            step = model.observe(root,action,feedback,body,projection,
                                 kind="differentiable_feedback")
            if not step.phase_advanced or step.state.remaining!=1 or step.state.done:
                raise AssertionError("Exactly one live physical continuation per first branch")
            key = child_key(action,sign)
            states.append((key,step.state));steps.append(step)
            logits.append((key,_continuous_floor_logits(model,step.state)))
            destinations.append(("root",action,ei,key,None))
            stop = terminal(cache1,1,(action,sign,4))
            destinations.append((key,4,0,None,stop))
            for last in range(4):
                for ej,innovation in enumerate((-1,1)):
                    last_payload = emission(step.state,last,innovation)
                    cache2 = list(cache1);cache2[last]=last_payload
                    leaf = terminal(cache2,2,(action,sign,last,innovation))
                    # No next policy/head follows this last output, so no unused carry.
                    destinations.append((key,last,ej,None,leaf))
    if (len(states),len(outputs),len(terminals),len(destinations),len(steps))!=(9,76,73,81,8):
        raise AssertionError("Complete fixed two-refinement tree required")
    return GeneratedTree(tuple(states),tuple(logits),tuple(outputs),tuple(terminals),
                         tuple(destinations),tuple(steps))


def _layout(tree,preference):
    preference.check()
    edges = {(n,a,e):(child,leaf) for n,a,e,child,leaf in tree.edge_destinations}
    if len(edges)!=81 or len(tree.edge_destinations)!=81:
        raise ValueError("Unique complete action/innovation destinations required")
    nodes = []
    for key,_ in tree.states:
        depth = 0 if key=="root" else 1
        actions = []
        for action in range(5):
            outcomes = []
            for edge in range(1 if action==4 else 2):
                child,leaf = edges[(key,action,edge)]
                if (child is None)==(leaf is None):
                    raise ValueError("Every edge has one continuation or one terminal cache")
                beta = 0. if child is None else preference.continuation_beta
                outcomes.append(backend.Edge(child,0.,beta,0.))
            actions.append(backend.Action(str(action),0.,tuple(outcomes)))
        nodes.append(backend.Node(key,preference.c[depth],preference.gamma[depth],
                                  preference.kappa[depth],tuple(actions)))
    return ndu_torch.Layout(tuple(nodes),"root"),edges


def score_recursive(tree,preference,quality,terminal_utility,prices):
    """Evaluate one generated context after all its model calls have finished.

    quality(mode,raw_F32) -> scalar CPU F32/F64 in [0,1], possibly a differentiable
    surrogate with a private target closure. terminal_utility(q4_F64,depth) ->
    scalar CPU F64 WITHOUT fees. Explicit FixedPathPrices are subtracted once
    at each terminal; no intermediate charge is inserted. These are fixed
    research prices, not old flow MAC fees or measured carry computation.
    Physical/head/actor/codec resource measurements belong in separate records.

    These callbacks must not mutate the graph or model. Hard byte quality gives
    no automatic derivative through argmax/EOS/PCM/codec boundaries.
    """
    if type(tree) is not GeneratedTree or type(preference) is not RecursivePreference:
        raise TypeError("The explicit generated tree and fixed preference are required")
    if not callable(quality) or not callable(terminal_utility):
        raise TypeError("Post-generation quality and uncharged utility callbacks required")
    if type(prices) is not FixedPathPrices:
        raise TypeError("Explicit fixed path-pricing contract required")
    prices.check()
    expected_keys = {"root"} | {child_key(a,s) for a in range(4) for s in (-1,1)}
    logits = dict(tree.policy_logits)
    if (len(tree.states)!=9 or {k for k,_ in tree.states}!=expected_keys
            or len(tree.policy_logits)!=9 or set(logits)!=expected_keys
            or len(tree.outputs)!=76 or len(tree.terminals)!=73):
        raise ValueError("Complete single-context two-step graph required")
    layout,edges = _layout(tree,preference)
    qualities = []
    for output in tree.outputs:
        if type(output) is not GeneratedOutput:
            raise TypeError("Actual generated output records required")
        q = quality(output.mode,output.raw)
        if (not isinstance(q,torch.Tensor) or q.device.type!="cpu"
                or q.dtype not in (torch.float32,torch.float64) or tuple(q.shape)!=()):
            raise ValueError("Quality callback returns one CPU floating Tensor, not Python scalars")
        q = q.to(torch.float64)
        checked(q,(),torch.float64,"post-generation quality")
        if bool(q<0) or bool(q>1):
            raise ValueError("Declared modal-quality domain is [0,1]")
        qualities.append(q)
    utilities,charges,rewards = [],[],[]
    for terminal in tree.terminals:
        if (type(terminal) is not TerminalCache or type(terminal.payload_indices) is not tuple
                or len(terminal.payload_indices)!=4 or type(terminal.depth) is not int
                or not 0<=terminal.depth<=2):
            raise ValueError("Four-output terminal cache and fixed depth required")
        if any(type(i) is not int or not 0<=i<76 or tree.outputs[i].mode!=m
               for m,i in enumerate(terminal.payload_indices)):
            raise ValueError("Complete ordered modality cache required")
        q = torch.stack([qualities[i] for i in terminal.payload_indices])
        utility = terminal_utility(q,terminal.depth)
        checked(utility,(),torch.float64,"uncharged terminal utility")
        charge = prices.charge(terminal)
        reward = utility-charge
        checked(reward,(),torch.float64,"complete terminal reward")
        utilities.append(utility);charges.append(charge);rewards.append(reward)
    parameters = []
    for i,slot in enumerate(layout.slots):
        if slot.field=="policy_logits":
            checked(logits[slot.node],(5,),torch.float64,"live continuous floor policy")
            value = logits[slot.node][slot.action]
        elif slot.field=="r":
            child,leaf = edges[(slot.node,slot.action,slot.edge)]
            value = rewards[leaf] if child is None else torch.zeros((),dtype=torch.float64)
        else:
            # Preferences, terminal beta=0 and the two equal innovation masses
            # are constants; no hidden optimization of risk aversion occurs.
            value = torch.tensor(layout.initial[i],dtype=torch.float64)
        parameters.append(value)
    vector = torch.stack(parameters)
    result = ndu_torch.value(layout,vector)
    return RecursiveValue(result,layout,vector,tuple(qualities),tuple(utilities),
                          tuple(charges),tuple(rewards),prices)
