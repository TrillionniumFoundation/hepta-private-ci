"""Bounded saved-byte archive and public projection; no numerical recomputation."""
import time
ENTRY=time.monotonic()
import resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(25)
import hashlib,json,os,re,stat,sys,zipfile
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-whole-interval-bd719729-20261231-v1")
OUT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-whole-archive-bd719729-20261231-v2")
INPUTS={"panel":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/inputs/EPISODES.jsonl.gz","bytes":1366475,"sha256":"0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44"},"head_log":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/actual_once/HEAD_READOUTS.jsonl","bytes":4059643,"sha256":"1336d7f19ae9b84417bdf4a6f5949d05a3b3a132a07349488fedbfdc73c92e53"},"endpoint_result":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/actual_once/RESULT.json","bytes":103830,"sha256":"7bc46d74d3438003ecc691a55f93b20e85ecd738b92dc7516827b6ffb0d55348"},"endpoint_outer":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/external_once/EXTERNAL_TERMINAL.json","bytes":4688,"sha256":"b6952abdd1dd8b0e40610d3b9fdb36b5785af9ec0835c973015458367f24d1b6"},"ray_result":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/evidence/RAY_RESULT.json","bytes":12439,"sha256":"fe5070f1cb23077faf49285458a99192ce73226eb62356e2c535e52235943bdb"},"original_numeric_report":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/evidence/ORIGINAL_NUMERIC_REPORT.json","bytes":9267,"sha256":"8b66ddbb6467619ea9654f552173469a5a97785b4848cb7352262325a307bb60"},"endpoint_original_freeze":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/SOURCE_FREEZE.json","bytes":17121,"sha256":"6188bbbfd822db458740f408d10d62d4af033b7ce80b3b025e227810196ae437"},"endpoint_worker":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/evaluate_endpoints_once.py","bytes":36669,"sha256":"4378b5ddfc410cb7ced218db4b0fe00c4772165fcb20af11ed958c933dbff1e7"},"endpoint_legacy_functions":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/legacy_functions.py","bytes":5290,"sha256":"8f09da63a41c5d322093955a56677fdd688fc3ca1ddb3a3485f87a90eaf06a00"},"endpoint_original_source_review":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/INDEPENDENT_SOURCE_REVIEW.json","bytes":19087,"sha256":"02ca85838152e77c210b5588cf46a7b71a015f716d0d95b98eec850fb7810565"},"endpoint_root_admission":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/ROOT_ADMISSION.json","bytes":2569,"sha256":"331288ce382703ef98cfeb93d9936cb4f8b40b0dcc5cf4fedb3f2a26ba35c75a"},"ray_actual_review":{"path":"/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1/evidence/RAY_ACTUAL_INDEPENDENT_REVIEW.json","bytes":9435,"sha256":"a431483edfcd4c3c66f9c890d2a46bc99285d0d27895aa2df07c85ac8f67b129"}}
os.umask(0o077)
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return (json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
def read(p,cap=12<<20):
    p=Path(p);need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"REGULAR_RESOLVED_INPUT")
    a=p.stat();need(stat.S_ISREG(a.st_mode) and a.st_size<=cap,"INPUT_SIZE")
    b=p.read_bytes();z=p.stat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"INPUT_CHANGED")
    return b
def descriptor(b):return {"bytes":len(b),"sha256":sha(b)}
def durable(p,b):
    p.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    need(read(p,32<<20)==b,"OUTPUT_READBACK")
def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def pin(p,d):
    b=read(p);need(descriptor(b)=={"bytes":d["bytes"],"sha256":d["sha256"]},"ORIGINAL_PIN")
    return b
need(not OUT.exists(),"UNIQUE_ARCHIVE_IDENTITY")
OUT.mkdir(mode=0o700)
original={}
paths=sorted(ROOT.rglob("*"))
need(len(paths)<=128,"BOUND_ROOT_INVENTORY")
for p in paths:
    need(not p.is_symlink(),"NO_ROOT_SYMLINK")
    if p.is_file():
        rel=p.relative_to(ROOT).as_posix()
        need(not any(x in rel for x in ("..","__pycache__")),"SAFE_ROOT_MEMBER")
        original["whole_run/"+rel]=read(p)
need(len(original)>=14,"FULL_ROOT_SNAPSHOT")
for role,d in INPUTS.items():
    ext="".join(Path(d["path"]).suffixes)
    original["frozen_saved/"+role+ext]=pin(d["path"],d)
