"""Independent byte-only source validation; no target import, AST or numerical call."""
import base64,difflib,hashlib,io,json,os,stat,zipfile
from pathlib import Path
ROOT=Path("/workspace/scratch/bd719729a748/hcsn_kkt_consumer_independent_review_v1")
obj=json.loads((ROOT/"SOURCE_BYTES_FOR_REVIEW.json").read_text(encoding="utf-8"))
def need(x,m):
    if not x:raise RuntimeError(m)
def desc(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
files={};rows=[]
for rec in obj["records"]:
    p=rec["path"];b=rec["text"].encode("utf-8")
    need(p not in files,"duplicate path")
    got=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
    need(got==rec["git_blob_sha"] and len(b)==rec["git_bytes"],"Git bytes "+p)
    files[p]=b;rows.append(dict(path=p,git_blob=got,**desc(b)))
need(len(files)==42,"42 leaves")
manifest=json.loads(files["MANIFEST.json"])
need({d["path"] for d in manifest["files"]}==set(files)-{"MANIFEST.json"},"manifest exact41")
by={d["path"]:d for d in rows}
for d in manifest["files"]:need(d==by[d["path"]],"manifest row "+d["path"])
freeze=json.loads(files["SOURCE_FREEZE.json"])
need(desc(files["SOURCE_FREEZE.json"])=={"bytes":2838,"sha256":"cc06f1cb282a53c1902dfead5910e68bbc999da1c6567b94f2970f30d330edce"},"freeze")
for d in freeze["files"]:need(desc(files[d["path"]])=={k:d[k] for k in ("bytes","sha256")},"freeze member")
need(len(freeze["files"])==15 and len({d["path"] for d in freeze["files"]})==15,"freeze15")
need(freeze["source_only"] is True and freeze["scientific_execution_admitted"] is False,"source-only")
zraw=base64.b64decode(files["delivery/SOURCE_PACKAGE.zip.base64"].strip(),validate=True)
zi=json.loads(files["delivery/SOURCE_PACKAGE_IDENTITY.json"])
need(desc(zraw)=={k:zi[k] for k in ("bytes","sha256")},"ZIP byte pin")
ziprows=[]
with zipfile.ZipFile(io.BytesIO(zraw)) as z:
    need(len(z.infolist())==zi["members"]==16 and len(set(z.namelist()))==16,"zip count")
    need(set(z.namelist())=={d["path"] for d in freeze["files"]}|{"SOURCE_FREEZE.json"},"zip exact closure")
    need(z.testzip() is None,"source ZIP CRC")
    for i in z.infolist():
        b=z.read(i)
        need(i.create_system==3 and stat.S_ISREG(i.external_attr>>16) and (i.external_attr>>16)&0o777==0o600,"regular0600")
        need(not i.flag_bits&1 and b==files[i.filename],"source ZIP original bytes")
        ziprows.append(dict(path=i.filename,mode=oct(i.external_attr>>16),flag_bits=i.flag_bits,**desc(b)))
stdin=json.loads(files["templates/STAGING_STDIN.template.json"])
need(base64.b64decode(stdin["source_zip_base64"],validate=True)==zraw,"stdin exactZIP")
need(stdin["source_zip"]==desc(zraw),"stdinZIPdescriptor")
def function_text(raw,name):
    s=raw.decode();a=s.index("\ndef "+name+"(")+1
    ends=[s.find(v,a+1) for v in ("\ndef ","\nclass ")]
    ends=[x for x in ends if x>=0];end=min(ends) if ends else len(s)
    return s[a:end].rstrip("\n").encode()
metric=[]
for name in ("add","score_once","score_value","summaries","contrast"):
    old=function_text(files["reference/original_field_consumer.py.txt"],name)
    new=function_text(files["source/metric_helpers.py"],name)
    need(old==new,"metric function "+name)
    metric.append(dict(name=name,exact_text_equal=True,**desc(new)))
contract=obj["official_contract"]["text"].encode()
need(hashlib.sha1(b"blob "+str(len(contract)).encode()+b"\0"+contract).hexdigest()==obj["official_contract"]["git_blob_sha"],"official score source blob")
score=function_text(contract,"score");newscore=function_text(files["source/original_score.py"],"score")
need(score==newscore,"original score exactfunction")
protocol=json.loads(files["PROTOCOL.json"])
cfg=json.loads(files["templates/EXECUTION_CONFIG.template.json"])
need(cfg["resources"]==protocol["resources"],"config resource parity")
fr=json.loads(files["templates/FINAL_SOURCE_REVIEW.template.json"])
ir=json.loads(files["templates/INDEPENDENT_SOURCE_REVIEW.template.json"])
need(fr["scientific_execution_admitted"] is False and fr["source_review_pass"] is False and ir["scientific_execution_admitted"] is False and ir["review_pass"] is False,"unissued templates")
control_diffs={}
for now,old in (("source/run_owner.py","reference/original_run_owner.py.txt"),("source/once_common.py","reference/original_once_common.py.txt"),("source/runtime_probe.py","reference/original_runtime_probe.py.txt")):
    delta="".join(difflib.unified_diff(files[old].decode().splitlines(keepends=True),files[now].decode().splitlines(keepends=True),fromfile=old,tofile=now))
    control_diffs[now]={"old":desc(files[old]),"new":desc(files[now]),"diff":delta}
out={"schema":"hepta.hcsn-kkt-consumer.independent-byte-validation.v1","status":"PASS","repository":obj["repository"],"source_tree":obj["source_tree"],
     "source_files":rows,"source_file_count":42,"source_total_bytes":sum(len(b) for b in files.values()),
     "manifest_rows_checked":41,"freeze":desc(files["SOURCE_FREEZE.json"]),"frozen_members":freeze["files"],"frozen_members_count":15,"frozen_total_bytes":sum(d["bytes"] for d in freeze["files"]),
     "source_zip":dict(**desc(zraw),members=ziprows),"staging_stdin_exact_source_zip":True,
     "metric_functions":metric,"original_score_function":dict(exact_text_equal=True,**desc(score)),
     "official_original_contract":dict(git_blob=obj["official_contract"]["git_blob_sha"],**desc(contract)),
     "protocol_config_resources_equal":True,"templates_actual_admission_false":True,
     "review_target_imports":0,"review_target_AST_or_compile":0,"review_numeric_data_or_labels_decoded":0,
     "review_score_calls":0,"review_model_calls":0,"review_H_process_calls":0,"review_git_ref_mutations":0,
     "metadata_scope":"Hashes, source text comparison and source-only ZIP CRC/decode. No supplied task function is imported or executed."}
raw=(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
p=ROOT/"STATIC_BYTE_VALIDATION.json"
with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
draw=(json.dumps(control_diffs,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
with (ROOT/"CONTROL_SOURCE_DIFFS.json").open("xb") as f:f.write(draw);f.flush();os.fsync(f.fileno())
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({"status":"PASS","files":42,"freeze_members":15,"source_zip_members":16,"validation":desc(raw),"control_diffs":desc(draw),"target_calls":0},sort_keys=True))

