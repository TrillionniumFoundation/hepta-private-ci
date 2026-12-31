"""Create a reproducible public derivative without private service receipts."""
import argparse,hashlib,json,re,shutil,zipfile
from pathlib import Path
import numpy as np
def sha(b):return hashlib.sha256(b).hexdigest()
def metadata(b):return dict(bytes=len(b),sha256=sha(b))
def encode(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def clean(b):
    text=b.decode()
    if re.search(r"hia://artifacts/|libfile_|/workspace/scratch/|/home/alex/|\b(?:a|ctx)-[0-9a-f]{32}\b",text):
        raise ValueError("private identifier remains in public text")

def prepare(run,repo,review,out):
    out.mkdir(parents=True,exist_ok=False);provenance=[]
    prefix=Path("research/reduced_integer_cell_projection_20261231")
    def put(relative,raw,origin=None,removed=None):
        if str(relative).endswith((".json",".md",".py",".hepta")):clean(raw)
        p=out/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        if origin is not None:provenance.append(dict(path=str(relative),original=metadata(origin),
            public=metadata(raw),removed_fields=removed or []))
    tool=Path("tools/hcsn/reduced_integer_cell_projection_20261231")
    for name in ("binding.py","qualify_native.py"):
        put(tool/name,(run/"source"/tool/name).read_bytes())
    put(tool/"test_native_evidence.py",(run.parent/"test_native_evidence.py").read_bytes())
    put(tool/"mechanical.py",(repo/tool/"mechanical.py").read_bytes())
    for name in ("PROTOCOL.json","RESULT.json"):
        raw=(run/name).read_bytes();put(prefix/name,raw,raw)
    raw=(run/"RUNTIME_main.json").read_bytes();put(prefix/"RUNTIME.json",raw,raw)
    decisions=[]
    for p in sorted((run/"decisions").glob("*.json")):
        raw=p.read_bytes();value=json.loads(raw);removed=["receipts"]
        public={k:v for k,v in value.items() if k!="receipts"};decisions.append(public)
        provenance.append(dict(path="DECISIONS.public.json#"+p.stem,original=metadata(raw),
            public=metadata(encode(public)),removed_fields=removed))
    put(prefix/"DECISIONS.public.json",encode(decisions))
    capsule=out/prefix/"PUBLIC_REPLAY_CAPSULE.zip"
    with zipfile.ZipFile(capsule,"x",zipfile.ZIP_DEFLATED) as z:
        for p in sorted((run/"source").rglob("*")):
            if p.is_file():
                raw=p.read_bytes();clean(raw);z.writestr("source/"+str(p.relative_to(run/"source")),raw)
        for p in sorted((run/"inputs").iterdir()):
            raw=p.read_bytes();public=raw;removed=[]
            if p.name=="DECISIONS.json":
                values=json.loads(raw);public=encode([{k:v for k,v in x.items() if k!="receipts"} for x in values])
                removed=["[*].receipts"]
            elif p.name=="COLD_RESULT.json":
                value=json.loads(raw);removed=[k for k in value if k!="decision"];public=encode(dict(decision=value["decision"]))
            if p.suffix==".json":clean(public)
            if p.suffix==".npz":
                with np.load(p,allow_pickle=False) as model:
                    if "metadata" in model:clean(model["metadata"].tobytes())
            z.writestr("inputs/"+p.name,public)
            provenance.append(dict(path="PUBLIC_REPLAY_CAPSULE.zip!inputs/"+p.name,
                original=metadata(raw),public=metadata(public),removed_fields=removed))
    target=Path("research/reduced_typed_query_root_review_20261231")
    put(target/"review.py",(repo/target/"review.py").read_bytes())
    for name in ("PRE_RUN.json","RESULT.json"):put(target/name,(review/name).read_bytes())
    bound=Path("research/bellman_recursive_pruning_independent_20261231/INTEGER_RESOURCE_BOUND_ROOT_REVIEW_ZH.md")
    put(bound,(repo/bound).read_bytes())
    put(prefix/"PROVENANCE.json",encode(dict(schema="hepta.reduced-query.public-derivative.v1",
        transformations=provenance,complete_private_evidence_retained=True,
        native_invocations_added_by_publication=0,
        replay="Run prepare on the derivative inputs to freeze a new cohort; original PROTOCOL commits original private bytes.")))
    print(json.dumps(dict(files=sum(p.is_file() for p in out.rglob("*")),capsule=metadata(capsule.read_bytes()))))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("run","repo","review","out"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args();prepare(a.run,a.repo,a.review,a.out)
