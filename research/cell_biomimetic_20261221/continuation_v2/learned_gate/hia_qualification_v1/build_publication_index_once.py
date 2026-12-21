"""Create publication inventory; does not alter or rerun any scientific source/data."""
import hashlib,json,pathlib,stat
root=pathlib.Path("/home/qian-qi/hepta-cell-8250-learned-gate-hia-colab-v1")
rows=[]
def add(source,target,category):
    st=source.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ValueError("plain file "+str(source))
    raw=source.read_bytes()
    if len(raw)>500*1024:raise ValueError("blob gate "+str(source))
    rows.append({"source_absolute_path":str(source),"target_relative_path":target,"bytes":len(raw),
        "sha256":hashlib.sha256(raw).hexdigest(),"category":category})
def tree(source,target,category):
    for p in sorted(source.rglob("*")):
        if p.is_symlink():raise ValueError("symlink")
        if p.is_file():add(p,target+"/"+p.relative_to(source).as_posix(),category)
tree(root/"independent_archive_v1/extracted/run","run","unaltered_original_archive_member")
tree(root/"formal_outer_receipts_v1","formal_outer_receipts_v1","original_provider_receipt")
tree(root/"postfetch_saved_verifier_control_v1","postfetch_saved_verifier_control_v1","ROG_independent_verifier_process")
tree(root/"postfetch_saved_verification_v1","postfetch_saved_verification_v1","ROG_independent_saved_verification")
for name in ("RESULT_ZH.md","verify_archive_once.py","run_saved_once.py","build_publication_index_once.py"):
    add(root/name,name,"postfetch_report_or_verification_source")
for name in ("ACTUAL_ARCHIVE_MEMBERS.json","POSTFETCH_VERIFICATION.json"):
    add(root/"independent_archive_v1"/name,"independent_archive_v1/"+name,"independent_complete_archive_verification")
tree(pathlib.Path("/tmp/hepta-learned-gate-hia-8250-capsule-v1"),"capsule_v1","frozen_capsule_and_review")
tree(pathlib.Path("/tmp/hepta-learned-gate-hia-8250-cloud-probe-v1"),"cloud_preflight_v1","read_only_metadata_preflight")
tree(pathlib.Path("/tmp/hepta-learned-gate-pair-integration-8250-plan-v1"),"next_pair_plan_v1","static_next_slice_not_executed")
names=[r["target_relative_path"] for r in rows]
if len(set(names))!=len(names):raise ValueError("duplicate publication name")
doc={"schema":"hepta.learned_gate_hia.publication_inventory.v1","status":"READY_FOR_ROOT_INTEGRATION_NOT_PUSHED",
"source_unchanged":True,"file_count":len(rows),"total_tree_bytes":sum(r["bytes"] for r in rows),
"max_individual_file_bytes":max(r["bytes"] for r in rows),
"original_archive_not_single_git_blob":{"path":str(root/"learned-gate-hia-evidence.tar.gz"),"bytes":37463539,
"sha256":"2c4670cae11f80cbf66519e5199906edd687934d48a816f8738f6942121a3761","complete_preserved":True},
"upstream_reuse":"439 files under run/upstream are exact previously published blobs; no new data generation",
"files":rows}
raw=(json.dumps(doc,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()
if len(raw)>500*1024:raise ValueError("inventory blob gate")
with (root/"PUBLICATION_INDEX.json").open("xb") as f:f.write(raw)
print(json.dumps({"status":doc["status"],"publication_index_bytes":len(raw),
"publication_index_sha256":hashlib.sha256(raw).hexdigest(),"file_count":len(rows),
"total_tree_bytes":doc["total_tree_bytes"],"max_file_bytes":doc["max_individual_file_bytes"],
"result_sha256":hashlib.sha256((root/"RESULT_ZH.md").read_bytes()).hexdigest(),
"archive_verification_sha256":hashlib.sha256((root/"independent_archive_v1/POSTFETCH_VERIFICATION.json").read_bytes()).hexdigest()},sort_keys=True))
