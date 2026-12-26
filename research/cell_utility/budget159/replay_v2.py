"""Recompute public LS159 v2. Inject the disclosed holdout draw only after the fit compares equal."""
import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

from .reproduce import module, read, require

REV = "a7c1c3e01c1ed54afd3af60600190e291b610d8c"
SNAPSHOT = "557f4d9ec14bf7401d699aec712397cabe01eb4ca3a2258ce3df81321134ac18"
PREFIX = "research/wsp_continuation_20261225_e044/ls159_v2/"


def verify(src):
    raw = (Path(__file__).parents[1]/"recheck"/"v2_snapshot.json").read_bytes()
    require(__debug__ and sha256(raw).hexdigest()==SNAPSHOT,"snapshot")
    snap = json.loads(raw)
    require(snap["main"]["commit"]==REV,"main version")
    files = {path.removeprefix(PREFIX):v for path,v in snap["changed"].items() if path.startswith(PREFIX)}
    for file,identity in files.items():
        b = (src/file).read_bytes()
        require(len(b)==identity["bytes"] and sha256(b).hexdigest()==identity["sha256"],file)
    p = read(src/"results","PROTOCOL.json")
    require({str(x.relative_to(src)) for x in src.rglob("*.py")}==set(p["sources"]),"Python paths")
    require(all(files[k]==v for k,v in p["sources"].items()),"source pin")
    mods = ("context","worlds","fit_core","risk_graph","risk_summary","policy","price_teacher","io_helpers")
    require(not any(m in sys.modules for m in mods),"use fresh interpreter")
    sys.path.insert(0,str(src))
    impl = module(src/"run.py","original_v2")
    for m in mods:
        name = str(Path(sys.modules[m].__file__).resolve().relative_to(src))
        require(name in p["sources"],name)
    return p,impl


def fit(src,checkpoint,root):
    p,impl = verify(src)
    original = src/"results"
    raw = checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"checkpoint")
    model = json.loads(gzip.decompress(raw))
    ev = dict(raw=model.pop("nominal_raw"),n_grid=model["n_grid"])
    require(impl.save(root/"MODEL.private.json.gz",model)==p["model"],"encoder")
    impl.save(root/"PROTOCOL.json",p)
    impl.fit(root)
    reference = read(original,"CANDIDATES_SEALED.json")
    actual = read(root,"CANDIDATES_SEALED.json")
    ignore = {"fit_details","fit_CPU_seconds","fit_wall_seconds","total_CPU_seconds","total_wall_seconds"}
    require(set(actual)==set(reference),"seal keys")
    for k in actual.keys()-ignore:
        require(actual[k]==reference[k],k)
    for k in ("PROTOCOL.json","TRAIN_PUBLICS.json","SELECTION_PUBLICS.json"):
        require((root/k).read_bytes()==(original/k).read_bytes(),k)
    for k,v in reference["candidate_files"].items():
        require(impl.pin((root/k).read_bytes())==v,k)
    require(impl.save(root/"EVALUATION_LAW.private.json",ev)==p["evaluation_law"],"independent")
    return p,impl,actual,sorted(ignore)


def replay(src,checkpoint,root):
    original = src/"results"
    p,impl,actual,ignored = fit(src,checkpoint,root)
    seal = impl.pin((root/"CANDIDATES_SEALED.json").read_bytes())["sha256"]
    draw = read(original,"TEST_RANDOMNESS_AFTER_SEAL.json")
    require(draw["seal_sha256"]==sha256((original/"CANDIDATES_SEALED.json").read_bytes()).hexdigest(),
            "upstream seed binding")
    calls = []
    def again(n):
        require(not calls and n==16,"unexpected request")
        calls.append(n)
        return draw["seed"].to_bytes(n,"big")
    impl.os = SimpleNamespace(urandom=again,environ=os.environ)
    try:
        impl.evaluate(root,seal)
    finally:
        impl.os = os
    require(calls==[16] and (root/"TEST_PUBLICS.json").read_bytes()==(original/"TEST_PUBLICS.json").read_bytes(),
            "holdout identity")
    got = read(root,"RESULT.json")
    expected = read(original,"RESULT.public.json")
    require(got["counts"]==expected["counts"]["test"],"test state counts")
    n = 0
    for law,group in expected["metrics"].items():
        for label,metrics in group.items():
            for key,v in metrics.items():
                item = got["metrics"][law][label][key]
                require(v=={k:item[k] for k in v},f"{law}/{label}/{key}")
                n += 1
    module(src/"statistics.py","old_stats").main(root)
    report = read(root,"STATISTICS.json")
    old = read(original,"STATISTICS.json")
    require(set(report)==set(old) and all(old[k]==report[k] for k in old if not k.endswith("_seconds")),"statistics")
    records = impl.load(root/"TEST_PMF_RECORDS.private.json.gz")
    same_actions = sum(d["actions"]["selected_adam"]==d["actions"]["selected_direct"] for d in records)
    for case in records:
        for entries in case["laws"].values():
            a = entries["selected_adam"]
            require(a==entries["selected_direct"] and a["calls"]==a["completion"]=="1","early submission")
    return dict(main=REV,checked_python=len(p["sources"]),ignored=ignored,
                candidates=len(actual["candidate_files"]),selected=actual["selected"],matched_metrics=n,
                runtime=actual["runtime"],counts=expected["counts"],resamples=report["resamples"],
                exact_action_agreements=same_actions,both_submit_once_same_pmf=len(records),
                new_worlds=0,adoptions=0)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for name in ("source","checkpoint","out"):
        cli.add_argument(name,type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(dir=args.out.parent) as d:
        result = replay(args.source.resolve(),args.checkpoint,Path(d))
    with args.out.open("x") as f:
        print(json.dumps(result,sort_keys=True,indent=2),file=f)
