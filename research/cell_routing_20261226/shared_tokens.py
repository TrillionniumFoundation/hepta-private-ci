"""CPU adapter for the unmodified HCSN controller and shared forward-budget owner."""
from dataclasses import asdict, fields
import json
from pathlib import Path
import sys

import torch

from carry_host import Guard, digest, require

MAIN = "a8119162d689c9b5ee950ff85bad29226a501c78"
PLAN = "4745bcaf6082d46709c40a8c57174bf6a7f020dc"
IMAGE = "e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d"
FREEZE = "89683d3d39fb7e99e3d840a3dec49000ea91f31a89db2d0e89ef3bc2e426c0a4"
OWNER = {"budget_types.py":"4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc",
         "shared_budget.py":"1790bc3823c742271185bf0277940d4b0d97d0e95173771143d63ea35e24a9bb"}
DIR = Path("experiments/multimodal_output_portfolio")
MEM = DIR/"baseline_preserving_memory_20261229"
POOL = DIR/"forward_process_interface_20261229"
MODES = ("plain","alternate")
ACTIONS = ("BASE","MEMORY")
STEPS = 16
HALF = 8
BASE_MAC = 16384
EXTRA_MAC = 6144


def setup(repo, private, elf):
    global layers, spec, baseline_dir, native, ct, io, B, BudgetOwner
    require(digest(repo/MEM/"SOURCE_FREEZE.json") == FREEZE, "freeze")
    freeze = json.loads((repo/MEM/"SOURCE_FREEZE.json").read_bytes())
    sources = freeze["scientific_sources"]
    for f in sources:
        if Path(f).name in {"model.py","config.py","text_models.py","controller.py","loading.py",
                            "PRE_RUN_PROTOCOL.json"}:
            require(digest(repo/f) == sources[f], f)
    for f,v in OWNER.items():
        require(digest(repo/POOL/f) == v, f)
    spec = json.loads((repo/MEM/"PRE_RUN_PROTOCOL.json").read_bytes())
    baseline_dir = private
    require(len(spec["private_inputs"]) == 6, "pins")
    for f,a in spec["private_inputs"].items():
        p = private/f
        require(p.stat().st_size == a["bytes"] and digest(p) == a["sha256"], f)
    native = Guard(elf,IMAGE)
    sys.path.insert(0,str(repo))
    from experiments.multimodal_output_portfolio.baseline_preserving_memory_20261229 import controller, loading
    from experiments.multimodal_output_portfolio.forward_process_interface_20261229 import budget_types
    from experiments.multimodal_output_portfolio.forward_process_interface_20261229.shared_budget import BudgetOwner
    ct,io,B = controller,loading,budget_types
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    layers = io.load_types(repo)


def cases():
    for seed in spec["seeds"]:
        for i,prompt in enumerate(spec["generation_prompts"]):
            yield f"s{seed}p{i}",seed,prompt


def policy(mode,t):
    require(mode in MODES and 0<=t<STEPS, "plan")
    return int(mode == "alternate" and t%2 == 0)


def charges(mode,t,n):
    use = policy(mode,t)
    return (4*n, 2*n*use, 3*use*int(t==0), 0)


def cost(mode,t,n):
    use = policy(mode,t)
    return B.Cost(n*(BASE_MAC+use*EXTRA_MAC),1+use,1,1)


def limits(prompt):
    values = [asdict(cost(m,t,len(prompt) if t==0 else 1)) for m in MODES for t in range(STEPS)]
    return B.Cost(**{key:sum(row[key] for row in values) for key in values[0]})


def objective(prompt):
    return B.digest_json([PLAN,"greedy",prompt,STEPS])


def allowed(mode):
    return ACTIONS if mode=="alternate" else ACTIONS[:1]


def binding(mode,seed,prompt):
    weights = spec["private_inputs"][f"fast_baseline_{seed}.pt"]["sha256"]
    return B.Binding(B.digest_json([weights,seed,FREEZE,mode]),objective(prompt),
                     B.action_set_digest(allowed(mode)),B.digest_json([seed,prompt]),
                     B.digest_json([BASE_MAC,EXTRA_MAC,IMAGE,PLAN,"per-controller-step-v1"]))


def rejected(fn,*args):
    try:
        fn(*args)
    except B.BudgetError:
        return
    raise ValueError("unexpected admission")


