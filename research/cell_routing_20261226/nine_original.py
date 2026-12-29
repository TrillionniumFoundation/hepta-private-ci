"""Rebind the original, byte-pinned nine actors and evaluator on private inputs."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import gzip
import json
import os
import sys
import time

from nine_marginal import check,pin,FREEZE,MANIFEST,SPLITS

DRIVER = "b74fdbc472e034942d3f6e396826b284c96cbc76a421d00183fbd19f4a79230e"


def checked(path,identity):
    check(path.is_file() and not path.is_symlink(),"file")
    raw = path.read_bytes()
    check(pin(raw)==identity,"identity: "+path.name)
    return raw


def start(root,freeze,labels=None):
    # No package searches, no fallback to a current source branch.
    import numpy as np
    fr = checked(freeze,dict(bytes=20265,sha256=FREEZE))
    f = json.loads(fr)
    r = f["request"]
    raw = checked(root/"driver.py",dict(bytes=34894,sha256=DRIVER))
    import types
    d = types.ModuleType("pinned_nine")
    d.__file__ = str(root/"driver.py")
    exec(compile(raw,d.__file__,"exec"),d.__dict__)
    check(all(os.environ.get(k)=="1" for k in d.THREAD_KEYS),"thread caps")
    directory = root/"source"
    code = {k:checked(directory/k,v) for k,v in f["sources"].items()}
    models = {k:json.loads(gzip.decompress(checked(root/"models"/(k+".json.gz"),v["identity"])))
              for k,v in r["models"].items()}
    check(d.model_invariants(models,r["model_contracts"])==f["model_invariants"],"weights")
    guard = d.module("evidence_io",code["evidence_io.py"],directory/"evidence_io.py")
    domain = d.module("domain",code["domain.py"],directory/"domain.py")
    domain.LABELS = labels or d.LABELS
    domain.PAIRS,domain.WORLDS = 512,1024
    modules = {}
    for name in ("common","original_loader","rn64_reference","selection_contract",
                 "capture_head","actor_loader","actor_check","fp_environment","policy_flow"):
        path = ("" if name+".py" in code else "reference/")+name+".py"
        modules[name] = d.module(name,code[path],directory/path)
    m = SimpleNamespace(**modules)
    assets = json.loads(code["reference/original_ASSETS.json"])
    api = m.original_loader.load_learned(np,directory/"reference/assets/learned",
                                          assets["learned_sources"],assets["generator"])
    counts = Counter()
    loader = m.actor_loader
    Policy,legal,argmax,capsule = loader.load(np,{k:code["reference/"+k] for k in loader.PINS},counts)
    actors = {name:Policy(models[name]) for name in d.CHECKPOINT_LABELS}
    fenv = m.fp_environment.ReadOnlyFenv(guard,json.loads(code["FENV_CONTRACT.private.json"]),counts)
    controls = fenv.observe()["controls"]
    callback = d.NineActualPolicy(np,actors,legal,argmax,m.actor_check,m.selection_contract,
                                  fenv,controls,counts)
    return SimpleNamespace(d=d,m=m,numpy=np,domain=domain,actors=actors,api=api,legal=legal,
                           callback=callback,fenv=fenv,controls=controls,f=f,assets=assets,
                           counts=counts,root=root,freeze=freeze)


def evaluator(s,seal,expected):
    return s.m.original_loader.load_independent_tables(
        s.numpy,s.api,s.actors["e6"],s.root/"evaluation",
        s.assets["evaluation_sources"],seal,expected)


def replay(root,prior,count):
    check(count in (4,1024),"use four for mechanics or all original worlds")
    begin = time.monotonic()
    s = start(root,prior/"FROZEN_BINDING.private.json")
    d = s.d
    inventory = json.loads(checked(prior/"OUTPUT_MANIFEST.private.json",
                                   dict(bytes=485180,sha256=MANIFEST)))["files"]
    def get(key):
        return checked(prior/key,inventory[key])
    key = "CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json"
    law = evaluator(s,get(key),inventory[key])
    visited = Counter()
    matched = 0
    for k in range(count):
        split = SPLITS[k%2]
        term = f"{split}/{k//2:04}.jsonl.gz"
        raw = json.loads(gzip.decompress(get("worlds/"+term)))
        check((raw["split"],raw["index"],raw["pair_id"])==(split,k//2,k//2),"pair")
        check(raw["models"]==s.f["model_pins"] and raw["policies"]==s.f["policy_pins"],"bindings")
        world = s.m.policy_flow.ReachableOriginalPolicy(raw["public"],s.api,s.actors["e6"],
                                                        law,s.callback,s.counts,d.budget)
        for env in d.LAWS:
            for name in d.LABELS:
                out = world.evaluate(env,name)
                check(s.domain.distribution_wire(out)==raw["laws"][env][name],"joint law")
                matched += 1
        old = [json.loads(line) for line in gzip.decompress(get("actions/"+term)).splitlines()]
        new = s.callback.take()
        check(len(old)==len(new),"visit count")
        for a,b in zip(old,new,strict=True):
            for field in ("label","state","public","legal","tick","selected_actor_role",
                          "original_Actor_action","action","prediction_f64le_hex",
                          "structural_action_override","original_full_predict"):
                check(a[field]==b[field],"action: "+field)
            visited[b["label"]] += 1
        if (k+1)%128==0:
            print(k+1,matched,sum(visited.values()),flush=True)
    check(matched==count*18 and sum(visited.values())==s.counts["policy_callback_returns"]
          and all(visited[k]==s.counts[k+"_full_Actor_predict_returns"] for k in d.LABELS)
          and s.fenv.observe()["controls"]==s.controls,"incomplete")
    report = dict(schema="hepta.nine.original.replay.v1",manifest=MANIFEST,freeze=FREEZE,
                  worlds=count,pmfs=matched,actor_calls=sum(visited.values()),visits=dict(visited),
                  new_worlds=0,active=False,wall_seconds=time.monotonic()-begin,
                  numpy=s.numpy.__version__,python=sys.version.split()[0])
    print(json.dumps(report,sort_keys=True))
    return report


if __name__=="__main__":
    result = replay(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
    with Path(sys.argv[4]).open("x") as f:
        f.write(json.dumps(result,sort_keys=True)+"\n")
