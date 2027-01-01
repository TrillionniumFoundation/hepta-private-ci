import hashlib,json
from pathlib import Path
p=Path("/home/agent/ndu-r399-recovery/native_archive_r386_recovery_v1")
a=(p/"ENV_V2_SAVED_VERIFIER_ACTUAL.complete.json").read_bytes()
def pin(b): return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
checks=[]
def need(v,k):
 checks.append(dict(label=k,passed=bool(v)))
 if not v: raise AssertionError(k)
def payload(b):
 x=json.loads(b);need(not x.get("isError",False) and len(x["content"])==1,"single MCP payload")
 return json.loads(x["content"][0]["text"])
need(pin(a)==dict(bytes=1498752,sha256="d0117b36060c2e688d5d6a37ecb3cf5e66c91d7922dfdf0b3825e25fcd9ef299"),"whole Git actual")
m={}
for f in json.loads(a)["files"]:
 b=f["content"].encode();need(f["name"] not in m and pin(b)=={k:f[k] for k in ("bytes","sha256")},"member "+f["name"]);m[f["name"]]=b
need(len(m)==12,"12 members")
h=json.loads(m["H_REQUEST.VERIFY.original.json"])
need(pin(m["H_REQUEST.VERIFY.original.json"])==dict(bytes=369470,sha256="35715612b7df03ace8b5d6e6738c067364c75a791b48c049c628672c15b98a97"),"reviewed request")
need(pin(m["ROOT_ADMISSION.original.json"])==dict(bytes=5555,sha256="d2d01da25cd70d32648d49a428ae305f18905a877ac87f6b344fb44d57c4b08b"),"root admission")
s,t,r=[payload(m[n]) for n in ("START.original.json","STATUS.original.json","READ.original.json")]
need(s["job"]["id"]==t["job_id"]==r["job_id"]=="1a2d312a41e-5600-2268" and s["reused"] is False,"unique original job")
need(s["job"]["request_digest"]=="32adf6d8262d52aad1bbb5ced16530487c30f9d7a7b514cb881b2c8a6d9dbbe6","request digest")
for k in ("host","executable","cwd","args","idempotency_key"):need(s["job"][k]==h[k],"executed "+k)
need(t["state"]=="succeeded" and t["exit_code"]==0 and t["output_complete"] and t["output_durable"] and t["terminal_publication_confirmed"],"durable H0")
for k,b in (("stdout",m["STDOUT.original.json"]),("stderr",b"")):
 q=r[k];need(q["offset"]==0 and q["next_offset"]==q["size"]==len(b) and q["eof"] and bytes.fromhex(q["bytes_hex"])==q["text"].encode()==b,"complete "+k)
v=json.loads(m["STDOUT.original.json"]);e=json.loads(h["stdin"])
need(e["owner"].encode()==m["VERIFY_SAVED_ENV.py"] and e["config_text"].encode()==m["CONFIG.VERIFY.json"],"executed source/config")
need(v["source_pin"]==pin(m["VERIFY_SAVED_ENV.py"]) and v["config_pin"]==pin(m["CONFIG.VERIFY.json"]),"reported source/config")
need(v["passed"] is True and v["primary_error"] is None and not v["secondary_errors"] and v["checks"]==706 and v["read_bytes"]==8078959,"complete706 verifier")
d=p/"env_original_recovered";b=(d/"RESULT.json").read_bytes();o=json.loads(b)
need(pin(b)==v["result_pin"] and o["tool_samples"]==v["tool_samples"] and len(v["tool_samples"])==14,"all14 original exact integer samples")
need(o["normal_environment"]==v["normal_environment"],"normal environment")
need(len(o["checks"])==v["inner_check_count"]==4857 and all(x["passed"] for x in o["checks"]) and v["final_check_count"]==5478,"inner/final count distinction")
for f in v["members"]:need(pin((d/f["path"]).read_bytes())=={k:f[k] for k in ("bytes","sha256")},"original archive "+f["path"])
i=payload(m["RESULT_INFO.recovery.original.json"]);dev,ino,size,mt,ct=map(int,i["version"].split(":"))
need(v["result_metadata"]==[dev,ino,32768|i["mode"],i["metadata"]["uid"],i["metadata"]["gid"],i["metadata"]["link_count"],size,mt,ct],"exact original nine metadata fields")
for k in ("candidate_calls","candidate_imports","subprocesses","source_writes"):need(v[k]==0,"zero "+k)
for k in ("native_science_started","rust_gates_run_here","current_live_toolchain_whole_rehash"):need(v[k] is False,"scope "+k)
out=dict(schema="hepta.r399.env-root-original-receipt-join.v1",status="PASS",packet_pin=pin(a),report_pin=pin(m["STDOUT.original.json"]),checks=checks,check_count=len(checks),scope="Saved original source, H, complete streams, reports and archive bytes only; no remote replay or current toolchain rehash.")
print(json.dumps(out,separators=(",",":"),sort_keys=True))