class Meter:
    def __init__(self):
        self.macs = self.calls = 0

    def attach(self,instrument):
        def model(*_):
            self.calls += 1

        def linear(layer,args,_):
            self.macs += args[0].numel()*layer.out_features
        instrument.model.register_forward_pre_hook(model)
        for layer in instrument.model.modules():
            if isinstance(layer,torch.nn.Linear):
                layer.register_forward_hook(linear)
        return instrument


def cache(x):
    return None if x is None else io.tensor_digest(io.cache_tensors(x))


class Generator:
    def __init__(self,mode,seed,prompt):
        self.mode,self.prompt = mode,prompt
        self.meter = Meter()
        net,identity = io.load_baseline(layers,baseline_dir,seed,spec)
        base = self.meter.attach(ct.InstrumentedFast(net))
        builder = io.memory_factory(layers,identity["config"],seed)
        self.model = ct.OptionalMemoryController(base,lambda:self.meter.attach(builder()))
        self.emitted = []
        self.budget = sum(sum(charges(mode,t,len(prompt) if t==0 else 1)) for t in range(STEPS))
        self.state = ct.ControlState(len(prompt)+STEPS-1,self.budget)
        self.fast_pin = io.tensor_digest(net.state_dict())

    def describe(self):
        s = self.state
        meta = {f.name:getattr(s,f.name) for f in fields(s) if f.name not in ("fast","memory")}
        mem = self.model.memory_model
        weights = None if mem is None else io.tensor_digest(mem.model.state_dict())
        return dict(fast=cache(s.fast),memory=cache(s.memory),state=meta,emitted=self.emitted,
                    main=self.fast_pin,extra=weights,mode=self.mode,prompt=self.prompt)

    def seal(self):
        return B.digest_json(self.describe())

    def save(self,path,frontier):
        require(frontier.state_digest == self.seal() and len(self.emitted)==HALF, "half identity")
        with path.open("xb") as f:
            torch.save(dict(state={f.name:getattr(self.state,f.name) for f in fields(self.state)},
                            emitted=self.emitted,frontier=asdict(frontier)),f)

    def recover(self,path):
        snap = torch.load(path,weights_only=True,map_location="cpu")
        self.state = ct.ControlState(**snap["state"])
        self.emitted = snap["emitted"]
        if self.state.memory is not None:
            self.model.memory_model = self.model.memory_factory()
        t = len(self.emitted)
        require(t==HALF and self.state.future_inputs == STEPS-t, "saved phase")
        left = sum(sum(charges(self.mode,j,1)) for j in range(t,STEPS))
        require(self.state.remaining == left, "logical accounting")
        frontier = B.Frontier(**snap["frontier"])
        require(frontier.state_digest == self.seal(), "cache identity")
        return frontier

    def issue(self):
        t = len(self.emitted)
        values = self.prompt if t==0 else self.emitted[-1:]
        return t,values,ACTIONS[policy(self.mode,t)],cost(self.mode,t,len(values))

    def step(self):
        t,values,action,reservation = self.issue()
        n = len(values)
        old_mac,old_calls = self.meter.macs,self.meter.calls
        state = self.state
        before = state.remaining
        observed = native(before,*charges(self.mode,t,n))
        out,e = self.model.step(torch.tensor([values],dtype=torch.long),action,state)
        require(e["outcome"] == action.lower() and observed == e["remaining"] == state.remaining,
                "native and controller disagree")
        state.remaining = observed
        token = int(out["logits"][0,-1].argmax())
        payload = bytes([token])
        measured = B.Cost(self.meter.macs-old_mac,self.meter.calls-old_calls,1,len(payload))
        require(measured == reservation, "measured resource vector")
        require(bool(torch.isfinite(out["logits"]).all()), "logits")
        self.emitted.append(token)
        require((self.model.memory_model is None) == (self.mode=="plain"), "optional dispatch")
        return dict(state=self.seal(),logits=io.tensor_digest([out["logits"]]),
                    fast=cache(state.fast),memory=cache(state.memory),remaining=observed,
                    measured=asdict(measured),byte=token)

    def finish(self):
        s = self.state
        require(len(self.emitted)==STEPS and s.remaining==s.future_inputs==0 and
                not s.terminated and s.base_tokens == s.base_completed_tokens == len(self.prompt)+15,
                "end")
        require(self.fast_pin == io.tensor_digest(self.model.fast.model.state_dict()), "frozen model")
