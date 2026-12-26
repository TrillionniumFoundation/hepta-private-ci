"""Restore fixed constants and a common training bank in a new namespace."""

import argparse
from dataclasses import fields
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

import iterate as it
import paired
import receiver

pb = it.pb
w = pb.w
GRID = w.HERE
STATIC = GRID / "peer/test_sources.json"
SCOPE = Path(__file__).resolve().with_name("REPLICA_ZH.md")


def mode():
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)


def pins():
    return {
        "protocol": {t.name:w.rg.sha(t) for t in (
            Path(__file__), SCOPE, STATIC, Path(receiver.__file__),
            Path(receiver.motion.__file__),
        )},
        "training":it.sources(), "warm":w.check(), "paired":paired.fingerprint(),
        "gauge":pb.code(),"torch":str(torch.__version__),
        "numpy":np.__version__, "device":torch.backends.cpu.get_cpu_capability(),
    }


def read(p):
    return json.loads(p.read_text())


def write(p, data):
    raw = w.dump(data)
    if not p.exists():
        q = p.with_name(f"{p.name}.{os.getpid()}.tmp")
        with q.open("x") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(q, p)
        q.unlink()
    if p.read_text() != raw:
        raise ValueError(("immutable record",p.name))


def reference(assets):
    saved = pb.frozen.heads()
    ref = read(STATIC)
    p = assets / "gauge-v1.npz"
    if not (w.rg.sha(p)==ref["gauge"]==saved["models"]["17H"]["file"]):
        raise ValueError("gauge file")
    g = w.load(p,"H")
    if w.stamp(g)!=saved["models"]["17H"]["trained"]:
        raise ValueError("reference tensor")
    norm = w.ft.Norm(**receiver.load(assets/"norm-v1.npz",ref["normalizer"]))
    h = hashlib.sha256(b"".join(getattr(norm,f.name).tobytes() for f in fields(norm)))
    if h.hexdigest()!=saved["panel"]["constants"]:
        raise ValueError("normalizer")
    return g, norm


def constructor(g, report):
    """Keep the original implementation, including the initializer for every parameter."""
    cls = w.fg.Grid
    saved = pb.frozen.heads()["models"]

    def create(kind, seed):
        m = cls(kind, seed)
        if seed==0:  # warm.load immediately replaces the entire state.
            return m
        spec = saved[f"{seed}{kind}"]
        prior = w.stamp(m)
        vec = it.vector(m)
        delta = {}
        if kind=="H":
            fixed = dict(m.core.named_buffers())
            if set(fixed)!={"call","psi","waiting","sign"}:
                raise ValueError("constant set")
            for name,t in fixed.items():
                q = getattr(g.core,name)
                delta[name]=[int((t!=q).sum()),float(abs(t-q).max())]
                t.copy_(q)
        if (
            not torch.equal(it.vector(m),vec)
            or w.stamp(m)!=spec["initial"] or w.stamp(m,True)!=spec["shared"]
        ):
            raise ValueError("wrong initializer")
        tables = w.sequence(seed,2176)
        if tape(tables)!=spec["tape"]:
            raise ValueError("pretraining samples")
        report[f"{seed}{kind}"] = {
            "prior":prior,"initial":w.stamp(m),
            "trainable":pb.stamp(vec.numpy()),"buffer_delta":delta,
            "shared":w.stamp(m,True),"tape":tape(tables),
        }
        return m

    return create


def tape(seq):
    return hashlib.sha256(b"".join(a.numpy().tobytes() for a in seq)).hexdigest()


