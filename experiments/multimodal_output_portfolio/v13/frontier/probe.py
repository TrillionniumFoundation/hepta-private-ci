"""Compare the exact historical probe, graph ablations and the new gate."""
import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import torch
from sklearn.datasets import load_digits

from frontier import (HEADS, contents, example, initialize, load_original)

HISTORICAL = "07b671ed5036aabf597a5045c9e2393f2359c51064eef6f950f7ab4be566b17f"


def original_probe(api, home, historical):
    old = Path(historical).read_bytes()
    if hashlib.sha256(old).hexdigest() != HISTORICAL:
        raise ValueError("Not the 1b589b66 recorded Kaggle result")
    recorded = json.loads(old)
    fixture = runpy.run_path(str(home/"original"/"run.py"), init_globals={
        "torch":torch, "JointGeneratorOwner":api.owner, "G":api.G, "Recorder":api.recorder,
        "retain_tree":importlib.import_module("evidence").retain_tree})
    model = fixture["make_model"](api.model)
    owner,_,_ = fixture["owned_program"](api.backend,model,fixture["make_public"](),
        fixture["streams"](),home/"historical",True,api.G.REQUIRE)
    probe = fixture["smooth_probe"]([stage.for_training() for stage in owner.stages])
    named = dict(model.named_parameters())
    reference = recorded["cases"][5]
    values = torch.autograd.grad(probe,tuple(named.values()),allow_unused=True,retain_graph=True)
    none = [n for n,g in zip(named,values,strict=True) if g is None]
    if none != reference["actually_unused_parameters"] or len(none) != 12:
        raise ArithmeticError("Missing blocks differ from recorded run")
    checked = owner.checked_gradients(probe,reference["explicit_gate_mask"])
    if len(checked) != 55 or any(not torch.equal(g,checked[n]) for n,g in
            zip(named,values,strict=True) if g is not None):
        raise ArithmeticError("Original gradient mask or local direct/gated derivative mismatch")
    return dict(original_gate=len(checked), none=none, historical_torch=recorded["environment"]["torch"],
                local_torch=torch.__version__, checked_scalars=sum(g.numel() for g in checked.values()),
                file_hashes_match={k:v==recorded["cases"][0]["media"]["files"][k]
                                   for k,v in owner.media_receipt["files"].items()},
                recorded_sha256=HISTORICAL, actual_media_sha256=owner.media_receipt["files"])


def audit(api, home, fsdd):
    model = initialize(api)
    public,target,_ = example(fsdd,load_digits(),0)
    named = dict(model.named_parameters())
    observations = {}
    for label,actions in [("sampled",None),("fixed_two_shared",["shared","stop"]),
                          ("feedback",["verify","shared","stop"])]:
        row,owner,terms = contents(api,model,public,target,182000,home/label,forced=actions)
        interventions = {}
        for drop in [(),("critic",),("delivery_critic",),("actor",),("kernel",),
                     ("actor","critic","delivery_critic")]:
            loss = sum(v for k,v in terms.items() if k not in drop)
            values = torch.autograd.grad(loss,tuple(named.values()),allow_unused=True,retain_graph=True)
            missing = [n for n,g in zip(named,values,strict=True) if g is None]
            active = {n:g for n,g in zip(named,values,strict=True) if g is not None}
            if not all(bool(g.isfinite().all()) for g in active.values()):
                raise ArithmeticError("Nonfinite diagnostic")
            if not drop:
                full = active
            norms = {head.rstrip("."):math.sqrt(sum(float(g.square().sum())
                      for n,g in active.items() if n.startswith(head))) for head in HEADS}
            delta = sum(float((v-active.get(n,0)).square().sum()) for n,v in full.items())
            interventions[",".join(drop) or "none"] = dict(
                reachable=len(active), nonzero=sum(bool(g.count_nonzero()) for g in active.values()),
                missing=missing, head_gradient_norm=norms, delta_l2=math.sqrt(delta))
        checked = owner.checked_gradients(sum(terms.values()),named)
        if len(checked)!=67 or any(not torch.equal(g,full[n]) for n,g in checked.items()):
            raise ArithmeticError("New gate differs from ungated full derivative")
        observations[label] = {"actions":row["actions"],"credits":row["credits"],
                               "checked":len(checked),"terms_removed":interventions}
    # Check the action selector does not consume the training target.
    other_target = {k:(1-v if k!="audio" else -v) for k,v in target.items()}
    with torch.no_grad():
        same,_,_ = contents(api,model,public,other_target,182000,home/"changed_target",train=False)
    if same["actions"] != observations["sampled"]["actions"]:
        raise AssertionError("Test label changed the observed policy")
    # Redo the sampled path and corrupt the emitted text after scoring.
    candidate,owner,terms = contents(api,model,public,target,182000,home/"tamper")
    if candidate["hashes"] != same["hashes"] or candidate["actions"] != same["actions"]:
        raise AssertionError("Training representation or target changed the emitted media")
    modified = home/"tamper"/"media"/"text.txt"
    changed = "action=0;sound=0\n" if modified.read_text() != "action=0;sound=0\n" else "action=1;sound=1\n"
    modified.write_text(changed)
    before = api.digest(model.state_dict())
    try:
        owner.checked_gradients(sum(terms.values()),named)
    except RuntimeError as error:
        if "delivered media bytes changed" not in str(error):
            raise
    else:
        raise AssertionError("Modified delivery reached optimizer")
    if api.digest(model.state_dict()) != before or any(p.grad is not None for p in named.values()):
        raise AssertionError("Invalid path changed model")
    return dict(ablations=observations, label_invariance_and_grad_mode_parity=True,
                altered_delivery_rejected=True, optimizer_updates=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--historical",type=Path,required=True)
    parser.add_argument("--fsdd",type=Path,required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with TemporaryDirectory() as tmp:
        home = Path(tmp)
        api = load_original(args.source,home/"original")
        result = {"historical":original_probe(api,home,args.historical),**audit(api,home,args.fsdd)}
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
