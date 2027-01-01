"""Bounded saved-file archive and public privacy projection; never import scientific code."""
import time
ENTRY=time.monotonic()
import resource,signal
for k,c in ((resource.RLIMIT_CPU,15),(resource.RLIMIT_AS,256<<20),(resource.RLIMIT_FSIZE,24<<20),(resource.RLIMIT_CORE,0)):
    resource.setrlimit(k,(c,c))
signal.alarm(25)
import os,sys,json,hashlib,io,zipfile,re
from pathlib import Path
os.umask(0o077)
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def regular(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,"Regular resolved file")
    b=p.read_bytes();need(len(b)<=16<<20,"Per-file bound");return b
def durable(p,b):
    need(len(b)<=24<<20,"Output bound");p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    need(p.read_bytes()==b,"Durable readback")
def jr(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def dsc(b):return dict(bytes=len(b),sha256=sha(b))
raw=sys.stdin.buffer.read(1048577)
need(len(raw)<=1048576 and sha(raw)==sys.argv[1],"Exact stdin plan")
plan=json.loads(raw)
src=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-bd719729-20261231-r1")
out=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-archive-bd719729-20261231-v2")
need(not out.exists(),"Unique archive metadata identity")
out.mkdir(mode=0o700)
priv=out/"private_originals";pub=out/"public_projection"
priv.mkdir(mode=0o700);pub.mkdir(mode=0o700)
durable(priv/"INPUT_PLAN.private.json",raw)
code=plan["archive_source_text"].encode();need(sha(code)==plan["archive_source_sha256"],"Source identity")
durable(out/"archive_saved_only.py",code)
freeze=regular(src/"SOURCE_FREEZE.json")
need(sha(freeze)=="6188bbbfd822db458740f408d10d62d4af033b7ce80b3b025e227810196ae437","Original frozen endpoint source")
f=json.loads(freeze);need(len(f["files"])==48,"Complete original closure")
externals={};runtime=[];frozen_checked=[]
for entry in f["files"]:
    desc=entry["descriptor"];p=Path(desc["path"]);b=regular(p)
    need(dsc(b)=={k:desc[k] for k in ("bytes","sha256")},"Frozen identity "+p.name)
    frozen_checked.append(dict(roles=entry["roles"],descriptor=desc))
    if str(p).startswith("/usr/"):runtime.append(desc)
    elif not p.is_relative_to(src):externals["external_inputs/"+p.name]=b
need(len(runtime)==3 and len(externals)==9,"Original external data/runtime partition")
files={}
for p in sorted(src.rglob("*")):
    need(not p.is_symlink(),"No symlink in scientific package")
    if p.is_file():files["endpoint_package/"+p.relative_to(src).as_posix()]=regular(p)
files.update(externals)
need(len(files)<=128 and sum(map(len,files.values()))<=24<<20,"Bounded complete saved source/result closure")
result=files["endpoint_package/actual_once/RESULT.json"]
need(len(result)==103830 and sha(result)=="7bc46d74d3438003ecc691a55f93b20e85ecd738b92dc7516827b6ffb0d55348","Root-observed actual result")
root_tools=files["endpoint_package/ROOT_TOOL_OBSERVATIONS.private.json"]
need(len(root_tools)==5692 and sha(root_tools)=="0414b076cd3f4372e07fcfc025b3da55e6b7d29ae5580a28af40451aac47b08f","Original root start/request/status document")
heads=files["endpoint_package/actual_once/HEAD_READOUTS.jsonl"]
need(len(heads)==4059643 and sha(heads)=="1336d7f19ae9b84417bdf4a6f5949d05a3b3a132a07349488fedbfdc73c92e53","Actual saved head log")
need(sha(files["endpoint_package/external_once/EXTERNAL_TERMINAL.json"])=="b6952abdd1dd8b0e40610d3b9fdb36b5785af9ec0835c973015458367f24d1b6","Actual owner terminal")
for key in ("source_review","root_admission"):
    desc=plan[key];b=regular(Path(desc["path"]));need(dsc(b)=={k:desc[k] for k in ("bytes","sha256")},"Exact final "+key)
    need(any(b==v for n,v in files.items() if n.startswith("endpoint_package/")),"Actual admission already archived")
capture=plan["observed_tool_capture"].encode()
files["post_terminal/SCIENCE_TOOL_OBSERVATIONS.private.json"]=capture
ep=Path(plan["prior_metadata_capture"]["path"]);eb=regular(ep)
need(dsc(eb)=={k:plan["prior_metadata_capture"][k] for k in ("bytes","sha256")},"Original prior metadata tool capture")
files["post_terminal/PRIOR_METADATA_TOOL_CAPTURE.private.json"]=eb
files["post_terminal/ARCHIVE_SAVED_ONLY_SOURCE.py"]=code
original_manifest=dict(schema="hepta.posterior-ray-endpoint.complete-saved-archive.v1",
    kind="ORIGINAL_SAVED_BYTES_PLUS_EXPLICIT_NEW_OBSERVATION_DOCUMENTS",
    scientific_job=dict(host="rog",job_id="1a2cfd89831-17916-4ec",
        request_digest="c355824a01662676686158d9c0831a0e8df2cd7550b4179e2dfe30c5b3880ef1",
        request_digest_authority="Root original launch observation; not recomputed from a reconstructed request",
        actual_status_authority="Separate h_process_status and lossless h_process_read originals in the observation document",
        original_h_process_start_available=plan.get("original_start_available",False),
        original_root_tool_document="endpoint_package/ROOT_TOOL_OBSERVATIONS.private.json",
        prior_archive_preserved=plan["prior_archive"]),
    freeze_sha256=sha(freeze),frozen_files_verified=frozen_checked,runtime_files_verified_not_redistributed=runtime,
    files=[dict(path=n,**dsc(b))for n,b in sorted(files.items())],
    scientific_replays=0,model_calls=0,native_calls=0,array_payload_decodes=0,
    actual_result_semantics_not_recomputed=True)
files["ORIGINAL_COMPLETE_MANIFEST.json"]=jr(original_manifest)
secrets={};nodes=[0];docs=[0]
def sensitive(k,v):
    k=k.lower().replace("-","_")
    if not isinstance(v,str) or not v or any(t in k for t in ("sha256","sha1","hash","digest")):return False
    if any(t in v.upper() for t in ("REDACTED","PENDING","UNKNOWN","NOT_RECORDED","NOT_INSTRUMENTED")):return False
    if "nonce" in k:return len(v)>=16
    if k in ("authorization","proxy_authorization"):return bool(re.match(r"^(Bearer|Basic)\s+\S+",v,re.I))
    return k in ("access_token","refresh_token","id_token","api_key","client_secret","secret","password",
                 "passwd","capability","capability_token","capability_key","session_token","cookie","set_cookie",
                 "private_key","ssh_private_key")
def walk(x,path,depth=0):
    nodes[0]+=1;need(nodes[0]<=2000000 and depth<=64,"Bounded metadata privacy walk")
    if isinstance(x,dict):
        for k,v in x.items():
            if sensitive(k,v):secrets.setdefault(v,set()).add(path+"/"+str(k))
            walk(v,path+"/"+str(k),depth+1)
    elif isinstance(x,list):
        for i,v in enumerate(x):walk(v,path+"/"+str(i),depth+1)
    elif isinstance(x,str):
        t=x.strip()
        if t[:1] in ("{","["):
            try:y=json.loads(t)
            except (ValueError,TypeError):y=None
            if y is not None:docs[0]+=1;walk(y,path+"/embedded_json",depth+1)
            elif "\n" in t:
                for i,line in enumerate(t.splitlines()[:2000]):
                    if line.lstrip()[:1] not in ("{","["):continue
                    try:y=json.loads(line)
                    except (ValueError,TypeError):continue
                    docs[0]+=1;walk(y,path+"/jsonl_"+str(i),depth+1)
# HEAD_READOUTS, NPZ/NPY and EPISODES are opaque saved payloads in this metadata-only task.
for n,b in files.items():
    if not n.endswith(".json"):continue
    try:text=b.decode("utf-8");obj=json.loads(text)
    except (UnicodeDecodeError,ValueError,TypeError):continue
    docs[0]+=1;walk(obj,n)
known=Path(plan["prior_private_locator_manifest"])
locators=json.loads(regular(known))["withheld_git_locators_private_only"]
need(isinstance(locators,list) and len(locators)<=128,"Bounded prior locator closure")
tokens=sorted(secrets,key=len,reverse=True)
# Close over the newly archived originals too: a Git locator to a document
# containing another withheld locator must itself remain private.
withheld=set(locators)|set(plan["additional_private_tree_locators"])
known_blobs=plan["known_original_git_blobs"]
for _ in range(len(files)+1):
    before=len(withheld)
    for n,b in files.items():
        if n in known_blobs and (any(v.encode() in b for v in tokens) or any(v.encode("ascii") in b for v in withheld)):
            withheld.add(known_blobs[n])
    if len(withheld)==before:break
else:raise ValueError("New archive Git locator closure failed")
need(len(withheld)<=256,"Bounded combined locator closure")
locators=sorted(withheld)
projected={};index=[]
for n,b in sorted(files.items()):
    v=b;changes=[]
    for token in tokens:
        q=token.encode()
        if q in v:
            v.decode("utf-8");count=v.count(q);v=v.replace(q,b"[REDACTED_CAPABILITY_VALUE]")
            changes.append(dict(kind="capability_value",value_sha256=sha(q),occurrences=count))
    for token in locators:
        q=token.encode("ascii")
        if q in v:
            v.decode("utf-8");count=v.count(q);v=v.replace(q,b"[WITHHELD_ORIGINAL_CAPABILITY_BEARING_GIT_LOCATOR]")
            changes.append(dict(kind="capability_bearing_original_git_locator",locator_sha256=sha(q),occurrences=count))
    target=n.replace(".private.json",".public_projection.json")
    projected[target]=v
    index.append(dict(original_path=n,public_path=target,original_bytes=len(b),original_sha256=sha(b),
                      public_bytes=len(v),public_sha256=sha(v),original_bytes_unchanged=(v==b),changes=changes))
need(all(t.encode() not in b for b in projected.values() for t in tokens),"No discovered literal capability remains")
notice=("PUBLIC PRIVACY PROJECTION, NOT A REPLACEMENT FOR ORIGINAL QUALIFIED SCIENTIFIC INPUTS.\n"
        "The original endpoint science executed once. This task only reads saved bytes, hashes, JSON metadata and ZIP codecs.\n"
        "Capability values and previously identified secret-bearing Git locators are withheld; original identities remain listed.\n"
        "Original private bytes are preserved with mode 0600. No score, guard, model, native, reference or optimizer was executed here.\n")
projection=dict(schema="hepta.posterior-ray-endpoint.public-projection.v1",kind="PUBLIC_PROJECTION_NOT_ORIGINAL",
    scientific_job=original_manifest["scientific_job"],files=index,
    structured_metadata_documents_scanned=docs[0],discovered_capability_value_count=len(tokens),
    known_literal_capabilities_absent=True,original_dangling_git_objects_deleted=False,
    transitive_secret_bearing_git_locators_withheld=len(locators),
    binary_arrays_and_head_jsonl_semantically_decoded=False,scientific_calls=0,
    scope="Bounded structured-key scan plus literal redaction, not a general credential-detection proof")
projected["PUBLIC_PROJECTION_MANIFEST.json"]=jr(projection)
projected["PUBLIC_PROJECTION_README.txt"]=notice.encode()
def makezip(items):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,b in sorted(items.items()):
            p=Path(n);need(not p.is_absolute() and ".." not in p.parts,"Safe ZIP member")
            zi=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;zi.external_attr=0o600<<16
            z.writestr(zi,b)
    blob=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(z.testzip() is None and len(z.namelist())==len(items),"ZIP CRC and membership")
        need(all(z.read(n)==b for n,b in items.items()),"Full ZIP byte readback")
    return blob
original_zip=makezip(files);public_zip=makezip(projected)
durable(priv/"ENDPOINT_COMPLETE_EVIDENCE.private.zip",original_zip)
durable(priv/"ORIGINAL_COMPLETE_MANIFEST.json",files["ORIGINAL_COMPLETE_MANIFEST.json"])
durable(pub/"ENDPOINT_COMPLETE_PUBLIC_PROJECTION.zip",public_zip)
for n,b in projected.items():durable(pub/"files"/n,b)
durable(priv/"PRIVATE_CUSTODY_MANIFEST.json",jr(dict(files=index,
    discovered_capabilities=[dict(value_sha256=sha(t.encode()),locations=sorted(secrets[t]))for t in tokens],
    original_science_unchanged=True,public_projection_not_original=True)))
for entry in frozen_checked:
    desc=entry["descriptor"];need(dsc(regular(Path(desc["path"])))=={k:desc[k]for k in ("bytes","sha256")},"Frozen unchanged after archive")
for n,b in files.items():
    if n.startswith("endpoint_package/"):need(regular(src/n[len("endpoint_package/"):])==b,"All original science files unchanged")
need(all(n not in sys.modules for n in ("numpy","scipy","torch","ctypes")),"Metadata-only imports")
receipt=dict(schema="hepta.posterior-ray-endpoint.archive-receipt.v1",status="completed_metadata_only",
    source=dsc(code),private_archive=dict(path=str(priv/"ENDPOINT_COMPLETE_EVIDENCE.private.zip"),**dsc(original_zip)),
    public_archive=dict(path=str(pub/"ENDPOINT_COMPLETE_PUBLIC_PROJECTION.zip"),**dsc(public_zip)),
    original_manifest=dict(path=str(priv/"ORIGINAL_COMPLETE_MANIFEST.json"),**dsc(files["ORIGINAL_COMPLETE_MANIFEST.json"])),
    public_manifest=dict(path=str(pub/"files/PUBLIC_PROJECTION_MANIFEST.json"),**dsc(projected["PUBLIC_PROJECTION_MANIFEST.json"])),
    original_members=len(files),public_members=len(projected),original_data_bytes=sum(map(len,files.values())),
    frozen_descriptors_verified=48,changed_public_members=sum(not v["original_bytes_unchanged"] for v in index),
    discovered_capability_values=len(tokens),scientific_calls=0,score_calls=0,native_calls=0,array_decodes=0,
    elapsed_before_receipt_fsync_seconds=time.monotonic()-ENTRY)
durable(out/"ARCHIVE_RECEIPT.json",jr(receipt))
for p in (priv,pub,out):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
need(time.monotonic()-ENTRY<25,"Total metadata deadline")
print(json.dumps(receipt),flush=True)
