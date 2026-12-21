"""Publish preparation: byte/hash inventory only; no project/scientific imports."""
import hashlib,json,pathlib
BASE=pathlib.Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
OUT=BASE/"norm2d_and_b33_v1"
PREFIX="experiments/multimodal_output_portfolio/control/continuation_20261217/norm2d_and_b33_v1/"
paths=set()
for name in ["full_theta_phase1_signed_kappa_norm2d_observed_v1","full_theta_phase1_signed_kappa_norm2d_control_v1"]:
 for p in (BASE/name).rglob("*"):
  if p.is_file() and ".parts" not in p.parts and not any(x.endswith(".parts") for x in p.parts):
   paths.add(p)
author=BASE/"main_bbe2_remaining_source_audit_v1/batch_33_wire_operator_multimodal_consumers_9b849"
d=json.loads((author/"DELIVERY.json").read_bytes())
for row in d["payload_files"]:
 p=author/row["file"]; b=p.read_bytes()
 assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
 assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==row["git_blob"]
 paths.add(p)
for name in ["DELIVERY.json","ROOT_REVIEW.json","ROOT_DD25_TRANSFER_REVIEW.json","ROOT_CURRENT_COVERAGE_DD25.json","root_acceptance_v1.py"]:
 paths.add(author/name)
peer=BASE/"batch33_independent_reception_peer_v1"
paths.update(p for p in peer.iterdir() if p.is_file())
paths.update(p for p in (peer/"actual_one").iterdir() if p.is_file())
for name in ["PROGRESS_ZH.md","EXISTING_PEER_GIT_OBJECTS.json","OLD_SEVEN_RECOVERY.json","prepare_publication.py"]:
 paths.add(OUT/name)
rows=[]
for p in sorted(paths):
 assert not p.is_symlink() and p.is_file()
 b=p.read_bytes(); b.decode("utf-8")
 rel=p.relative_to(BASE).as_posix()
 rows.append({"source":str(p),"relative_source":rel,"repository_path":PREFIX+rel,
 "bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
 "git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()})
for row in json.loads((OUT/"EXISTING_PEER_GIT_OBJECTS.json").read_bytes()):
 row=dict(row);row["repository_path"]=PREFIX+row["relative_source"];rows.append(row)
recovery=json.loads((OUT/"OLD_SEVEN_RECOVERY.json").read_bytes())
for row in recovery["restored"]:
 p=pathlib.Path(row["source"]); b=p.read_bytes()
 assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
 rows.append(dict(row,relative_source=p.relative_to(BASE).as_posix(),normal_git_provenance="reconnected original file; normal Git create/full-fetch"))
rp=BASE/"signed_kappa_prefix_and_b32_v1/RECOVERY_AFTER_RECONNECT.json";b=rp.read_bytes()
rows.append({"source":str(rp),"relative_source":rp.relative_to(BASE).as_posix(),
 "repository_path":"experiments/multimodal_output_portfolio/control/continuation_20261217/signed_kappa_prefix_and_b32_v1/RECOVERY_AFTER_RECONNECT.json",
 "bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()})
assert len({r["repository_path"] for r in rows})==len(rows)
rows.sort(key=lambda r:r["repository_path"])
plan={"schema":"hepta.norm2d-and-b33-publication.v1","parent_commit":"0fc1789909b53d4d33c62c07b09efdb63119be10",
"parent_tree":"ea40fade8c1e1314853cabc5afe9575657182515","repository":"TrillionniumFoundation/hepta-private-ci",
"branch":"research/ndu-controlled-generation-20261213","prefix":PREFIX,
"files":rows,"file_count":len(rows),"bytes":sum(r["bytes"] for r in rows),
"scientific_full_manifest_files":57,"scientific_full_manifest_bytes":50010377,
"scientific_large_artifacts_in_this_commit":False,"independent_scientific_reception_pending":True,
"thetaF":None,"formal_fixed_paths":1643,"formal_dd25_paths":1645,"whole_repository_audit_complete":False,
"prior_original_seven_restored":7,"f30_test_status":"cancelled exit -15"}
out=OUT/"PUBLICATION_PLAN.json";data=(json.dumps(plan,ensure_ascii=False,indent=2)+"\n").encode()
with out.open("xb") as f:f.write(data)
print(json.dumps({"file_count":plan["file_count"],"bytes":plan["bytes"],"plan_bytes":len(data),
"plan_sha256":hashlib.sha256(data).hexdigest(),"plan_git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}))
