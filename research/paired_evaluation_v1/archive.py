"""Check the specific published retrospective evaluation. Never converts it to paired trials."""
from hashlib import sha1
import json
from pathlib import Path
import sys
from trial import EXPOSED, require

ROOT=Path(__file__).resolve().parent
COMMIT="143a05e75e0c2bc3bb2b7d23196316dff5968eb0"
BLOB="a73af4a73ca249006b05ec9f95c4d941fbb08bfa"
SOURCE="research/hcsn_rsi_stem_20261227/EVALUATION_RESULTS_v1.json"

def project(raw):
    oid=sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(oid==BLOB,"different archived blob")
    x=json.loads(raw)
    p=x["protocol"]
    rows=[]
    for r in x["rows"]:
        y=r["metrics"]["heads"]["prediction"]
        rows.append(dict(run=r["run"],step=r["selected_step"], checkpoint_sha256=r["checkpoint_sha256"],
            reported_keys=sorted(r),dataset_sha256=r["dataset_sha256"],baselines=sorted(r["baselines"]),
            episodes=r["metrics"]["episodes"],partition=r["metrics"]["partition"],count=y["count"],mse=y["mse"],
            persistence=r["baselines"]["current_observation_persistence"]["heads"]["prediction"]["mse"],
            load_inclusive_seconds=r["seconds_including_load_hash_and_initialization"],peak_allocated_bytes=r["peak_allocated_bytes"]))
    return dict(source=SOURCE,commit=COMMIT,git_blob=BLOB,source_keys=sorted(x),protocol_keys=sorted(p),
                protocol_type=p["schema"],protocol_sha256=x["protocol_sha256"],evaluator_sha256=x["evaluator_sha256"],
                exposed=any("prior exposure" in s for s in p["scientific_limits"]),
                single_seed="single seed" in p["scientific_limits"],rows=rows)

def assess(x):
    require(x["commit"]==COMMIT and x["git_blob"]==BLOB and x["exposed"],"archive identity")
    rows=x["rows"]
    require(len(rows)==4 and all(r["partition"]=="test" and r["dataset_sha256"]==EXPOSED for r in rows),
            "archive population")
    missing={"protocol":["generation","horizon","policy","slots","clusters","environment_sha"],
             "observations":["task_sha","slot","cluster","ack_at","receipt_sha","costs","retention_bps"]}
    require(not set(missing["protocol"])&set(x["protocol_keys"]), "protocol fields differ")
    require(all(not set(missing["observations"])&set(r["reported_keys"]) for r in rows),"row fields differ")
    return dict(eligible=False, reason="historical exposure, no prospective paired receipts",
                independent_clusters_proven=0,rows=len(rows),episodes_per_row=[r["episodes"] for r in rows],
                lower_mse_than_persistence=sum(r["mse"]<r["persistence"] for r in rows),
                absent_v1_fields=missing,baseline_names=rows[0]["baselines"],automatic_upgrade=False)

if __name__=="__main__":
    snapshot=json.loads((ROOT/"historical.json").read_text())
    if len(sys.argv)==2:
        require(project(Path(sys.argv[1]).read_bytes())==snapshot, "different historical projection")
    print(json.dumps(assess(snapshot),indent=2))