freeze=original["whole_run/SOURCE_FREEZE.json"]
need(sha(freeze)=="25e019da2e78c4bdc94c974b81429cefd3cc381f145224bbaf4d79e9d2e2a73d","ORIGINAL_FREEZE")
for item in json.loads(freeze)["files"]:
    d=item["descriptor"]
    pin(d["path"],d)
critical={
 "whole_run/actual_once/RESULT.json":(4566,"df8d345d9f597cf0171547307a265df984665b147c68a19fd7e235f01bbab3a6"),
 "whole_run/actual_once/ROW_CERTIFICATES.jsonl":(6035327,"c0db3a0d44c53486816a385469a715e498e8784628ae427273a96beb31cff02a"),
 "whole_run/ROOT_TOOL_OBSERVATIONS.private.json":(5639,"033490166d5a4c0078d323400ef8b15fd949ec984313b3116d2df2eb1642c6c1"),
 "whole_run/INDEPENDENT_SOURCE_REVIEW.json":(10891,"885f9aeedcc5028c8d844882492fe3cb475e110d53f1d59f4143209e82e5f273")}
for name,(size,digest) in critical.items():
    need(len(original[name])==size and sha(original[name])==digest,"CRITICAL_SAVED_BYTES")
need(sum(map(len,original.values()))<24<<20,"TOTAL_INPUT_BUDGET")
# Only JSON provenance is decoded. Scientific rows, tensor payloads, gzip panel
# and worker source are treated as opaque bytes. No certificate arithmetic.
documents={}
for name,b in original.items():
    if name.endswith(".json"):
        documents[name]=json.loads(b)
secrets=set()
key_rx=re.compile(r"(?:launch_nonce|access_token|refresh_token|authorization|password|credential|capability_token|api_key|private_key)",re.I)
def collect(v,depth=0):
    need(depth<=32,"JSON_PROVENANCE_RECURSION_BOUND")
    if isinstance(v,dict):
        for k,x in v.items():
            if key_rx.search(str(k)) and isinstance(x,str) and x and not x.startswith(("REDACTED","OMITTED")):
                secrets.add(x)
            collect(x,depth+1)
    elif isinstance(v,list):
        for x in v:collect(x,depth+1)
    elif isinstance(v,str) and v.lstrip().startswith(("{","[")):
        try: nested=json.loads(v)
        except (ValueError,TypeError): return
        collect(nested,depth+1)
for doc in documents.values():collect(doc)
need(len(secrets)>=1 and all(len(x)>=8 for x in secrets),"NESTED_ORIGINAL_CAPABILITIES_FOUND")
git_rx=re.compile(r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])")
projection_rows=[]
public={}
def project_json(v,trail=()):
    if isinstance(v,dict):return {k:project_json(x,trail+(str(k),)) for k,x in v.items()}
    if isinstance(v,list):return [project_json(x,trail+(str(i),)) for i,x in enumerate(v)]
    if not isinstance(v,str):return v
    s=v
    for secret in secrets:s=s.replace(secret,"REDACTED_CAPABILITY_VALUE")
    # JSON provenance Git object locators are excluded pending per-object
    # disclosure review; 64-hex scientific content digests are untouched.
    s=git_rx.sub("OMITTED_UNREVIEWED_GIT_OBJECT_LOCATOR",s)
    s=re.sub(r"(https://(?:api\.)?github\.com/[^\s\"'<>]*/(?:git/blobs|git/trees|blob|tree|commit)/)[0-9a-f]{40}",r"\1OMITTED_UNREVIEWED_GIT_OBJECT_LOCATOR",s)
    return s
for name,b in sorted(original.items()):
    outname=name.replace(".private.json",".public_projection.json")
    projected=b
    reasons=[]
    if name in documents:
        doc=documents[name];new=project_json(doc)
        if new!=doc:
            need(isinstance(new,dict),"PROJECTED_ROOT_OBJECT")
            new["_public_projection"]={
              "original_bytes":len(b),"original_sha256":sha(b),
              "not_original_bytes":True,
              "omissions":["capability credential values where present","unreviewed retrievable Git object locators in JSON provenance where present"],
              "scientific_source_or_row_reexecution":False}
            projected=canon(new);reasons.append("JSON_PUBLIC_PROJECTION")
    else:
        for secret in secrets:need(secret.encode() not in b,"SECRET_IN_NON_JSON_REQUIRES_SEPARATE_REVIEW")
    for secret in secrets:need(secret.encode() not in projected,"PUBLIC_SECRET_SCAN")
    if name.endswith((".py",".jsonl",".gz")):
        need(projected==b,"SCIENTIFIC_SOURCE_OR_DATA_MUST_REMAIN_ORIGINAL")
    public[outname]=projected
    projection_rows.append({"original_member":name,"public_member":outname,
      "original":descriptor(b),"public":descriptor(projected),
      "original_bytes_retained":projected==b,"projection_reasons":reasons})
