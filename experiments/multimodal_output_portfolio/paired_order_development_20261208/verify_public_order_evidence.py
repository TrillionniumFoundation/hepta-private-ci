"""Independent file-only verification of the synthetic order qualification; no runtime or model dependency."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(root):
    run = root / "ORIGINAL_RUN"
    original = root / "READONLY_VERIFICATION" / "VERIFIED.json"
    assert sha(original)=="5f5600d458dafb9a1b2a4d91399319673f8f407cdfaef600db172f3c2175e127"
    verified = json.loads(original.read_bytes())
    assert sha(run/"RESULT.json")==verified["result_sha256"]=="dc299520595ab60fec14a59dfe4e590c7e18cabd4cf2c69d9b0060bb45c885fa"
    index = run/"ALL_FILES.json"
    assert sha(index)==verified["all_files_sha256"]=="111cf9644b2ccbbe3474ebfa610e23c01dc0565af4174c1ba5469066f99db599"
    rows = json.loads(index.read_bytes())["files"]
    expected = {r["path"]:(r["bytes"],r["sha256"]) for r in rows}
    assert len(rows)==len(expected)==82
    expected["ALL_FILES.json"]=(index.stat().st_size,sha(index))
    actual = {str(f.relative_to(run)):(f.stat().st_size,sha(f)) for f in run.rglob("*") if f.is_file() and not f.is_symlink()}
    assert expected==actual and not any(f.is_symlink() for f in run.rglob("*"))
    archive=root/"READONLY_VERIFICATION"/"ORIGINAL_COMPLETE.tar.gz"
    assert sha(archive)==verified["archive_sha256"]=="2ec1a2c2806832218f92df32ed4a9baad2a191c17d25bfa7d36b0c1867195777"
    names = {"ORIGINAL_RUN/"+s for s in actual}|{"INPUT_PREFLIGHT.json","synthetic_order_probe_v1.py","SYNTHETIC_ORDER_PROTOCOL_V1.json","SOURCE_SEAL.json"}
    with tarfile.open(archive,"r:gz") as t:
        members=t.getmembers();assert len(members)==len(names)==87 and {m.name for m in members}==names
        for m in members:assert m.isfile() and t.extractfile(m).read()==(root/m.name).read_bytes()
    metrics={}
    for dataset in ["train","holdout"]:
        delivered=json.loads((run/(dataset.upper()+"_DELIVERED_TEXT.json")).read_bytes())
        metrics[dataset]={}
        for col in ("native_unrestricted_text","native_restricted_text","pooled_delivered_text","ordered_delivered_text"):
            metrics[dataset][col]=[sum(x[col]==x["target_text"] for x in delivered),len(delivered),
                sum(delivered[i][col]==[0,0] and delivered[i+1][col]==[0,1] for i in range(0,len(delivered),2))]
    assert metrics==verified["actual_delivery_rows_recomputed"]
    return {"status":"all_original_file_and_delivery_records_verified","original_full_verifier_receipt_sha256":sha(original),
        "full_run_files":len(actual),"full_run_bytes":sum(v[0] for v in actual.values()),"all_files_sha256":sha(index),
        "result_sha256":verified["result_sha256"],"full_archive_members":len(names),"archive_bytes":archive.stat().st_size,
        "archive_sha256":sha(archive),"delivered_text_metrics":[metrics],"metric_tuple":["correct","examples","both_orientations_correct"],
        "raw_pair_packet_files":sum(k.startswith("PAIRS/") for k in actual),"path_or_service_identifiers_in_this_receipt":False,
        "model_or_tensor_rerun":False,"provider_calls":0}
if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2)+"\n",end="")
