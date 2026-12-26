"""Recompute public HEAD147 v3. Inject the disclosed holdout draw only after the fit compares equal."""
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

REV = "6d5a8bf82d759059b71fd3bceec0faa4602bfeb6"
SNAPSHOT = "fe09251a37dd2201f5d1390f8fa7eef3391384729c2ce6f06b0d09e8a8aaf687"
PREFIX = "research/wsp_continuation_20261225_e044/head147_v3/"


def verify(src,dest):
    raw = (Path(__file__).parents[1]/"recheck"/"v3_snapshot.json").read_bytes()
    require(__debug__ and sha256(raw).hexdigest()==SNAPSHOT,"snapshot")
    snap = json.loads(raw)
    require(snap["main"]["commit"]==REV,"main version")
    files = {path.removeprefix(PREFIX):v for path,v in snap["changed"].items() if path.startswith(PREFIX)}
    for file,identity in files.items():
        b = (src/file).read_bytes()
        require(len(b)==identity["bytes"] and sha256(b).hexdigest()==identity["sha256"],file)
    p = read(src,"PROTOCOL.json")
    require({str(x.relative_to(src)) for x in src.rglob("*.py")}==set(p["sources"])|{"review/audit_existing_v3_results.py"},"Python paths")
    require(all(files[k]==v for k,v in p["sources"].items()),"source pin")
    # The post-experiment review script is outside the 19-file protocol.
    for item in p["sources"]:
        (dest/item).parent.mkdir(parents=True,exist_ok=True)
        (dest/item).write_bytes((src/item).read_bytes())
    src = dest
    mods = ("context","worlds","fit_core","risk_graph","risk_summary","policy","actual_certificate","terminal_teacher","checkpoint_edit","real_actor","io_helpers")
    require(not any(m in sys.modules for m in mods),"use fresh interpreter")
    sys.path.insert(0,str(src))
    impl = module(src/"run.py","original_v3")
    for m in mods:
        name = str(Path(sys.modules[m].__file__).resolve().relative_to(src))
        require(name in p["sources"],name)
    return p,impl


def replay(src,checkpoint,root):
    original = src/"results"
    staging = root/"source"
    p,impl = verify(src,staging)
    src = staging
    raw = checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"checkpoint")
    model = json.loads(gzip.decompress(raw))
    del model["nominal_raw"]
    require(impl.save(root/"MODEL.private.json.gz",model)==p["model"],"encoder")
    impl.save(root/"PROTOCOL.json",p)
    impl.fit(root)
    def digest(where,name):
        return sha256((where/name).read_bytes()).hexdigest()
    def compare(name,*exclude):
        a,b = read(root,name),read(original,name)
        require(a.keys()==b.keys(),name)
        for k in a.keys()-set(exclude)-{"CPU_seconds","wall_seconds"}:
            require(a[k]==b[k],name+"/"+k)
        return a
    fit = read(root,"FIT_COMPLETE.json")
    require(fit["gradient_calls"]==dict(direct=0,adam=4*p["adam_steps"],encoder=0),"backward count")
    impl.select(root,digest(root,"FIT_COMPLETE.json"))
    for k in ("TRAIN_PUBLICS.json","SELECTION_PUBLICS.json"):
        require(digest(root,k)==digest(original,k),k)
    sealed = compare("CANDIDATES_SEALED.json","fit_receipt")
    seal = digest(root,"CANDIDATES_SEALED.json")
    impl.materialize(root,seal,checkpoint)
    mat = compare("FULL_MATERIALIZATION.json","seal_sha256")
    material = digest(root,"FULL_MATERIALIZATION.json")
    require(mat["seal_sha256"]==seal and mat["zero_full_checkpoint_byte_identity"],"materialization")
    draw = read(original,"TEST_RANDOMNESS_AFTER_SEAL.json")
    require(draw["seal_sha256"]==digest(original,"CANDIDATES_SEALED.json")
            and draw["materialization_sha256"]==digest(original,"FULL_MATERIALIZATION.json"),
            "upstream seed binding")
    calls = []
    def again(n):
        require(not calls and n==16,"unexpected request")
        calls.append(n)
        return draw["seed"].to_bytes(n,"big")
    impl.os = SimpleNamespace(urandom=again,environ=os.environ,fsync=os.fsync,replace=os.replace)
    try:
        impl.evaluate(root,seal,material)
    finally:
        impl.os = os
    require(calls==[16] and digest(root,"TEST_PUBLICS.json")==digest(original,"TEST_PUBLICS.json"),
            "holdout identity")
    got = read(root,"RESULT.json")
    expected = read(original,"RESULT.public.json")
    require(got["finite_test_gates"]==expected["registered_test_gates"],"gates")
    require(got["rollback"]==expected["rollback"],"rollback")
    require(got["counts"]==expected["counts"]["test"],"counts")
    require(fit["counts"]==expected["counts"]["fit"] and
            sealed["counts"]==expected["counts"]["select"] and
            mat["actual_original_predict_calls"]==expected["counts"]["materialize_actual_original_predict_calls"],
            "fit/select/materialize counts")
    n = 0
    for law,group in expected["all_test_metrics"].items():
        for label,metrics in group.items():
            for key,v in metrics.items():
                item = got["metrics"][law][label][key]
                require(v==item["display"],f"{law}/{label}/{key}")
                n += 1
    module(src/"statistics.py","v3_stats").main(root)
    report = compare("STATISTICS.json")
    records = impl.load(root/"TEST_PMF_RECORDS.private.json.gz")
    for case in records:
        require(case["actions"]["e6"]==case["actions"]["zero147"],"zero action")
        for entries in case["laws"].values():
            require(entries["e6"]==entries["zero147"],"zero pmf")
    return dict(main=REV,checked_python=len(p["sources"]),selected=sealed["selected"],
                matched_metrics=n,
                outcomes={law:{label:values[label] for label in ("e6","selected_direct","selected_adam")}
                          for law,values in expected["all_test_metrics"].items()},
                gradient_calls=fit["gradient_calls"],gates=got["finite_test_gates"],
                rollback={k:v["status"] for k,v in got["rollback"].items()},
                full_checkpoints=len(mat["full_checkpoints"]),counts=expected["counts"],
                runtime=got["runtime"],resamples=report["resamples"],zero_action_matches=len(records),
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
