"""Byte/JSON-structure-only check of existing Core; no author or target engine."""
import base64,hashlib,json,os,shutil
from pathlib import Path
ROOT=Path("/workspace/scratch/bd719729a748/guard48_r2_derived_core_review_v1")
SOURCE=Path("/workspace/scratch/bd719729a748/guard48_finite_r2_source_v1/source_package")
def need(x,m):
    if not x:raise RuntimeError(m)
def desc(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def wire(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def create(name,b):
    with (ROOT/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
cap=json.loads((ROOT/"CORE_READBACK_CAPTURE.private.json").read_text())
parts=[];meta=[];offset=0;version=cap["chunks"][0]["version"]
for c in cap["chunks"]:
    b=base64.b64decode(c["data_base64"],validate=True)
    need(c["version"]==version and c["size"]==331253 and c["offset"]==offset and c["next_offset"]==offset+len(b),"fixed version and sequential extent")
    need(hashlib.sha256(b).hexdigest()==c["chunk_sha256"],"chunk SHA")
    need(c["eof"]==(offset+len(b)==331253),"EOF")
    meta.append({k:v for k,v in c.items() if k not in ("data_base64","path")})
    parts.append(b);offset+=len(b)
raw=b"".join(parts)
need(desc(raw)=={"bytes":331253,"sha256":"2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d"},"complete actual Core SHA")
need(raw.isascii(),"Core ASCII byte transport")
def unique(rows):
    out={}
    for k,v in rows:need(k not in out,"duplicate JSON key");out[k]=v
    return out
def jread(raw):return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
new=jread(raw);oldraw=(SOURCE/"upstream_guard48/original_ndu.core.json").read_bytes()
need(desc(oldraw)=={"bytes":292299,"sha256":"bf363eb7326bf4539264d692232a25ea76f539b378c01e14a0cf4adbf0850b49"},"old Core exact")
old=jread(oldraw)
need(new["schema"]=="hepta.hia.program.v9" and new["module"]=="protected_guard48_dyadic_u512_v1","schema/module")
need(set(new)=={"schema","module","functions"} and len(new["functions"])==19 and "exports" not in new,"19/no exports")
names=[x["name"] for x in new["functions"]]
need(len(set(names))==19,"unique function names")
for i in range(9):
    need(new["functions"][i]==old["functions"][i],"complete helper object equality")
    a=json.dumps(new["functions"][i],ensure_ascii=False,separators=(",",":")).encode()
    b=json.dumps(old["functions"][i],ensure_ascii=False,separators=(",",":")).encode()
    need(a==b,"ordered helper JSON byte representation")
def metadata_numbers(v):
    if type(v) is float:raise RuntimeError("noninteger Core metadata")
    if type(v) is int:need(abs(v)<=9007199254740991,"lossless JSON number")
    elif isinstance(v,list):
        for x in v:metadata_numbers(x)
    elif isinstance(v,dict):
        for x in v.values():metadata_numbers(x)
metadata_numbers(new)
fraw=(SOURCE/"SOURCE_FREEZE.json").read_bytes();freeze=jread(fraw)
need(desc(fraw)=={"bytes":6995,"sha256":"6d38c1d05b23bb529807554edba7c8c9d8cf8e236990e5e5b0fcf85098b8e7a5"},"new R2 freeze")
docs=cap["generation_documents"];gr=jread(docs["GENERATION_RESULT.json"]);ga=jread(docs["GENERATION_ADMISSION.json"]);sm=jread(docs["SOURCE_MATERIALIZATION.json"]);ext=jread(docs["EXTERNAL_OBSERVATION.public.json"])
need(desc(docs["GENERATION_RESULT.json"].encode())=={"bytes":1661,"sha256":"47f80198d265561580cc719bd6adbfeb49f2a420de87069487f8c765777dc0b8"},"generation saved result")
need(gr["source_freeze_sha256"]==sm["source_freeze_sha256"]==ga["source_freeze"]["sha256"]==desc(fraw)["sha256"],"all generation bindings")
need({k:gr["core"][k] for k in ("bytes","sha256")}==desc(raw),"result joins actual Core")
need(gr["author_attempts"]==gr["author_completed"]==1 and gr["function_count"]==19 and gr["source_postcheck"] is True,"generation record")
need(all(gr[k]==0 for k in ("SDK_calls","VM_calls","native_calls","fixture_reference_calls","target_Core_verifier_calls","target_compiler_calls")),"generation scope")
need(gr["admission"]["sha256"]==desc(docs["GENERATION_ADMISSION.json"].encode())["sha256"] and ga["scientific_execution_admitted"] is False,"admission join")
wanted=[dict(path=x["path"],bytes=x["bytes"],sha256=x["sha256"]) for x in freeze["files"]]
wanted.append(dict(path="SOURCE_FREEZE.json",**desc(fraw)))
need(sorted(sm["files"],key=lambda x:x["path"])==sorted(wanted,key=lambda x:x["path"]) and len(wanted)==39,"actual39 manifest joins frozen38 plus freeze")
need(ext["generation"]["exit_code"]==0 and ext["generation"]["output_complete"] is True and ext["generation"]["output_durable"] is True and ext["generation"]["terminal_publication_confirmed"] is True,"Root external public report")
helpers=[]
for i,fn in enumerate(new["functions"][:9]):
    helpers.append(dict(index=i,name=fn["name"],complete_function_object_equal=True,ordered_compact_JSON_identity=desc(json.dumps(fn,ensure_ascii=False,separators=(",",":")).encode())))
result={"schema":"hepta.guard48-finite.actual-core-structure-validation.v1","status":"PASS",
 "actual_core":dict(**desc(raw),git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()),
 "new_source_freeze":desc(fraw),"old_core":desc(oldraw),"schema_value":new["schema"],"module":new["module"],
 "function_count":19,"function_names":names,"old_helpers_first_nine_identity":True,"helper_identity":helpers,"public_exports_absent":True,
 "all_Core_JSON_numbers_are_lossless_integers":True,"same_expected_R1_complete_Core_bytes":True,
 "all_generation_bindings_match":True,"reported_source_materialization_rows_matched":39,
 "successful_read_chunks":meta,"failed_readonly_transport_responses_preserved":len(cap["previous_read_failures"]),
 "provider_success_source":"Root public observation from fixed Git tree; no independent process-status query by this reviewer",
 "review_author_calls":0,"review_target_Core_verifier_calls":0,"review_target_compiler_calls":0,"review_SDK_VM_native_calls":0,
 "review_fixture_or_reference_calls":0,"review_H_process_calls":0,"scientific_execution_admitted":False}
create("guard48.core.json",raw);create("REVIEWED_SOURCE_FREEZE.r2.original.json",fraw)
for n,t in docs.items():create(n,t.encode())
create("CORE_STRUCTURE_AND_HELPER_IDENTITY.json",wire(result))
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps(result,ensure_ascii=False,sort_keys=True))
