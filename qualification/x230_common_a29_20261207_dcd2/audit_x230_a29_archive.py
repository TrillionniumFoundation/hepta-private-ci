"""Stored-byte audit only; does not rerun build, Agentd, or a model."""
import hashlib,json,tarfile
from pathlib import Path
p=Path("research-notes/x230-a29-results.tar.gz");raw=p.read_bytes()
git=lambda b:hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
assert len(raw)==125889
assert hashlib.sha256(raw).hexdigest()=="d282ec4e8df87146984d6bf610d6a164a314c9d29d5f38843b9fc3f58c793bdd"
assert git(raw)=="ed7a8d878ecb515d0c4dccc8e337e234df1bd5ef"
with tarfile.open(p,"r:gz") as t:
 ms=t.getmembers()
 assert len(ms)==len({m.name for m in ms})==81
 assert all(m.isfile() and m.mode==0o600 and not m.name.startswith("/") and ".." not in Path(m.name).parts and 0<=m.size<=16*1024*1024 for m in ms)
 fs={m.name:t.extractfile(m).read() for m in ms}
read=lambda n:json.loads(fs[n])
m=read("MANIFEST.json")
assert hashlib.sha256(fs["MANIFEST.json"]).hexdigest()=="e081eb08a096bb911678410cfec0c6dcca4c0efc9da1cddb2bd30c679df190db"
assert len(m["entries"])==80 and set(fs)=={"MANIFEST.json"}|{e["path"] for e in m["entries"]}
for e in m["entries"]:
 b=fs[e["path"]]
 assert len(b)==e["bytes"] and hashlib.sha256(b).hexdigest()==e["sha256"] and git(b)==e["git_blob_sha1"]
assert sum(len(fs[e["path"]]) for e in m["entries"])==919160
commit="a29f43b78d28153f4a33b45578d19972d51ea17d";tree="9568397c73955cf20ca47135b64f85bf74dab6dd"
b=read("build/EXECUTION.json")
assert b["commit"]==commit and b["tree"]==tree and b["status"]=="built_and_cli_boundaries_passed"
assert b["model_calls"]==b["fits"]==0 and b["old_target_modified"] is False
assert fs["build/head.stdout"].decode().strip()==commit and fs["build/tree.stdout"].decode().strip()==tree
assert all(fs["build/"+n+".stdout"]==b"" for n in ("parent_clean","initial_clean","final_clean"))
assert len(b["steps"])==18
for s in b["steps"]:
 assert s==read("build/"+s["step"]+".EXECUTION.json")
 assert s["exit_code"]==(1 if s["step"].startswith("no_args_refusal_") else 0)
expected={
"hepta":("e910c0d3808b2906ddbe84bf45245446a6114b4217a0b76223ce3b6d6d4c5b8a",563534568),
"codex-hepta-agentd":("8f072d32810b6abc223312ac49be3d4a913549e5d41239d928b26f4b4ea5398f",494236936),
"hepta-agent-launch":("04e9dd2a5030b849139ddf0064afcf6eabf17c91257ba46f108486c1a25905c6",48711088),
"hepta-infer-worker":("a0b79cedef58590c7543cd8d99624425496d8ce3fc108c7b20141691631d30d5",94825048),
"hepta-operator-self-imitation":("72c3e6defb576385fe71dd0e490eb17b9e2b68d20e87cdfc3d684a592f474351",110247704)}
assert set(b["binaries"])==set(expected)
for n,(sha,size) in expected.items():
 assert b["binaries"][n]["sha256"]==sha and b["binaries"][n]["bytes"]==size and b["binaries"][n]["mode"]=="0o700"
