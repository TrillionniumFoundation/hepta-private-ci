"""Accept one complete canonical audit delta, preserving current-source drift."""
import hashlib,json
from pathlib import Path
root=Path("/home/agent/ndu-r399-root-v14")
def sha(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
checks=[]
def need(v,label):
    if not v:raise AssertionError(label)
    checks.append(label)
raw=(root/"R399_HTTP_STREAM23_SOURCE.original.packet.json").read_bytes()
need(len(raw)==936344 and sha(raw)=="51a3aa8d7ee7baa9ac51356b5bbe002eb8289104f4f9bc0fb0ca791a1fa941af"
     and oid(raw)=="25b79f38b406da229b7ef2ae13b01b62773f5707","whole packet")
p=json.loads(raw);fs={f["name"]:f for f in p["files"]}
need(len(fs)==len(p["files"])==78,"78 unique members")
for n,f in fs.items():
 b=f["content"].encode();need(len(b)==f["bytes"] and sha(b)==f["sha256"],"complete member "+n)
j=lambda n:json.loads(fs[n]["content"])
manifest=j("CANONICAL_SOURCE_MANIFEST.json");ledger=j("FULL_READ_LEDGER.json")
delta=j("EXACT_ORDERED_DELTA.json");identities=j("CURRENT_F7_IDENTITY.json")
before_raw=(root/"R399_MCP_AUDIT20_REMAINING.after.json").read_bytes()
after_raw=(root/"R399_HTTP_STREAM23_REMAINING_AFTER.original.json").read_bytes()
before=json.loads(before_raw);after=json.loads(after_raw)
need(len(before)==1769 and len(before_raw)==delta["parent"]["bytes"] and sha(before_raw)==delta["parent"]["sha256"]
     and oid(before_raw)==delta["parent"]["blob"],"exact canonical parent")
need(len(after)==1746 and len(after_raw)==delta["after"]["bytes"] and sha(after_raw)==delta["after"]["sha256"]
     and oid(after_raw)==delta["after"]["git_blob"],"exact canonical child")
m={r["path"]:r for r in manifest};lm={r["path"]:r for r in ledger};im={r["path"]:r for r in identities}
br={r["path"]:r["response"] for r in j("BASELINE_GIT_TOOL_RESPONSES.json")}
cr={r["path"]:r["response"] for r in j("CURRENT_GIT_TOOL_RESPONSES.json")}
need(len(m)==len(manifest)==23 and set(m)==set(lm)==set(im)==set(br)==set(cr),"exact 23 source population")
need(delta["baseline"]==p["baseline"]=="85f378d4738b655294ff3b31647a2817ba87232c","fixed canonical baseline")
need(p["current_identity_ref"]=="f7c5e634e53093a3ef98ea9855291c8f8da553fa","current explicit source")
need(len(delta["removed"])==23,"23 exact removals")
for r in delta["removed"]:
 row={k:v for k,v in r.items() if k!="index"}
 need(before[r["index"]]==row==m[row["path"]],"all removed row fields "+row["path"])
need(after==[r for r in before if r["path"] not in m],"all retained fields and order")
lines=bytes_total=ranges=same=different=0
for n,row in m.items():
 content=fs["originals/"+n]["content"];b=content.encode()
 need(len(b)==row["size"] and oid(b)==row["sha"],"canonical source "+n)
 need(not br[n].get("isError") and br[n]["structuredContent"]["content"]==content,"original full response "+n)
 need(bool(fs["notes/"+n+".md"]["content"].strip()),"complete semantic notes "+n)
 entry=lm[n];total=len(content.splitlines())
 need(entry["blob"]==row["sha"] and entry["bytes"]==len(b) and entry["sha256"]==sha(b)
      and entry["total_lines"]==total and entry["whole_file_read"] is True,"full-read ledger "+n)
 cursor=1
 for lo,hi in entry["ranges"]:
  need(lo==cursor and hi>=lo,"continuous read range "+n)
  cursor=hi+1;ranges+=1
 need(cursor==total+1,"complete EOF "+n)
 ident=im[n];current=content if ident["same"] else fs["current/"+n]["content"]
 cb=current.encode();response=cr[n]
 need(not response.get("isError") and response["structuredContent"]["content"]==current
      and response["structuredContent"]["sha"]==oid(cb)
      and response["structuredContent"]["encoding"]=="utf-8","current whole response "+n)
 need(ident["baseline_blob"]==row["sha"] and ident["baseline_size"]==len(b)
      and ident["current_blob"]==oid(cb) and ident["bytes"]==len(cb) and ident["sha256"]==sha(cb)
      and ident["same"]==(current==content),"explicit current drift "+n)
 if ident["same"]:same+=1
 else:
  need(n.startswith("codex-rs/utils/stream-parser/") and bool(fs["current_diff/"+n+".patch"]["content"]),
       "retained full current difference "+n);different+=1
 lines+=total;bytes_total+=len(b)
need((lines,bytes_total,ranges,same,different)==(6281,218281,25,15,8),"complete source totals")
report={"schema":"hepta.repository-audit.http-stream23.root-acceptance.v1","status":"ACCEPTED",
"fixed_baseline":p["baseline"],"current_source_join":p["current_identity_ref"],
"source_packet":"25b79f38b406da229b7ef2ae13b01b62773f5707","packet_members":78,
"saved_byte_and_metadata_checks":len(checks),"new_complete_source_files":23,"source_bytes":bytes_total,
"source_lines":lines,"continuous_eof_ranges":ranges,"current_equal_files":same,"current_changed_files":different,
"accepted_before":2129,"accepted_after":2152,"total_fixed_inventory":3898,
"remaining_before":1769,"remaining_after":1746,"remaining_after_blob":delta["after"]["git_blob"],
"all_remaining_order_and_fields_preserved":True,"duplicate_or_support_credit":0,"new_rust_or_model_calls":0,
"current_hia_scope":"Eight stream-parser files have HIA dispatch changes. Complete current source/diffs are retained; their new native modules are not counted as fully audited by this old canonical delta.",
"scope":"Delegated full semantic reads and root complete notes/findings review, with independent whole-original source and exact inventory verification. Fixed inventory only; no latest-main completion claim.",
"checks":checks}
with (root/"R399_HTTP_STREAM23_ROOT_ACCEPTANCE.json").open("x") as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({k:v for k,v in report.items() if k!="checks"},ensure_ascii=False))
