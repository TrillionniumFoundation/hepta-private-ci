import hashlib,json,pathlib,subprocess
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc");S=B/"source"
fix=json.loads((B/"gate-fix-v1/RESULT.json").read_text());assert fix["exit_code"]==0
delta=(B/"gate-fix-v1/raw-fix-delta.patch").read_bytes()
assert hashlib.sha256(delta).hexdigest()=="2c0ac1275f1564e1b2e72f757a2381404f162207f87d71f3690f6503291ba6e5"
name="codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs";target=S/name
before=target.read_bytes();assert hashlib.sha256(before).hexdigest()=="d7d236334629b59b0cb26746fee8ec8aafe933cc0e5383982f5038304b0842df"
baseline=subprocess.check_output(["/usr/bin/git","show","HEAD:"+name],cwd=S)
entry=next(x for x in json.loads((B/"BASE_SOURCE_MANIFEST.json").read_text())["entries"] if x["path"]==name)
assert hashlib.sha256(baseline).hexdigest()==entry["sha256"]
target.write_bytes(baseline);assert target.read_bytes()==baseline
for item in json.loads((B/"candidate-v1/MANIFEST.json").read_text())["files"]:
 assert hashlib.sha256((S/item["path"]).read_bytes()).hexdigest()==item["sha256"]
receipt={"schema":"hepta.fixed-anchor-state.scoped-fix-reconciliation.v1","raw_fix_delta_preserved":True,"raw_delta_sha256":hashlib.sha256(delta).hexdigest(),"restored_unrelated_path":name,"autofixed_sha256":hashlib.sha256(before).hexdigest(),"restored_baseline_sha256":entry["sha256"],"reason":"Only two unrelated PoisonError closure style rewrites occurred; preserve the scoped 9B candidate exactly.","all_candidate_source_bytes_restored_to_tested":True,"functional_tests_rerun":False}
with (B/"FIX_SCOPE_RECONCILIATION.json").open("x") as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write("\n")
print(json.dumps(receipt,indent=2))
