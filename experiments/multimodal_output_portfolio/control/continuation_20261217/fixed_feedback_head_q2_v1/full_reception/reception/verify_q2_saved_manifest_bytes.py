"""Verify already-received Q2 ZIP namespace/manifests and saved byte mappings only."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/tmp/hepta_ndu_20261217")
ZIP = ROOT / "q2_fixed_feedback_head_originals_148.received.zip"
OUT = ROOT / "q2_fixed_feedback_head_originals_148"
REPORT = ROOT / "Q2_RAW_ORIGINALS_MANIFEST_VERIFICATION.json"
def need(ok, msg):
    if not ok:
        raise ValueError(msg)
def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def git(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
raw=ZIP.read_bytes()
need(ident(raw)=={"bytes":48398874,"sha256":"34e96fcb0445c70d284e29ba278bfe6090912b22181d86a42def242d4e5ccd18"},"raw ZIP")
with zipfile.ZipFile(ZIP) as z:
    files={i.filename:z.read(i) for i in z.infolist()}
need(len(files)==148 and sum(map(len,files.values()))==48375228,"148 complete originals")
outer=json.loads(files["ARTIFACT_MANIFEST.json"])
child=json.loads(files["calculation/ARTIFACT_MANIFEST.json"])
need(outer["schema"]=="hepta.neural-media.fixed-feedback-head.parent-artifacts.v1"
     and outer["manifest_excludes_itself"] is True
     and outer["external_input_and_source_originals_excluded"] is True,"outer manifest scope")
expected={n:ident(b) for n,b in files.items() if n!="ARTIFACT_MANIFEST.json"}
need(len(expected)==147 and outer["files"]==expected,"all 147 outer identities")
calc={n[len("calculation/"):]:b for n,b in files.items() if n.startswith("calculation/")}
need(len(calc)==143 and set(files)-{"calculation/"+n for n in calc}
     =={"ARTIFACT_MANIFEST.json","parent_receipt.json","child_phase.json","child.stdout","child.stderr"},
     "exact 143 child plus 5 lifecycle originals")
want={n:{"name":n,**ident(b)} for n,b in calc.items() if n!="ARTIFACT_MANIFEST.json"}
rows={r["name"]:r for r in child["files"]}
need(len(child["files"])==len(rows)==142 and rows==want,"all child identities including raw verification")
need(child["schema"]=="neural-media-artifact-manifest-fixed-feedback-head-v1"
     and child["verification_sha256"]==ident(calc["verification.json"])["sha256"]
     and child["total_before_manifest"]==sum(x["bytes"] for x in rows.values())
     and child["output_cap"]==96*(1<<20),"child complete byte accounting")
bundles=[]
for cohort in ("candidate_train","retained_eval"):
    for i in range(8):
        name=f"{cohort}/tree_{i:02d}.json"
        rec=json.loads(calc[name]);body=calc[name[:-5]+".payloads.bin"]
        storage=rec["payload_storage"]
        need(rec["schema"]=="neural-media-complete-tree-payload-v1"
             and rec["payloads_fully_saved"] is True
             and len(rec["payloads"])==76 and storage["count"]==76
             and len(storage["offsets"])==76 and storage["deduplicated"] is False,
             "complete saved payload mapping")
        cursor=0
        for j,p in enumerate(rec["payloads"]):
            need(storage["offsets"][j]==cursor and type(p["bytes"]) is int and 0<=p["bytes"]<=32768,
                 "contiguous bounded payload slice")
            piece=body[cursor:cursor+p["bytes"]]
            need(ident(piece)=={"bytes":p["bytes"],"sha256":p["sha256"]},"all original slice hashes")
            cursor+=p["bytes"]
        need(cursor==len(body) and storage["bundle"]=={"name":name[:-5]+".payloads.bin",**ident(body)},
             "complete saved bundle hash and length")
        bundles.append({"name":name[:-5]+".payloads.bin",**ident(body),"payloads":76})
verification=json.loads(calc["verification.json"])
parent=json.loads(files["parent_receipt.json"])
phase=json.loads(files["child_phase.json"])
OUT.mkdir(exist_ok=False)
for n,b in files.items():
    path=OUT/n;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        need(f.write(b)==len(b),"complete original extraction")
    need(path.read_bytes()==b,"extracted original byte readback")
report={"schema":"hepta.q2.saved-data-complete-reception.v1",
 "zip":{"path":str(ZIP),**ident(raw),"git_blob":git(raw)},
 "originals_root":str(OUT),"file_count":148,"original_bytes":48375228,
 "outer_manifest":{"git_blob":git(files["ARTIFACT_MANIFEST.json"]),**ident(files["ARTIFACT_MANIFEST.json"])},
 "child_manifest":{"git_blob":git(calc["ARTIFACT_MANIFEST.json"]),**ident(calc["ARTIFACT_MANIFEST.json"])},
 "manifest_all_files_checked":True,"all_crc_previously_checked":True,
 "complete_bundle_count":len(bundles),"complete_payloads":sum(x["payloads"] for x in bundles),
 "bundles":bundles,
 "reported_status_only":{"parent_passed":parent.get("passed"),"parent_child_started":parent.get("child_started"),
  "phase_complete":phase.get("complete"),"worker_completed":verification.get("completed"),
  "decision":verification.get("decision")},
 "media_codec_reexecuted":False,"model_reexecuted":False,"interval_recomputed":False,
 "new_H_process_or_write":False,"new_CI":False,
 "all_originals":[{"name":n,**ident(b),"git_blob":git(b)} for n,b in sorted(files.items())]}
REPORT.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:report[k] for k in ("zip","originals_root","file_count","original_bytes",
 "outer_manifest","child_manifest","complete_bundle_count","complete_payloads","reported_status_only")},sort_keys=True))

