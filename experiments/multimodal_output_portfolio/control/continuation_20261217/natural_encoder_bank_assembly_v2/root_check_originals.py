"""ROOT pure-data check of P input adapter originals; no candidate import."""
import hashlib,json
from pathlib import Path
root=Path("/tmp/hepta-ndu-root-20261218-recovered")
p=json.loads((root/"P_v2_originals.json").read_text()); checks=[]
def need(name,ok):
    checks.append({"check":name,"passed":bool(ok)})
    if not ok: raise ValueError(name)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
for r in p["files"]:
    observed=ident(r["content"].encode())
    for k in ("bytes","sha256","git_blob"): need(r["path"]+" "+k,observed[k]==r[k])
files={r["path"]:r["content"] for r in p["files"]}
d=json.loads(files["EXACT_INPUT_DELTA.json"])
need("old full source Git",ident(p["old_source"].encode())["git_blob"]==d["baseline_prepare_git"])
need("old full manifest Git",ident(p["old_manifest"].encode())["git_blob"]==d["baseline_manifest_git"])
text=p["old_source"]; positions=[]
for i,r in enumerate(d["replacements"]):
    need("unique replacement "+str(i),text.count(r["before"])==1)
    pos=text.index(r["before"]); positions.append(pos)
    text=text[:pos]+r["after"]+text[pos+len(r["before"]):]
need("unique insertion",text.count(d["insert_before"])==1)
text=text.replace(d["insert_before"],d["inserted_function"]+d["insert_before"],1)
need("full forward equality",text==files["prepare_epic16.py"])
text=text.replace(d["inserted_function"],"",1)
for i in reversed(range(len(d["replacements"]))):
    r,pos=d["replacements"][i],positions[i]
    need("exact reverse "+str(i),text[pos:pos+len(r["after"])]==r["after"])
    text=text[:pos]+r["before"]+text[pos+len(r["after"]):]
need("full reverse equality",text==p["old_source"])
new=json.loads(files["SOURCE_MANIFEST.json"]); old=json.loads(p["old_manifest"])
need("exact five scientific source names",len(new["sources"])==5 and set(new["sources"])==set(old["sources"]))
for name,pin in new["sources"].items():
    need("source closure "+name,all(ident(files[name].encode())[k]==pin[k] for k in ("bytes","sha256","git_blob")))
    if name!="prepare_epic16.py": need("old scientific bytes "+name,pin==old["sources"][name])
plan=json.loads(files["RUN_PLAN_CANDIDATE.json"])
need("plan source closure binding",plan["source_manifest_sha256"]==ident(files["SOURCE_MANIFEST.json"].encode())["sha256"])
need("not an actual dispatch",plan["ready_for_launch"] is False and plan["not_an_h_process_start_request"] is True)
need("original caps",plan["phase_P"]["raw_output_limit_bytes"]==4194304 and plan["phase_E"]["raw_output_limit_bytes"]==8388608)
need("64 unchanged forwards",plan["phase_E"]["actual_top_model_calls"]==64)
result={"schema":"hepta.root.natural-bank-assembly-v2-originals.v1","passed":True,"checks_count":len(checks),
        "checks":checks,"candidate_AST_import_execution":False,"actual_bank_or_model_forward":False}
(root/"P_V2_ROOT_CHECK.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checks"}))