def prepare(home, media, assets, cache, *, small=False):
    source = pins()
    saved = pb.frozen.heads()
    spec = read(pb.LOCK)
    if spec["source"]!=pb.code():
        raise ValueError("grouping code")
    g,norm = reference(assets)
    initial = {}
    create = constructor(g, initial)
    study = read(pb.PAIRS)
    if not study["H"]["pass_H_screen"]:
        raise ValueError("prior screen")
    for s,k in w.RUNS:
        create(k,s)
        expected = study[k]["pair"][f"{s}{k}"]["start"]
        if tape(paired.sequence(s,2176))!=expected["tape"]:
            raise ValueError("paired samples")
    who = [3] if small else w.c.GROUPS["train"]
    raw,info,_ = w.rg.roster(home,media,who)
    if info["usable"]!=128*len(who) or info["omitted"]:
        raise ValueError("missing training media")
    if not small and any(info[k]!=saved["panel"][k] for k in info):
        raise ValueError(("training media",info))
    print("verified",len(initial),info["usable"],flush=True)
    data = w.ft.dataset(norm,raw)
    changes = w.ft.changes(raw)
    del raw
    out = pb.frozen.evaluate(g,data)
    logits = out[:,:,0,:4].reshape(-1,4)
    b = pb.gauge.root(spec["cut"], np.arange(len(logits))%2, logits)
    z = np.repeat(pb.gauge.grouped(spec["cut"],changes),2)
    cells = np.bincount(4*b+z,minlength=16).reshape(4,4)
    bank = {**{k:v.numpy() for k,v in data.items()},"b":b,"z":z}
    checksum = pb.summary(bank)
    if set(checksum)!=set(spec["bank"]) or not all(np.isfinite(v).all() for v in bank.values()):
        raise ValueError("bank")
    match = {k:v==spec["bank"][k] for k,v in checksum.items()}
    if not small and (not all(match[k] for k in ("labels","b","z")) or cells.tolist()!=spec["cells"]):
        raise ValueError(("group drift",match,cells))
    folder = cache / ("probe" if small else "complete")
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    path = folder/"bank.npz"
    if not path.exists():
        temp = folder/f"bank.{os.getpid()}.tmp"
        with temp.open("xb") as f:
            np.savez(f,**bank)
            f.flush()
            os.fsync(f.fileno())
        os.link(temp,path)
        temp.unlink()
    with np.load(path,allow_pickle=False) as f:
        if pb.summary(dict(f))!=checksum:
            raise ValueError("readback")
    if pins()!=source:
        raise ValueError("source change")
    manifest = dict(
        probe=small,source=source,initial=initial,media=info,cells=cells.tolist(),
        digests=checksum,equal_to_original=match,file=w.rg.sha(path),
    )
    write(folder/"inputs.json",manifest)
    print("bank",folder.name,match,cells.tolist(),manifest["file"],flush=True)


def recover(cache, *, small=False):
    folder = cache / ("probe" if small else "complete")
    spec = read(folder/"inputs.json")
    path = folder/"bank.npz"
    if spec["source"]!=pins() or spec["probe"]!=small or w.rg.sha(path)!=spec["file"]:
        raise ValueError("version")
    with np.load(path,allow_pickle=False) as f:
        bank = dict(f)
    if pb.summary(bank)!=spec["digests"]:
        raise ValueError("changed bank")
    if not small:
        lock = read(pb.LOCK)
        old = pb.frozen.heads()["panel"]
        if (
            any(spec["media"][k]!=old[k] for k in spec["media"])
            or any(spec["digests"][k]!=lock["bank"][k] for k in ("labels","b","z"))
            or spec["cells"]!=lock["cells"]
        ):
            raise ValueError("panel identity")
    b,z=bank.pop("b"),bank.pop("z")
    return folder,{k:torch.from_numpy(v) for k,v in bank.items()},b,z


def warm_start(folder, data, assets, seed, kind):
    # The only interception is Grid construction. The original full loop,
    # sampling, scoring, checkpoint verification and learning rate are unedited.
    report = {}
    g,_ = reference(assets)
    spec = read(folder/"inputs.json")
    if spec["probe"] or len(data["x"])!=2176:
        raise ValueError("development fixture")
    create = constructor(g,report)
    dest = folder/"warm"
    dest.mkdir(exist_ok=True)
    with patch.object(w.fg,"Grid",create):
        record = w.run_one(data,{"manifest":w.rg.sha(folder/"inputs.json")},dest,seed,kind)
    name = f"{seed}{kind}"
    exp = spec["initial"][name]
    if (
        any(record[k]!=exp[k] for k in ("initial","shared","tape"))
        or (report and report!={name:exp}) or pins()!=spec["source"]
    ):
        raise ValueError("wrong parent")
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("home","media","assets","cache"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--small",action="store_true")
    mode()
    prepare(**vars(parser.parse_args()))
