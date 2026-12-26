"""Use the pinned v6 original actors to evaluate the sealed minimum-norm edits."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import time

from e6_matrix import material, problem, RECEIPT
from e6_hard import fit
from registered_native import build,snapshots
from registered_replay import verify,pin

SEALED = dict(bytes=67362,sha256="e83bda63ed33464819d9cc62ad999a88cca8ef7e2c3a81e0720d2244e8e4e326")
TRAIN = dict(bytes=357614,sha256="1d82036a0f4e0f16fff5463dc699f9fd42f590ab9f67d4d65957c325613665d4")
LOCK = "2a59eb867af83e9bab9df35bcc6a6d930013e357302cf550411416a2f8db7e41"
ARMS = ("wait","read","terminal")
HISTORY = tuple(f+"_"+a for f in ("direct","adam","apg") for a in ARMS)
SEEDS = tuple(range(20261226061,20261226065))


def verify_sources(folder,manifest):
    verify(len(manifest)==27,"source count")
    for name,identity in manifest.items():
        verify(not Path(name).is_absolute() and ".." not in Path(name).parts,"name")
        verify(pin((folder/name).read_bytes())==identity,"v6 source "+name)


def registration(archive,folder):
    packet = material(archive,{"COMPILED.json":RECEIPT,"CANDIDATES_SEALED.json":SEALED,
                               "TRAIN_VALIDATION.json":TRAIN})
    compiled = json.loads(packet["COMPILED.json"])
    sealed = json.loads(packet["CANDIDATES_SEALED.json"])
    train = json.loads(packet["TRAIN_VALIDATION.json"])
    verify(compiled["source_manifest"]==sealed["source_manifest"]==train["source_manifest"],"manifest")
    verify_sources(folder,compiled["source_manifest"])
    verify(train["compiled"]==sealed["compiled"]==RECEIPT and sealed["training_validation"]==TRAIN,
           "chain of training records")
    sys.path.insert(0,str(folder.resolve()))
    import validate_family as evaluator
    verify(Path(evaluator.__file__).resolve().parent==folder.resolve(),"source folder")
    expected = {k+".private.json.gz":sealed["candidate_entries"][k]["identity"] for k in HISTORY}
    expected.update({"TRAIN_PUBLICS.json":compiled["train_publics"],
                     "SELECTION_PUBLICS.json":sealed["selection_publics"]})
    inputs = material(archive,expected)
    return evaluator,inputs,train,sealed


def models(hia,cc,path,source,archive,inputs,lock):
    verify(sha256(lock).hexdigest()==LOCK,"hard candidate seal")
    fixed = json.loads(lock)
    codec,bag = snapshots(source,archive)
    base = bag["original_complete_e6"]
    verify(fixed["source"]==pin(base.checkpoint),"registered base")
    bound = dict(expected_model_revision=base.model_revision,expected_profile_id=base.profile_id)
    raws = {}
    for label in HISTORY:
        orig = inputs[label+".private.json.gz"]
        words = codec.network_words(codec.decode_checkpoint(orig))
        raw,_ = codec.materialize_candidate(base,words,**bound)
        verify(codec.network_words(codec.decode_checkpoint(raw))==words,"network")
        raws[label] = raw
    pairs = problem(archive)
    with tempfile.TemporaryDirectory() as tmp:
        kernel,meta = build(hia,cc,path,Path(tmp))
        verify(meta["object"]==fixed["native"]["object"],"p641 binding")
        for k in ARMS:
            data,row = fit(kernel,codec,base,pairs,k)
            verify(row["candidate"]==fixed["results"][k]["candidate"]==pin(data),"candidate drift")
            raws["hard_"+k] = data
    return codec.decode_checkpoint(base.checkpoint),base.checkpoint,raws


def fingerprint(public):
    return json.dumps({k:v for k,v in public.items() if k!="id"},sort_keys=True,separators=(",",":"))


def populations(ev,inputs,fresh):
    groups = dict(train=json.loads(inputs["TRAIN_PUBLICS.json"]),
                  selection=json.loads(inputs["SELECTION_PUBLICS.json"]))
    verify([len(g) for g in groups.values()]==[32,16],"old populations")
    if fresh:
        for i,seed in enumerate(SEEDS):
            groups["block"+str(i)] = ev.worlds.sample(seed,32,"hard-e6-prospective-"+str(i))
    ids = [fingerprint(p) for v in groups.values() for p in v]
    verify(len(ids)==len(set(ids)),"duplicate conditions")
    return groups


def confirm(observed,reference):
    count = 0
    for label in ("e6","zero147",*HISTORY):
        got = observed[label]
        expected = reference["summaries"][label]
        for k in ("mean","cvar","calls","J"):
            verify(got["candidate"][k]==F(expected["candidate"][k]),"historical "+label+"/"+k)
            count += 1
        for k in ("unsafe_all_states","unsafe_reachable_states"):
            verify(got[k]==expected[k],"historical "+label+"/"+k)
            count += 1
    return count


def exact_id(r):
    numbers = (r[k] for k in ("mean","cvar","calls","J","optimal_eta"))
    data = "|".join(f"{a.numerator:x}/{a.denominator:x}" for a in numbers)
    return sha256(data.encode()).hexdigest()


def metrics(summaries,records):
    result = {}
    for k,v in summaries.items():
        a = v["candidate"]
        verify(a["J"]==a["mean"]-a["cvar"]/4-a["calls"]/100,"J")
        changed = sum(r["actions"][k]!=r["actions"]["e6"] for r in records)
        result[k] = [float(a[p]) for p in ("mean","cvar","calls","J")]+[
            float(v["actual_J_gain"]),float(a["J"]+F(1,100)),v["unsafe_all_states"],
            v["unsafe_reachable_states"],changed,bool(v["safe_all_states"] and v["actual_J_gain"]>0),
            exact_id(a)]
    return result


def cohort(ev,model,base,raws,publics,ref=None):
    started = time.process_time_ns()
    summaries,certs,records,counts = ev.evaluate_publics(model,base,raws,publics)
    checks = confirm(summaries,ref) if ref else 0
    rows = metrics(summaries,records)
    verify(rows["zero147"]==rows["e6"],"identity actor")
    return dict(n=len(publics),publics=pin(ev.iohelper.canonical(publics)),rows=rows,
                baseline_eta=str(summaries["e6"]["eta"]),historical_checks=checks,
                counts=counts,cpu_ns=time.process_time_ns()-started),records


def subgroups(ev,records):
    summaries = {}
    # Use each block's actual records for descriptive per-block J.
    for i in range(4):
        block = records[32*i:32*(i+1)]
        verify(len(block)==32,"block")
        scores = {}
        for k in block[0]["PMFs"]:
            pmfs = [ev.iohelper.pmf_load(rec["PMFs"][k]) for rec in block]
            scores[k] = ev.cert.metrics(ev.cert.pool(pmfs))["J"]
        summaries["block"+str(i)] = {k:float(j-scores["e6"]) for k,j in scores.items()}
    return summaries



DEPENDENCY = {
    "threadpoolctl.py": {
        "bytes": 50722,
        "sha256": "12fb9526b6a74d2e686b7ec148dc165c3587999b14fa86984aa180e10802400b"
    },
    "threadpoolctl-3.6.0.dist-info/METADATA": {
        "bytes": 13843,
        "sha256": "a45df8d07ea1883d772183a501d7d526076aa70dfcfddb276a2cbdc04def5341"
    },
    "threadpoolctl-3.6.0.dist-info/RECORD": {
        "bytes": 640,
        "sha256": "110920dc9e6b4942c485d23e80de9a826bbfd80acbc19e6c16324152905e766d"
    },
    "threadpoolctl-3.6.0.dist-info/licenses/LICENSE": {
        "bytes": 1507,
        "sha256": "81ac619075248b06e53660b652d10e485f4675f5d0ae0f97ea22370da1f7e23b"
    }
}


def supply(archive,where):
    raw = material(archive,{Path(k).name:v for k,v in DEPENDENCY.items()})
    for name in DEPENDENCY:
        path = where/name
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as stream:
            stream.write(raw[path.name])
    sys.path.insert(0,str(where))
    import threadpoolctl
    verify(Path(threadpoolctl.__file__).resolve()==where.resolve()/"threadpoolctl.py","module")
    verify(threadpoolctl.__version__=="3.6.0","version")


def run(hia,cc,path,source,archive,folder,mode):
    with tempfile.TemporaryDirectory() as vendor:
        supply(archive,Path(vendor))
        return evaluate(hia,cc,path,source,archive,folder,mode)


def evaluate(hia,cc,path,source,archive,folder,mode):
    verify(mode in ("old","fresh","preflight"),"mode")
    ev,inputs,train,sealed = registration(archive,folder)
    lock = Path(__file__).with_name("e6_hard.json").read_bytes()
    model,base,raws = models(hia,cc,path,source,archive,inputs,lock)
    groups = populations(ev,inputs,mode=="fresh")
    result = dict(columns=["mean","cvar","calls","J","gain","above_stop","unsafe_all",
                           "unsafe_reachable","changed_worlds","strict_and_safe","exact_id"],
                  lock=LOCK,mode=mode,runtime=ev.iohelper.runtime(),independent_law=False,adopted=False)
    verify(result["runtime"]==sealed["runtime"],"environment")
    if mode=="old":
        for k,ref in (("train",train),("selection",sealed)):
            result[k],_ = cohort(ev,model,base,raws,groups[k],ref)
    if mode=="fresh":
        public = sum((groups["block"+str(i)] for i in range(4)),[])
        result["fresh"],records = cohort(ev,model,base,raws,public)
        result["block_gain"] = subgroups(ev,records)
        result["seeds"] = SEEDS
    verify_sources(folder,sealed["source_manifest"])
    return result


if __name__=="__main__":
    verify(len(sys.argv)==8,"six paths and a mode")
    record = run(*map(Path,sys.argv[1:7]),sys.argv[7])
    print(json.dumps(record,sort_keys=True,separators=(",",":")))
