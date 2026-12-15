"""An on-policy training profile of the frozen 1b589b66 generator.

One episode is one example. Paths that fail the original gradient gate abort the
experiment, with no retries, gradient masks inferred from results, or resampling.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import sys
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import wave

import numpy as np
import PIL
import scipy
from scipy.signal import resample_poly
import sklearn
from sklearn.datasets import load_digits
import torch

ARCHIVE = "fa04c6128e2cc199c2b46f2c36d576c939bfb9f3a597e08df602c18f13d3b2e7"
FSDD = "26eb9aaf76e81b692f806f9140c2d2777410d7a1"
MODEL_SEED = 2026120902
ETA, LABEL_FEE, LOG_FEE, PRICE = 1.25, .2, .05, .0006
BUDGET = 190
HEADS = ("actor.", "critic.", "delivery_critic.")


def load_original(archive, directory):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("Wrong 1b589b66 source archive")
    root = Path(directory).resolve()
    root.mkdir(exist_ok=False)
    with tarfile.open(archive, "r:xz") as bundle:
        bundle.extractall(root, filter="data")
    sys.path[:0] = [str(root), str(root / "common")]
    try:
        source = importlib.import_module("backend")
        original = importlib.import_module("generator_owner")
        evidence = importlib.import_module("evidence")
        sampler = importlib.import_module("law_consistent_sampler")
        for mod in (source, original, evidence, sampler):
            if root not in Path(mod.__file__).resolve().parents:
                raise RuntimeError("Use one original source tree per process")
        backend = source.Backend(root / "frozen_backend", root / "GENERATOR_SOURCES.json")
        def get(name):
            return importlib.import_module(backend.core.__package__ + "." + name)
        return SimpleNamespace(backend=backend, owner=original.JointGeneratorOwner,
                               digest=sampler.tensor_tree_digest, G=sampler.GradientRequest,
                               recorder=evidence.Recorder, model=get("sampled_model_v3"),
                               codec=get("observable_codec_v3"), control=get("model_v3"),
                               budget=get("budget_v3"))
    finally:
        del sys.path[:2]


def initialize(api):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(MODEL_SEED)
        return api.model.SampledJointGeneratorV3(width=32, depth=1, mode="dual",
            boundary="direct", observation="full_public", token_limit=16)


def example(fsdd, digits, index, test=False, *, fresh=False):
    """Natural handwriting & speech paired by class. Motion is constructed."""
    digit, right = index % 2, (index // 2) % 2
    if fresh:
        if not test:
            raise ValueError("Fresh is reserved for unused test recordings")
        index_offset = 20
    else:
        index_offset = 0
    speakers = ("theo", "yweweler") if test and not fresh else ("george", "jackson", "lucas", "nicolas")
    speaker = speakers[(index // 2 + index // (2 * len(speakers))) % len(speakers)]
    rec = (index // (2 * len(speakers))) + (0 if test else 5)
    if not (0 <= rec < 5 if test else 5 <= rec < 50):
        raise ValueError("Outside declared FSDD split")
    wav = Path(fsdd) / "recordings" / f"{digit}_{speaker}_{rec}.wav"
    with wave.open(str(wav), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, 8000):
            raise ValueError("Unexpected speech format")
        raw = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype("float64")
    x = resample_poly(raw, 32, 125)
    audio = torch.from_numpy(np.pad(x[:1024], (0, max(0, 1024-len(x)))))
    audio = .75 * audio / audio.abs().max().clamp_min(1.)
    ids = np.flatnonzero(digits.target == digit)
    row = int(ids[-1-(index+index_offset)//2] if test else ids[index//2])
    if test and row < 1200 or not test and row >= 1200:
        raise ValueError("Handwriting split crossed")
    im = torch.from_numpy(digits.images[row] / 16.).repeat_interleave(2, 0).repeat_interleave(2, 1)
    im = im.expand(3, -1, -1).contiguous()
    sign = 1 if right else -1
    video = torch.stack([torch.roll(im, i * sign, -1) for i in range(4)])
    target = dict(image=im, audio=audio, video=video, text=torch.tensor([right, digit]))
    public = {"tokens": torch.tensor([list(b"right" if right else b"left")])}
    rng = torch.Generator().manual_seed(190000 + index + index_offset + 1000 * int(test))
    for key, shape in [("image", (1,16,16)), ("video", (4,1,16,16)), ("audio", (1024,))]:
        mask = torch.rand(shape, generator=rng) < (.50 if key != "video" else .25)
        mask = mask.expand_as(target[key]).double()
        public[key], public[key+"_mask"] = (target[key]*mask)[None], mask[None]
    return public, target, (row, wav.name, hashlib.sha256(wav.read_bytes()).hexdigest())


def media_errors(media, target):
    errors = {k: (media[k] - target[k]).square().mean() for k in ("image","audio","video")}
    errors["sync"] = (media["video"][0] - media["image"]).square().mean()
    return errors


def media_moment(errors):
    return torch.exp(ETA * (.75 * sum(errors[k] for k in ("image","audio","video")) +
                            .2 * errors["sync"]))


def label_terms(raw, target, credits):
    """Analytic sum over the 63 x 17 possible texts, conditional on STOP."""
    laws = [v[0].log_softmax(-1) for v in raw["text"]]
    lp = torch.stack([law[t] for law, t in zip(laws, target["text"], strict=True)])
    nll = -lp.sum()
    fixed = (ETA * (LOG_FEE * nll + PRICE * credits)).exp()
    factor = fixed * (1 + math.expm1(ETA*LABEL_FEE) * (1-lp.exp())).prod()
    return factor, fixed, nll, laws


def quantized_loss(factor, quantized, smooth, normal_score):
    """SCG surrogate, exactly the conditional observed moment in value."""
    detached = factor.detach()
    correction = (quantized - smooth).detach()
    return (factor * quantized + detached * (smooth - smooth.detach()) +
            detached * correction * (normal_score - normal_score.detach()))


def stop_proxy(raw, target, credits):
    media = {k: (raw[k][0].tanh() if k == "audio" else raw[k][0].sigmoid())
             for k in ("image","audio","video")}
    return label_terms(raw, target, credits)[0] * media_moment(media_errors(media, target))


def contents(api, model, public, target, seed, directory, *, train=True, forced=None):
    """Execute the original owner. All stochastic control uses its observed primal."""
    g_core, g_act = (torch.Generator().manual_seed(seed+i) for i in (0,1))
    owner = api.owner(api.backend, model, public,
                      request=api.G.REQUIRE if train else api.G.OMIT,
                      recorder=api.recorder(directory / "records"), logical_credits=BUDGET)
    stage = owner.encode()
    actions, decisions, kernels = [], [], []
    while True:
        first = not actions
        primal = stage.primal if first else stage.primal[0]
        state = stage.for_training() if train else stage.primal
        state = state if first else state[0]
        ctrl = api.control.ControlContext(owner.budget.remaining, BUDGET, horizon=4)
        mask = owner.budget.mask()
        with torch.no_grad():
            lp, _ = model.policy(primal, ctrl, legal_mask=mask)
            if first:
                action = "shared"
            elif forced is not None:
                action = forced[len(actions)-1]
            else:
                i = int(torch.multinomial(lp[0].exp(), 1, generator=g_act))
                action = api.model.ACTIONS[i]
        idx = api.model.ACTIONS.index(action)
        if not torch.isfinite(lp[0, idx]):
            raise RuntimeError("Controller chose an infeasible action")
        if train:
            law, v = model.policy(state, ctrl, legal_mask=mask)
            if not torch.equal(lp, law.detach()):
                raise RuntimeError("Policy changed between observation and gradient replay")
            # The observed action was already selected. This target-aware baseline
            # depends only on the pre-action state and the known training pair.
            with torch.no_grad():
                proxy = stop_proxy(model.outputs(primal), target,
                                   owner.budget.spent + api.budget.DELIVERY_RESERVE)
                d = model.delivery_critic(model.features(primal, ctrl))[0,0]
                baseline = proxy + .1 * v[0].tanh() + .01 * d.tanh()
            if not first:
                decisions.append((law[0, idx], baseline, v[0], proxy))
        innovations = None
        if idx < 5:
            innovations = [dict(gaussian=torch.randn(1,32,generator=g_core,dtype=torch.double),
                                uniform=torch.rand(1,32,generator=g_core,dtype=torch.double))]
        actions.append(action)
        stage = owner.advance(stage, action, innovations=innovations)
        if train and idx < 5:
            kernels.append((stage.for_training()[1]["kernel_log_mass"].sum(), baseline))
        if action == "stop":
            break
    emitted = owner.emit(stage, seed=seed+2, directory=directory / "media")
    observed, hashes = api.codec.read_observation(directory / "media")
    if owner.media_receipt["files"] != hashes or owner.budget.phase != "delivered":
        raise RuntimeError("Original delivery receipt does not match observation")
    decoded = {k: torch.from_numpy(observed[k].astype(float)) / (32767 if k == "audio" else 255)
               for k in ("image","audio","video")}
    stopped = (stage.for_training() if train else stage.primal)[0]
    raw = model.outputs(stopped)
    factor, fixed, nll, laws = label_terms(raw, target, owner.budget.spent)
    errors = media_errors(decoded, target)
    q = media_moment(errors)
    moment = factor.detach() * q
    wrong = torch.from_numpy(observed["text"]) != target["text"]
    actual = fixed.detach() * math.exp(ETA * LABEL_FEE * int(wrong.sum())) * q
    row = {k: float(v) for k,v in errors.items()}
    row.update(nll=float(nll.detach()), label_pair=int(not bool(wrong.any())),
               direction=int(not bool(wrong[0])), spoken=int(not bool(wrong[1])),
               moment=float(moment), sampled_moment=float(actual), credits=owner.budget.spent,
               actions=actions, hashes=hashes)
    if not train:
        return row, owner, {}
    sampled, linked, logp, _ = emitted.for_training()
    smooth = media_moment(media_errors({k: linked[k][0] for k in decoded}, target))
    text_score = sum(law[t] for law,t in zip(laws, sampled["text"][0], strict=True))
    normal = logp[0] - text_score
    objective = quantized_loss(factor,q,smooth,normal)
    if not torch.equal(objective.detach(),moment):
        raise RuntimeError("Surrogate value and label-marginalized observation differ")
    def score(lp, b):
        return (moment-b)*(lp-lp.detach())
    policy = sum(score(lp,b) for lp,b,_,_ in decisions)
    kernel = sum(score(lp,b) for lp,b in kernels)
    critic = torch.stack([(.1*v.tanh() + p - moment).square()
                          for _,_,v,p in decisions]).mean()
    final_ctrl = api.control.ControlContext(owner.budget.remaining + api.budget.FEES["delivery"],
                                            BUDGET, horizon=4)
    delivery = model.delivery_critic(model.features(stopped, final_ctrl).detach())[0,0]
    with torch.no_grad():
        pre = stop_proxy(raw,target,owner.budget.spent)
    dloss = (.01 * delivery.tanh() + pre - moment).square()
    return row, owner, dict(media=objective, actor=policy, kernel=kernel,
                            critic=critic, delivery_critic=dloss)


def reducer(rows):
    means = {k: sum(r[k] for r in rows) / len(rows)
             for k in rows[0] if k not in ("hashes","actions")}
    return {**means, "count":len(rows),
            "marginal_ce":-math.log(means["moment"])/ETA,
            "emitted_ce":-math.log(means["sampled_moment"])/ETA,
            "actions":dict(Counter(a for r in rows for a in r["actions"])),
            "paths":dict(Counter(" ".join(r["actions"]) for r in rows))}


def fingerprint(obj):
    serial = json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",",":"))
    return hashlib.sha256(serial.encode()).hexdigest()


def optimize(api, model, examples, freeze, seed):
    named = dict(model.named_parameters())
    groups = [{"params":[p for n,p in named.items() if not n.startswith(HEADS)], "lr":.0035}]
    if not freeze:
        groups.append({"params":[p for n,p in named.items() if n.startswith(HEADS)], "lr":.0006})
    opt = torch.optim.Adam(groups)
    initial = {n:p.detach().clone() for n,p in named.items()}
    nz, rows, history = Counter(), [], []
    for i, (public, target, _) in enumerate(examples):
        opt.zero_grad(set_to_none=True)
        with TemporaryDirectory() as tmp:
            row, owner, terms = contents(api,model,public,target,seed+10*i,Path(tmp))
            grads = owner.checked_gradients(sum(terms.values()),named)
        if list(grads) != list(named) or len(grads) != 67:
            raise RuntimeError("Original all-parameter gradient mask changed")
        for n,p in named.items():
            if torch.count_nonzero(grads[n]):
                nz[n] += 1
            if not freeze or not n.startswith(HEADS):
                p.grad = grads[n]
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
        opt.step()
        if not all(bool(p.isfinite().all()) for p in named.values()):
            raise ArithmeticError("Nonfinite optimizer state")
        history.append((i, api.digest(grads), row["hashes"], row["actions"], float(norm)))
        rows.append(row)
        if (i+1)%16 == 0:
            print("updates", i+1, "nonzero",len(nz),"train CE",reducer(rows[-16:])["emitted_ce"],
                  file=sys.stderr,flush=True)
    changed = [n for n,p in named.items() if not torch.equal(p.detach(),initial[n])]
    return {"optimizer_updates":len(rows), "parameters_with_adam_state":len(opt.state),
            "gradient_receipts_sha256":fingerprint(history),
            "all_blocks_gated_each_update":len(named), "ever_nonzero_blocks":len(nz),
            "parameter_blocks_changed":len(changed),
            "unchanged":[n for n in named if n not in changed],
            "nonzero_update_counts":dict(nz), "train":reducer(rows),
            "clip_count":sum(h[-1]>5. for h in history)}


@torch.no_grad()
def evaluate(api, model, examples, seed, forced=None):
    rows = []
    for i,(public,target,_) in enumerate(examples):
        with TemporaryDirectory() as tmp:
            row, *_ = contents(api,model,public,target,seed+10*i,Path(tmp),
                               train=False,forced=forced)
        rows.append(row)
    return {**reducer(rows), "episode_receipts_sha256":fingerprint(rows),
            "sampled_moments":[r["sampled_moment"] for r in rows],
            "marginal_moments":[r["moment"] for r in rows],
            "sample_files":rows[0]["hashes"]}


def run(args):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if not 1 <= args.steps <= 192 or not 1 <= args.test <= 20:
        raise ValueError("Invalid split size")
    digits = load_digits()
    train = [example(args.fsdd,digits,i) for i in range(args.steps)]
    test = [example(args.fsdd,digits,i,True) for i in range(args.test)]
    for k in range(3):
        names = [t[2][k] for t in train+test]
        if len(set(names)) != len(names):
            raise ValueError("Unexpected duplicate media across examples")
    with TemporaryDirectory() as home:
        api = load_original(args.source,Path(home)/"original")
        model = initialize(api)
        results = dict(profile="v13-original-sampled-generator-v1",source_sha256=ARCHIVE,
                       fsdd=FSDD,split_sha256=fingerprint([t[2] for t in train+test]),
                       train_test_tensor_sha256=api.digest([(p,t) for p,t,_ in train+test]),
                       precision="cpu float64",model_seed=MODEL_SEED,train_seed=args.seed,
                       test_seed=910000,freeze_heads=args.freeze,
                       n_parameters=sum(p.numel() for p in model.parameters()),
                       versions=dict(torch=torch.__version__,numpy=np.__version__,
                                     sklearn=sklearn.__version__,pillow=PIL.__version__,
                                     scipy=scipy.__version__,python=platform.python_version()),
                       initial_sha256=api.digest(model.state_dict()))
        results.update(optimize(api,model,train,args.freeze,args.seed))
        results["final_sha256"] = api.digest(model.state_dict())
        if args.save:
            with args.save.open("xb") as stream:
                torch.save(model.state_dict(),stream)
        results["test"] = evaluate(api,model,test,910000)
        if not args.freeze:
            results["before"] = evaluate(api,initialize(api),test,910000)
            results["stop_after_shared"] = evaluate(api,model,test,910000,["stop"])
            results["historical_two_shared"] = evaluate(api,model,test,910000,["shared","stop"])
        return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--fsdd",type=Path,required=True)
    parser.add_argument("--steps",type=int,default=96)
    parser.add_argument("--test",type=int,default=20)
    parser.add_argument("--seed",type=int,default=182000)
    parser.add_argument("--save",type=Path)
    parser.add_argument("--freeze",action="store_true")
    print(json.dumps(run(parser.parse_args()),indent=2,sort_keys=True,allow_nan=False))
