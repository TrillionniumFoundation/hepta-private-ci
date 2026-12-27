"""Bind a small ingest worker to actual published source and input-only gate."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

HERE=Path(__file__).resolve().parent
GIT_BASE="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
GIT_ROOT="experiments/multimodal_output_portfolio/generator_capability_20261227"
OLD_SHA="8a442f04a64c857d8fc73f288a0a9c4b812ac18ce0f09dc58d453db4ff9cab78"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def locator(commit,git_path,local):
    path=PurePosixPath(git_path)
    if (not re.fullmatch("[0-9a-f]{40}",commit) or path.is_absolute() or ".." in path.parts
            or "\\" in git_path or any(c.isspace() for c in git_path)):
        raise ValueError("Immutable commit and safe Git path required")
    return {"url":GIT_BASE+commit+"/"+git_path,"bytes":Path(local).stat().st_size,"sha256":sha(local)}

def build(args):
    gate=json.loads(args.gate_local.read_text())
    required={"PROTOCOL.json","REFERENCE_PINS.json","prepare_inputs.py","training_inputs.py",
              "split_draft/mnist_train_row_order.npy"}
    if (gate.get("status")!="source_protocol_published" or gate.get("allow_ingest") is not True
            or gate.get("allows_sealed_evaluation") is not False
            or gate.get("source_commit")!=args.source_commit
            or set(gate.get("source_sha256",{}))!=required):
        raise ValueError("Actual publication and explicit input-only gate required")
    files={}
    for name,pin in gate["source_sha256"].items():
        local=HERE/name
        if sha(local)!=pin:
            raise ValueError("Published source mismatch: "+name)
        files["source/"+name]=locator(args.source_commit,args.source_git_root+"/"+name,local)
    files["INGEST_GATE.json"]=locator(args.gate_commit,args.gate_git_path,args.gate_local)
    pins=json.loads((HERE/"REFERENCE_PINS.json").read_text())
    members={}
    for p in list(pins["old_references"].values())+list(pins["checkpoints"].values()):
        local=args.old_root/p["path"]
        if local.stat().st_size!=p["bytes"] or sha(local)!=p["sha256"]:
            raise ValueError("Original old input mismatch")
        members[p["path"]]={k:p[k] for k in ("bytes","sha256")}
    old=json.loads(args.old_cloud_index.read_text())["train_seed1103.py"]["download_contracts"]
    if old["restored_sha256"]!=OLD_SHA:
        raise ValueError("Original6e archive identity changed")
    common={"other_scientific_metadata":131072,"worker_config_logs_failure":524288,
      "outer_zip_headers":65536,"receipt_reserve":65536}
    bounds={"retention_passed":{"scientific_packages":22000000,"quarantine_json":2750000,**common},
      "retention_rejected":{"scientific_packages":0,"quarantine_json":27500000,**common},
      "packaging_partial":{"scientific_packages":22000000,"quarantine_json":2750000,**common}}
    if any(sum(branch.values())>=33554432 for branch in bounds.values()):
        raise AssertionError("Uncompressed artifact bound exceeds runtime contract")
    template=HERE/"ingest_worker_template.py"
    config={"files":files,"old_members":members,
      "old_archive":{"restored_parts":old["restored_parts"],"restored_sha256":OLD_SHA},
      "work_name":"ndu_capability_ingest_work_"+sha(args.gate_local)[:10],
      "artifact_name":"ndu_capability_ingest_artifacts.zip",
      "receipt_name":"ndu_capability_ingest_receipt.json",
      "internal_wall_seconds":540,"max_artifact_bytes":33554432,"max_work_file_bytes":1073741824,
      "artifact_uncompressed_upper_bounds":bounds,"builder_sha256":sha(__file__),
      "template_sha256":sha(template),"scientific_sources_modified":False,
      "allows_model_training":False,"allows_sealed_evaluation":False}
    source=template.read_text()
    if source.count("CONFIG = None")!=1:
        raise ValueError("Template binding slot changed")
    source=source.replace("CONFIG = None","CONFIG = "+repr(config))
    compile(source,"ingest_capability.py","exec")
    if len(source.encode())>65536:
        raise ValueError("HeptaRuntime source-byte envelope exceeded")
    args.output.mkdir(parents=True,exist_ok=False)
    worker=args.output/"ingest_capability.py"
    worker.write_text(source)
    index={"schema":"hepta.ndu.capability-ingest-worker-index.v1",
      "source_commit":args.source_commit,"gate_commit":args.gate_commit,
      "worker":{"file":worker.name,"bytes":worker.stat().st_size,"sha256":sha(worker)},
      "expected_artifacts":[config["receipt_name"],config["artifact_name"]],
      "configuration":config,"actual_ingest_executed":False}
    out=args.output/"INGEST_WORKER_INDEX.json"
    out.write_text(json.dumps(index,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"index":str(out),"sha256":sha(out),"worker":index["worker"]}))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-commit",required=True)
    p.add_argument("--source-git-root",default=GIT_ROOT)
    p.add_argument("--gate-commit",required=True)
    p.add_argument("--gate-git-path",required=True)
    p.add_argument("--gate-local",type=Path,required=True)
    p.add_argument("--old-root",type=Path,required=True)
    p.add_argument("--old-cloud-index",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    build(p.parse_args())
