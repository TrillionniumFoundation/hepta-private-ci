import pathlib,json,hashlib,re
root=pathlib.Path("/dev/shm/hepta-ndu-runtime-publication/environment_v6_actual_1a28a2e1f85")
src=pathlib.Path("/dev/shm/hepta-ndu-runtime-publication/desktop_encoder_cpu_v6")
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
packraw=(root/"ACTUAL_RECEPTION_DELIVERY.json").read_bytes()
assert git(packraw)=="69bf5e5ee7a59b8c8d3db7e6f2f6d5196ea07570"
p=json.loads(packraw)
for row in p["files"]:
 b=(root/row["name"]).read_bytes()
 assert len(b)==row["bytes"] and sha(b)==row["sha256"] and git(b)==row["git"]
stdout=bytearray();offset=0
for name in ["raw_h/read_000.original.json","raw_h/read_001.original.json"]:
 r=json.loads((root/name).read_bytes());assert r["job_id"]==p["job_id"]
 s=r["stdout"];b=bytes.fromhex(s["bytes_hex"])
 assert b==s["text"].encode() and s["offset"]==offset and s["next_offset"]==offset+len(b)
 stdout.extend(b);offset=s["next_offset"]
 assert r["stderr"]["text"]=="" and r["stderr"]["bytes_hex"]=="" and r["stderr"]["eof"]
assert s["eof"] and len(stdout)==18866
assert stdout==(root/"originals/environment_receipt.json").read_bytes()
state=json.loads((root/"raw_h/status_002.original.json").read_bytes())
assert state["job_id"]==p["job_id"] and state["state"]=="succeeded" and state["exit_code"]==0
assert state["output_complete"] and state["output_durable"] and state["terminal_publication_confirmed"] and not state["timed_out"]
assert state["log_bytes"]=={"stderr":{"seen":0,"stored":0},"stdout":{"seen":18866,"stored":18866}}
core=json.loads((root/"raw_h/core_files.original.json").read_bytes())
assert len(core["files"])==5 and core["truncated"] is False
for f in core["files"]:
 b=f["text"].encode();name=pathlib.Path(f["path"]).name
 assert len(b)==f["size"] and sha(b)==f["sha256"] and f["eof"]
 assert b==(root/"originals"/name).read_bytes()
receipt=json.loads(stdout);runtime=json.loads((root/"originals/runtime_lock.json").read_bytes())
wheels=json.loads((root/"originals/verified_wheels.json").read_bytes())
lockraw=(src/"FROZEN_WHEEL_LOCK.json").read_bytes();assert git(lockraw)=="428f7aa039ed5ad9874e94c6322aece579628b19"
lock=json.loads(lockraw)
assert receipt["environment_prepared"] and not receipt["unsafe_child_group"]
assert len(receipt["commands"])==6 and all(r["returncode"]==0 and r["group_absent"] and not r["timeout"] for r in receipt["commands"])
expected={**lock["reused"],**{w["name"]:w["version"] for w in lock["wheels"]},"pip":"24.0"}
assert runtime["packages"]==expected and len(expected)==39
assert not runtime["model_imports"] and not receipt["model_loaded"] and not receipt["science_executed"]
assert len(wheels)==24
for w in lock["wheels"]:
 v=wheels[w["name"]]
 assert v=={k:w[k] for k in ["version","sha256","bytes","filename","metadata_sha256"]}
assert (root/"originals/05_pip_check.stdout").read_bytes()==b"No broken requirements found.\n"
reused=json.loads((root/"originals/reuse_summary.json").read_bytes())
assert reused==receipt["reused_dependencies"]
assert len(reused["distributions"])==14 and all(x["record"]==lock["reused_records"][x["name"]] for x in reused["distributions"])
parent=(src/"prepare_environment_parallel_v6.py").read_bytes()
assert git(parent)=="5f00bbb0fcc7a9ba9638b98dbac1acef79c2eb4a"
pinpart=parent.decode().split("TF_PINS = {",1)[1].split("}\nSTART",1)[0]
pins=dict(re.findall(r'"([^"]+)": "([0-9a-f]{40})"',pinpart))
assert len(pins)==10 and pins=={k:v["git"] for k,v in runtime["transformers_sources"].items()}
for name in ["runtime_lock.json","verified_wheels.json","05_pip_check.stdout","reuse_summary.json"]:
 b=(root/"originals"/name).read_bytes()
 assert receipt["evidence"][name]=={"bytes":len(b),"sha256":sha(b)}
out={"schema":"hepta.root.v6-actual-data-reception.v1","job_id":p["job_id"],"status":"PASS","raw_files_full_sha_verified":len(p["files"]),"stdout_bytes":len(stdout),"pages":2,"eof":True,"authoritative_state":"succeeded","runtime_packages":39,"wheel_summary_pins":24,"transformers_source_pins":10,"reused_record_pins":14,"full_environment_archive_received":False,"receiver_wheel_body_rehash":False,"candidate_reexecuted":False}
print(json.dumps(out,sort_keys=True))
