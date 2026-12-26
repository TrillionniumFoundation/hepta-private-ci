"""Re-run the two fixed three-bias protocols from the pinned main tree in separate processes."""
import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from .reproduce import read,require,module

HERE = Path(__file__).parent
REV = "918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9"
PINS = {"v3":"fe09251a37dd2201f5d1390f8fa7eef3391384729c2ce6f06b0d09e8a8aaf687",
        "v4":"94404d823ba2789d015b293395c58d8721f22ee9777a8361b252cd0ae2a2e390"}


def verify(src,version,work):
    prefix = "research/wsp_continuation_20261225_e044/bias3_"+version+"/"
    records = {}
    for label,h in PINS.items():
        raw = (HERE.parent/"recheck"/(label+"_snapshot.json")).read_bytes()
        require(__debug__ and sha256(raw).hexdigest()==h,"revision")
        snap = json.loads(raw)
        records.update({k.removeprefix(prefix):item for k,item in snap["changed"].items() if k.startswith(prefix)})
    require(snap["main"]["commit"]==REV,"snapshot")
    for name,entry in records.items():
        raw = (src/name).read_bytes()
        require(len(raw)==entry["bytes"] and sha256(raw).hexdigest()==entry["sha256"],name)
    p = read(src,"PROTOCOL.json")
    dest = work/"src"
    for k,v in p["sources"].items():
        origin = k if version=="v4" else "source/"+k
        require(records[origin]==v,origin)
        (dest/k).parent.mkdir(parents=True,exist_ok=True)
        (dest/k).write_bytes((src/origin).read_bytes())
    mods = ["context","worlds","risk_graph","risk_summary","policy","checkpoint_edit",
            "semantic_actor","io_helpers","bias_program"]+(["contracts"] if version=="v5" else [])
    require(not any(k in sys.modules for k in mods),"need fresh process")
    sys.path.insert(0,str(dest))
    impl = module(dest/"run.py","original_bias")
    for k in mods:
        require(str(Path(sys.modules[k].__file__).resolve().relative_to(dest)) in p["sources"],k)
    return p,impl,dest


def replay(src,version,checkpoint,root):
    p,impl,code = verify(src,version,root)
    results = src/"results"
    reference = read(results,"RESULT.public.json") if version=="v4" else read(src,"BIAS3_V5_RESULT.public.json")
    raw = checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"E6")
    model = json.loads(gzip.decompress(raw))
    del model["nominal_raw"]
    require(impl.save(root/"MODEL.private.json.gz",model)==p["model"],"model")
    protocol = (src/"PROTOCOL.json").read_bytes()
    (root/"PROTOCOL.json").write_bytes(protocol)
    require(impl.pin(protocol)==reference["protocol"],"public protocol")
    def bound(path,name):
        return sha256((path/name).read_bytes()).hexdigest()
    def compare(name,*exclude):
        a,b = read(root,name),read(results,name)
        require(a.keys()==b.keys(),name)
        for k in a.keys()-set(exclude)-{"CPU_seconds","wall_seconds"}:
            require(a[k]==b[k],name+"/"+k)
        return a
    impl.programs(root)
    if version=="v4":
        compare("PROGRAMS_COMPLETE.json")
    impl.select(root,bound(root,"PROGRAMS_COMPLETE.json"))
    seal = compare("CANDIDATES_SEALED.json","program_receipt")
    identity = bound(root,"CANDIDATES_SEALED.json")
    impl.materialize(root,identity,checkpoint)
    material = compare("FULL_MATERIALIZATION.json","seal_sha256")
    require(material["zero_full_checkpoint_byte_identity"] and material["seal_sha256"]==identity,"material")
    mid = bound(root,"FULL_MATERIALIZATION.json")
    draw = read(results,"TEST_RANDOMNESS_AFTER_SEAL.json")
    require(draw["seal_sha256"]==bound(results,"CANDIDATES_SEALED.json") and
            draw["materialization_sha256"]==bound(results,"FULL_MATERIALIZATION.json"),"draw")
    calls = []
    def again(n):
        require(n==16 and not calls,"expected one draw")
        calls.append(n)
        return draw["seed"].to_bytes(n,"big")
    impl.os = SimpleNamespace(urandom=again,environ=os.environ,fsync=os.fsync,replace=os.replace)
    try:
        impl.evaluate(root,identity,mid)
    finally:
        impl.os = os
    require(calls==[16],"test replay")
    if version=="v5":
        compare("RESULT.json","seal_sha256","materialization_sha256")
    else:
        for path in ("SELECTION_PUBLICS.json","TEST_PUBLICS.json"):
            require(bound(root,path)==bound(results,path),"world draw")
    got = read(root,"RESULT.json")
    for key in ("rollback","gradient_calls","parameter_fit_calls"):
        require(got[key]==reference[key],key)
    require(got["counts"]==reference["counts"]["test"] and seal["counts"]==reference["counts"]["select"],"counts")
    require(got["finite_test_gates"]==reference["registered_test_gates"],"gates")
    compare("RESEARCH_ROLLBACK_RECEIPT.json")
    n = 0
    for law,group in reference["all_test_metrics"].items():
        for label,metrics in group.items():
            for key,v in metrics.items():
                require(v==got["metrics"][law][label][key]["display"],key)
                n += 1
    module(code/"statistics.py","bias_stats").main(root)
    stats = compare("STATISTICS.json")
    label = "selected_label" if version=="v4" else "selected_labels"
    return dict(main=REV,version=version,python=len(p["sources"]),checked=n,selected=got[label],
                reports=reference["all_test_metrics"],gates=got["finite_test_gates"],
                selection=bound(root,"SELECTION_PUBLICS.json"),test=bound(root,"TEST_PUBLICS.json"),
                state_counts=got["counts"],semantic=got["test_semantic_qualification"],
                bootstrap=stats["resamples"],rollback={k:v["status"] for k,v in got["rollback"].items()},
                fits=got["parameter_fit_calls"],gradients=got["gradient_calls"],new_worlds=0,adoptions=0)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("version",choices=("v4","v5"))
    for key in ("src","checkpoint","out"):
        cli.add_argument(key,type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        report = replay(args.src,args.version,args.checkpoint,Path(tmp))
    with args.out.open("x") as out:
        print(json.dumps(report,sort_keys=True,indent=2),file=out)