original_manifest={"schema":"hepta.whole-ray.original-archive.v1",
 "operation":"COPY_ALREADY_SAVED_BYTES_ONLY","files":[{"path":n,**descriptor(b)} for n,b in sorted(original.items())],
 "numeric_row_decodes":0,"certificate_arithmetic_calls":0,"worker_imports":0,
 "model_head_score_reference_native_calls":0,"source_freeze_sha256":sha(freeze)}
original["ORIGINAL_MEMBER_MANIFEST.json"]=canon(original_manifest)
projection_manifest={"schema":"hepta.whole-ray.public-projection-manifest.v1",
 "original_member_count":len(projection_rows),"files":projection_rows,
 "sensitive_value_count":len(secrets),
 "original_private_artifact_not_published":True,
 "projections_not_executable_input_qualification":True,
 "scientific_inputs_and_row_certificates_opaque_original_bytes":True,
 "all_new_scientific_calls":0}
public["PUBLIC_PROJECTION_MANIFEST.json"]=canon(projection_manifest)
public["README_PUBLIC_PROJECTION.md"]=(
 "# Whole-ray saved result archive\n\n"
 "This package copies the completed whole-ray saved analysis. The 3072 row certificates "
 "and 6144 endpoint margins were generated by the original run; this archive performs "
 "no numerical recomputation and imports no scientific worker. All source and row "
 "payload bytes remain original. See the per-file manifest for any JSON projection.\n\n"
 "Capability values and unreviewed Git object locators in JSON provenance are omitted. "
 "The original private bytes are retained separately on the original operator host. "
 "A projected review or receipt is not the original executable admission. Original "
 "SHA256 identities remain explicit; old failed resource contracts and 10/12 quality "
 "gates are not changed. Public publication does not grant production adoption.\n").encode()
def make_zip(path,items):
    with path.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,b in sorted(items.items()):
                need(not name.startswith("/") and ".." not in Path(name).parts,"SAFE_ZIP_MEMBER")
                info=zipfile.ZipInfo(name,(2026,12,31,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
                info.external_attr=0o600<<16;z.writestr(info,b)
        f.flush();os.fsync(f.fileno())
    raw=read(path,32<<20)
    with zipfile.ZipFile(path) as z:
        need(z.namelist()==sorted(items) and z.testzip() is None,"ZIP_MEMBERS_CRC")
        for name,b in items.items():need(z.read(name)==b,"ZIP_ORIGINAL_READBACK")
    return descriptor(raw)
privatezip=OUT/"WHOLE_RAY_COMPLETE.private.zip"
publiczip=OUT/"WHOLE_RAY_COMPLETE.public.zip"
priv=make_zip(privatezip,original);pub=make_zip(publiczip,public)
for name,b in public.items():
    if not name.endswith((".jsonl",".gz")):durable(OUT/"public_files"/name,b)
durable(OUT/"ORIGINAL_MEMBER_MANIFEST.json",canon(original_manifest))
durable(OUT/"PUBLIC_PROJECTION_MANIFEST.json",canon(projection_manifest))
need(not any(n in sys.modules for n in ("numpy","scipy","torch","ctypes","fractions","random","secrets")),"METADATA_ONLY_IMPORTS")
receipt={"schema":"hepta.whole-ray.archive-receipt.v1","status":"completed_saved_byte_archival",
 "source_root":str(ROOT),"archive_root":str(OUT),"private_archive":{**priv,"path":str(privatezip),"members":len(original)},
 "public_archive":{**pub,"path":str(publiczip),"members":len(public)},
 "private_original_members":len(original_manifest["files"]),"public_projected_files":sum(not r["original_bytes_retained"] for r in projection_rows),
 "public_original_files":sum(r["original_bytes_retained"] for r in projection_rows),
 "secret_value_count":len(secrets),"prior_projection_v1_status":"WITHHELD_NOT_PUBLISHED_NESTED_JSON_SCAN_INCOMPLETE","all_scientific_calls":0,"numeric_row_decodes":0,"source_imports":0,
 "elapsed_before_final_receipt_fsync_seconds":time.monotonic()-ENTRY}
durable(OUT/"ARCHIVE_RECEIPT.json",canon(receipt));fsync_dir(OUT)
need(time.monotonic()-ENTRY<25,"WHOLE_ARCHIVE_DEADLINE")
print(json.dumps(receipt,sort_keys=True),flush=True)
