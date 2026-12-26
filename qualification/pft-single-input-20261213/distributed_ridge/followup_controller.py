"""Whitelisted independent follow-up; never reads the unknown recovery outputs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import time

INPUTS = {
  "PROTOCOL.md": {
    "bytes": 4346,
    "sha256": "d1572063d98cf3a909a6a61fbe32e50f0198cc1c64c1952d80024498c67af218"
  },
  "worker.py": {
    "bytes": 15996,
    "sha256": "0edccb55eb42a44e8d26dfe3ce098bb268a67640a52bac8c9affdacbd2673568"
  },
  "static_head.py": {
    "bytes": 4965,
    "sha256": "b8104668f5f5c6efa4e47fcc217e9a44586136bc1fd0a578379998bbe56a922a"
  },
  "canonical_problem.json": {
    "bytes": 1066,
    "sha256": "0e66ebe7aec0e7c9f7ec9682d10de72f7a11204f8cec22e0627348cdb0b77195"
  },
  "initial_strict_rejection.json": {
    "bytes": 743,
    "sha256": "738e89d4cd315836b296ffeab407f8de12537de8ce47fbe1c6fe7237d22641ac"
  },
  "PROTOCOL_ADDENDUM.md": {
    "bytes": 2061,
    "sha256": "e33ad87273e75079770435d704e19f272200b9a9ff2c757091edd1a1043b855c"
  },
  "canonical_adapter.py": {
    "bytes": 4007,
    "sha256": "a64efced85fc8061f561b5163c094d2679317a8c54d912201c7e02e24cf31690"
  },
  "fresh_training.npz": {
    "bytes": 862163,
    "sha256": "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82"
  },
  "gram_left.npy": {
    "bytes": 574720,
    "sha256": "e201b3cfb55fc89cd2276d399bc24e34b6bd8dfe7eb1742a81046c417bece0dc"
  },
  "gram_left.receipt.json": {
    "bytes": 2463,
    "sha256": "b8809467db6a46fe0c27c40c4cff67fbd6a64113ccfaa8b7073799e45827141e"
  },
  "gram_right.npy": {
    "bytes": 574720,
    "sha256": "3bf160a8770290d902ea85ecfe2d400805da0373642a2bb0adf7041504404920"
  },
  "gram_right.receipt.json": {
    "bytes": 2460,
    "sha256": "7caa2ee4e4ea41819d88e2908843ef662e059354ab9b0078f446634a8f700455"
  },
  "dual.npy": {
    "bytes": 98752,
    "sha256": "0cdd94baf8e03ad567dc22beb5e1608ac35b87b18c2e70a7bfcd8449e76ef7df"
  },
  "dual.receipt.json": {
    "bytes": 3578,
    "sha256": "3faccfd8af1bf4591102ef0f1df041e50923de66f2863ae41d3f21b1d00f5ae0"
  },
  "adapter_solve.receipt.json": {
    "bytes": 1140,
    "sha256": "78057c8239ae0d5e4482be1da800137ed90b52285dd8e99bb6023a46346d5aee"
  }
}
RIGHT_BUNDLE_SHA = "ddb17ebd1c8150e4f603592a057128cbbc65a49758e24ec3c6fe73232ffcf67f"
ORIGINAL_ID = "1a27341b089-10ced-16ddf"
ORIGINAL_DIGEST = "c607ffe1742dc96ebd2f8de9e204b0b28ec4a215eb3e591cc360cf28cf25c67d"
FOLLOWUP_KEY = "pft-dist-ridge-20261214-r0-rho001-v1-rog-independent-followup-after-fence"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def publish(path,data):
    with path.open("xb") as f:
        f.write(data)
def dump(path,obj):
    publish(path,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def file_meta(path):
    data=path.read_bytes()
    return {"bytes":len(data),"sha256":sha(data)}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-directory",required=True)
    parser.add_argument("--destination-directory",required=True)
    args=parser.parse_args()
    source=Path(args.source_directory)
    destination=Path(args.destination_directory)
    management=json.loads((source/"fence_result.json").read_text())
    result=management["result"]
    if not (result["job_id"]==ORIGINAL_ID and result["request_digest"]==ORIGINAL_DIGEST and
            result["state"]=="retired_unobserved" and result["future_original_launch_fenced"] is True and
            result["retirement_publication_confirmed"] is True and result["historical_execution_outcome"]=="unknown" and
            result["fence_sha256"]=="a160b27a9efc9c492c8dc9b958c6c97b4ac5a4c536a177bdb0d4002fa4ca7da3"):
        raise ValueError("No affirmative exact-identity fence")
    destination.mkdir(mode=0o700,parents=False,exist_ok=False)
    copied={}
    for name,spec in INPUTS.items():
        data=(source/name).read_bytes()
        if len(data)!=spec["bytes"] or sha(data)!=spec["sha256"]:
            raise ValueError("Whitelisted input mismatch: "+name)
        publish(destination/name,data)
        copied[name]=spec
    for name in ("fence_result.json","PROTOCOL_FOLLOWUP.md","followup_controller.py"):
        data=(source/name).read_bytes()
        publish(destination/name,data)
        copied[name]={"bytes":len(data),"sha256":sha(data)}
    bundle=(source/"weights_return_bundle.json").read_bytes()
    if sha(bundle)!=RIGHT_BUNDLE_SHA:
        raise ValueError("Actual Mac return bundle mismatch")
    right=json.loads(bundle)["files"]
    if set(right)!={"weights_right.npy","weights_right.receipt.json","adapter_recover_right.receipt.json"}:
        raise ValueError("Unexpected right-hand payload")
    for name,spec in right.items():
        data=base64.b64decode(spec["base64"],validate=True)
        if len(data)!=spec["bytes"] or sha(data)!=spec["sha256"]:
            raise ValueError("Right artifact mismatch: "+name)
        publish(destination/name,data)
        copied[name]={"bytes":len(data),"sha256":sha(data)}
    inventory={"schema":1,"original_job_id":ORIGINAL_ID,"original_outcome":"unknown",
               "original_request_digest":ORIGINAL_DIGEST,
               "original_fence_sha256":result["fence_sha256"],
               "followup_idempotency_key":FOLLOWUP_KEY,"files_copied":copied,
               "actual_right_bundle_sha256":RIGHT_BUNDLE_SHA,
               "original_unknown_recovery_outputs_read_or_accepted":False}
    dump(destination/"source_inventory.json",inventory)
    begin=time.perf_counter()
    subprocess.run([sys.executable,str(destination/"canonical_adapter.py"),"recover","--side","left","--owner","rog"],check=True)
    subprocess.run([sys.executable,str(destination/"canonical_adapter.py"),"compare"],check=True)
    elapsed=time.perf_counter()-begin
    comparison=json.loads((destination/"comparison.json").read_text())
    names=list(copied)+["source_inventory.json","weights_left.npy","weights_left.receipt.json",
                      "adapter_recover_left.receipt.json","weights_distributed.npy","weights_central.npy",
                      "comparison.json","adapter_compare.receipt.json"]
    manifest={"schema":1,"scope":"Known inputs, actual Mac shard and explicit independent post-fence follow-up outputs",
              "original_job_outcome":"unknown","followup_children_seconds":elapsed,
              "qualification_passed":comparison["qualification_passed"],
              "files":{name:file_meta(destination/name) for name in sorted(names)}}
    dump(destination/"ARTIFACT_MANIFEST.json",manifest)
    archive=source/"distributed_ridge_post_fence_core.tar.gz"
    with archive.open("xb") as output:
        with tarfile.open(fileobj=output,mode="w:gz") as tar:
            for name in sorted(names+["ARTIFACT_MANIFEST.json"]):
                tar.add(destination/name,arcname="distributed_ridge/"+name,recursive=False)
    print(json.dumps({"stage":"post_fence_core_archive","archive":str(archive),
                      "bytes":archive.stat().st_size,"sha256":sha(archive.read_bytes()),
                      "files":len(names)+1,"qualification_passed":comparison["qualification_passed"],
                      "original_job_outcome":"unknown","followup_children_seconds":elapsed},sort_keys=True))
if __name__=="__main__":
    main()