recover=read("build/conditional-recovery.json")
assert recover["original_controller_status"]=="launch_unknown (retained, not relabelled failed)"
assert recover["original_job"]=="1a24cde49a2-e37d-14c7e" and recover["new_builds_permitted"]==1
assert recover["remote_job_directory_exists"] is False and recover["task_root_exists"] is False
assert recover["original_unit"]["MainPID"]=="0" and recover["original_unit"]["LoadState"]=="not-found"
refusals=[b"Error: agent id must be a canonical 36-byte UUID\n",b"Error: input ownership, permissions, type, or size is unsafe\n"]
for attempt in (1,2,3):
 prefix="lifecycle/attempt_%02d/"%attempt;r=read(prefix+"EXECUTION.json")
 assert r["commit"]==commit and r["tree"]==tree and r["automatic_retry"] is False
 assert r["actual_turns"]==r["teacher_generations"]==r["fits"]==0
 if attempt<3:
  assert r["status"]=="failed" and r["launcher_exit_code"]==1 and r["error"]
  assert fs[prefix+"LAUNCH.stderr"]==refusals[attempt-1] and fs[prefix+"LAUNCH.stdout"]==b""
 else:
  assert r["status"]=="actual_agentd_ready_and_owned_stop_passed" and r["launcher_exit_code"]==0 and r["error"] is None
  assert r["model_availability_claimed"] is False
  for name,v in r["receipts"].items():
   data=fs[prefix+"public_receipts/"+name]
   assert len(data)==v["bytes"] and hashlib.sha256(data).hexdigest()==v["sha256"] and json.loads(data)==v["value"]
  ready=r["receipts"]["launch-ready.json"]["value"];end=r["receipts"]["launch-exit.json"]["value"]
  assert ready["ready"] is True and ready["process_system_id"]>0 and ready["spawn_generation"]==1 and ready["registry_generation"]==2
  assert ready["agent_id"]=="d010411d-27e1-4414-bd20-6cf5f75ed144" and ready["agentd_binary_sha256"]==expected["codex-hepta-agentd"][0]
  assert ready["inference_authority_created"] is False and ready["learning_authority_created"] is False and ready["credentials_copied"] is False
  assert ready["provider_profile"]["model_identity_verified"] is False and fs[prefix+"LAUNCH.stderr"]==b""
  assert end["agent_id"]==ready["agent_id"] and end["run_succeeded"] is True and end["owned_child_stopped"] is True and end["automatic_turn_retry"] is False
  for n,sha in r["binary_sha256_after"].items():assert sha==expected[n][0]
install=read("lifecycle/attempt_03/INSTALL.json")
assert install["original_binaries_modified"] is False and install["source_commit"]==commit
assert set(install["files"])=={"codex-hepta-agentd","hepta-agent-launch"}
for n,row in install["files"].items():
 assert row["original_nlink"]==2 and row["installed_nlink"]==1 and row["sha256"]==expected[n][0] and row["bytes"]==expected[n][1]
pins={
"x230-common-a29-build-v2.py":"fcb1f8b2718e3cfa0517d2c44e473180d06570a9",
"x230-a29-conditional-build-recovery-01.py":"096aa8b7df24628ead7e734b3742f7db757a6689",
"x230-common-a29-zero-turn-launch.py":"e21b6127a2aaea45516ac9f30c0d0e5f38da8254",
"x230-common-a29-zero-turn-launch-v2.py":"83dde04c25870cecf9d62627ac1fee7aa5ac046b",
"x230-common-a29-zero-turn-launch-v3.py":"4d8ae2744409a4b2af307e2d0c4bed1f7aae3787",
"x230-a29-publication-packer-01.py":"c0b566d68728020f754da33478815565192ab87f"}
for n,sha in pins.items():assert git(fs["source/"+n])==sha
meta=json.loads(Path("research-notes/X230_LOCAL_OLLAMA_METADATA.json").read_text())
assert meta["status"]=="local_endpoint_unavailable" and meta["model_calls"]==meta["pulls"]==meta["server_mutations"]==0
assert len(meta["observations"])==1 and meta["observations"][0]["error_type"]=="URLError" and "Connection refused" in meta["observations"][0]["error"]
out={"schema":"hepta.x230.a29.root-stored-byte-audit.v1","status":"passed","archive_sha256":hashlib.sha256(raw).hexdigest(),"archive_git_blob_sha1":git(raw),"archive_members":81,"original_member_hash_size_checks":80,"pinned_runner_sources":6,"build_step_receipt_relationships":18,"binary_identity_receipts":5,"retained_preflight_refusals":2,"actual_agentd_ready_and_owned_stop":True,"single_link_independent_install_receipts":2,"actual_teacher_generations":0,"actual_fits":0,"local_ollama_default_endpoint":"observed connection refused; no generation or pull","limits":["stored-byte and relationship audit, not repeated native execution","binary payloads not exported","no real model availability, learning quality or integrated-head CI conclusion"]}
print(json.dumps(out,sort_keys=True,indent=2))
