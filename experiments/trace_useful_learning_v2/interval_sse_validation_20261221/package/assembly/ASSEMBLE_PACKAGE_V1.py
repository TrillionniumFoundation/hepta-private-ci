"""Assemble already-completed interval evidence. No compiler/core/checker/model calls."""
from pathlib import Path, PurePosixPath
import json, hashlib, shutil, stat, tarfile, gzip, re
ROOT=Path("/private/tmp/hepta-p15-interval-sse-d01ae8c518bc-v1")
DELIVERY=ROOT/"delivery-v1"
PKG=DELIVERY/"p15-interval-sse-qualified-v1"
REVIEW=Path("/private/tmp/hepta-p15-interval-independent-review-d01ae8c518bc-v1")
def need(c,msg):
    if not c: raise RuntimeError(msg)
def digest(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def safe(rel):
    p=PurePosixPath(rel)
    need(not p.is_absolute() and ".." not in p.parts and rel not in ["","."],"unsafe member")
    return p
def rawfile(p):
    st=p.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"not independent regular file: "+str(p))
    return p.read_bytes()
def regulars(root):
    result=[]
    for p in sorted(root.rglob("*")):
        st=p.lstat()
        need(not p.is_symlink(),"symlink: "+str(p))
        if stat.S_ISDIR(st.st_mode): continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"special/hardlink: "+str(p))
        result.append(p)
    return result
def meta(p,rel):
    b=rawfile(p);m=stat.S_IMODE(p.stat().st_mode)
    return {"path":rel,"bytes":len(b),"sha256":digest(b),"git_blob":blob(b),"mode":oct(m),"git_mode":"100755" if m&0o111 else "100644"}
def put_json(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write((json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
    p.chmod(0o600)
verified=[]
def verify_manifest(root,name,sha,exact=False):
    p=root/name;b=rawfile(p);need(digest(b)==sha,"manifest identity "+str(p))
    value=json.loads(b);want=set()
    for x in value["files"]:
        rel=x["path"];safe(rel);q=root/rel;r=rawfile(q)
        need(len(r)==x["bytes"] and digest(r)==x["sha256"],"manifest member "+str(q))
        m=stat.S_IMODE(q.stat().st_mode)
        if "mode" in x:need(oct(m)==x["mode"],"mode "+str(q))
        if "git_blob" in x:need(blob(r)==x["git_blob"],"blob "+str(q))
        if "git_mode" in x:need(("100755" if m&0o111 else "100644")==x["git_mode"],"git mode "+str(q))
        want.add(rel)
    if exact:need({p.relative_to(root).as_posix() for p in regulars(root)}==want|{name},"exact roster "+str(root))
    verified.append({"manifest":str(p),"bytes":len(b),"sha256":sha,"verified_members":len(want),"exact_roster_including_manifest":exact})
verify_manifest(ROOT/"candidate-v1","PACKAGE_MANIFEST.json","3e4f5508e54fb4bd94ccfe0841ceb022e430e65b14e0d094121e8ac761382661",True)
verify_manifest(ROOT/"candidate-v2","PACKAGE_MANIFEST.json","2de518c3f92a27d264ab062c5e5829b875036f96a6f57f812f779a72125e04c1",True)
verify_manifest(ROOT/"input-bundle-v1","INPUT_MANIFEST.json","6a218c38a1be149398d186f943992faa04e762c9cae02fd8af9e5c6c9d553eb5",True)
verify_manifest(ROOT/"control-v1","CONTROL_MANIFEST.json","088c21e8767d9153ded3ec0822c502b14a6a962d62b7e1c32dc21c0d484b95ba")
verify_manifest(ROOT/"compile-and-binding-mirror-v1","MIRROR_RESULT.json","b6033c8de8020f95169760e6f7439dc71cb0ef6d194f61ea10a199614da9504b")
verify_manifest(ROOT/"qualification-mirror-v1","MIRROR_RESULT.json","221f00a910ab6feb3aa062b699a33199a4a78bded25b810e1dd5e01566db9d12")
verify_manifest(REVIEW,"PACKAGE_MANIFEST.json","4c44dcd7e4df07e69dbb54c1d3c773b5cd4b40d9a40948cdf5f97f35c884f4c3",True)
q=ROOT/"qualification-mirror-v1"/"qualification-v1"
ctrl=json.loads(rawfile(q/"RESULT.json"))
check=json.loads(rawfile(q/"checker-output"/"RESULT.json"))
native=json.loads(rawfile(q/"native-output"/"RESULT.json"))
need(len(check["checks"])==320 and all(x["ok"] for x in check["checks"]),"saved checker outcome")
need(ctrl["core_calls_attempted"]==1 and ctrl["checker_calls_attempted"]==1,"single Q children")
for key in ["new_model_calls","new_solver_calls","new_target_calls","new_mask_selections"]:need(ctrl[key]==0,key)
need(len(regulars(q/"native-output"))==34 and len(regulars(q/"checker-output"))==21,"complete child output rosters")
need(len(regulars(q))==63,"complete Q roster")
need(native["counts"]["faces_completed"]==16 and native["counts"]["output_bound_values"]==32,"native coverage")
for job,expected in [("COMPILE","1a29f2c55ac-d253-c416"),("QUALIFY","1a29f2ff89c-d253-c473")]:
    a=json.loads(rawfile(ROOT/"qualification-mirror-v1"/"authority-v1"/(job+"_AUTHORITY_NATIVE.json")))
    need(a["job_id"]==expected and a["state"]=="succeeded" and a["exit_code"]==0 and a["terminal_publication_confirmed"] and not a["cancelled"] and not a["timed_out"] and not a["automatic_retry"],"authority "+job)
groups=[
("candidate-v1",ROOT/"candidate-v1",8),("candidate-v2",ROOT/"candidate-v2",10),
("input-bundle-v1",ROOT/"input-bundle-v1",47),("control-v1",ROOT/"control-v1",8),
("runtime",ROOT/"runtime-readback-v2",11),("transport-control-v1",ROOT/"transport-control-v1",7),
("compile-and-binding",ROOT/"compile-and-binding-mirror-v1",18),
("execution",ROOT/"qualification-mirror-v1",71),("independent-review",REVIEW,15)]
PKG.mkdir(mode=0o700)
origin={}
group_records=[]
for prefix,source,count in groups:
    fs=regulars(source);need(len(fs)==count,"group count "+prefix)
    for p in fs:
        rel=prefix+"/"+p.relative_to(source).as_posix();dest=PKG/rel
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
        need(rawfile(dest)==rawfile(p),"copy bytes "+rel)
        need(stat.S_IMODE(dest.stat().st_mode)==stat.S_IMODE(p.stat().st_mode),"copy mode "+rel)
        origin[rel]=str(p)
    group_records.append({"package_prefix":prefix,"original_root":str(source),"regular_file_count":count})
extra=[
("summary/WIDTH_AND_MARGIN_SUMMARY_V1.json",ROOT/"delivery-observation-v1"/"WIDTH_AND_MARGIN_SUMMARY_V1.json"),
("summary/SOURCE_GROUP_INVENTORY_V1.json",ROOT/"delivery-observation-v1"/"SOURCE_GROUP_INVENTORY_V1.json"),
("assembly/ASSEMBLE_PACKAGE_V1.py",DELIVERY/"ASSEMBLE_PACKAGE_V1.py"),
("assembly/SUMMARIZE_SAVED_INTERVAL_RESULTS_V1.py",DELIVERY/"SUMMARIZE_SAVED_INTERVAL_RESULTS_V1.py"),
("README.md",DELIVERY/"README.md"),
("RESULTS_20261221_ZH.md",DELIVERY/"RESULTS_20261221_ZH.md")]
for rel,p in extra:
    dest=PKG/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
    need(rawfile(dest)==rawfile(p),"extra copy "+rel);origin[rel]=str(p)
need(digest(rawfile(PKG/"summary/WIDTH_AND_MARGIN_SUMMARY_V1.json"))=="24fae1e374495b748c64f91fa154362b32032729f518739d292ffcc24f5c9c21","summary identity")
checks={"schema":"p15-interval-package-assembly-checks-v1","status":"EXACT_ORIGINAL_MEMBERS_VERIFIED","new_compiler_calls":0,"new_core_calls":0,"new_checker_execution_calls":0,"new_model_calls":0,"source_groups":group_records,"prior_manifests_verified":verified,"scientific_events":{"compile_job":"1a29f2c55ac-d253-c416","qualification_job":"1a29f2ff89c-d253-c473","native_files":34,"checker_files":21,"Q_total_files":63,"all_checks_true":320},"runtime_payload_policy":"Compiler/Python/shared libraries are pinned by manifests only, not copied; actual 4415136-byte ELF is retained."}
put_json(PKG/"PACKAGE_ASSEMBLY_CHECKS_V1.json",checks)
origin["PACKAGE_ASSEMBLY_CHECKS_V1.json"]=str(PKG/"PACKAGE_ASSEMBLY_CHECKS_V1.json")
files=[]
for p in regulars(PKG):
    rel=p.relative_to(PKG).as_posix();m=meta(p,rel);m["original_source_absolute"]=origin[rel];files.append(m)
manifest={"schema":"p15-interval-full-delivery-v1","file_count_including_self":len(files)+1,"self_excluded":True,"files":files,"scope":"Original interval candidate history, input47, controls, runtime pins, compile ELF, Q full output and raw authority; zero new scientific execution during assembly.","frozen_model_solver_target_calls_in_interval_event":0}
put_json(PKG/"PACKAGE_MANIFEST.json",manifest)
origin["PACKAGE_MANIFEST.json"]=str(PKG/"PACKAGE_MANIFEST.json")
link_checks=[]
for rel in ["README.md","RESULTS_20261221_ZH.md"]:
    txt=(PKG/rel).read_text()
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)",txt):
        if "://" in target or target.startswith("#"):continue
        p=PKG/target.split("#",1)[0]
        need(p.exists(),"broken local link "+target);link_checks.append({"document":rel,"target":target,"exists":True})
put_json(DELIVERY/"LINK_CHECK_V1.json",{"schema":"p15-interval-final-local-link-check-v1","checks":link_checks,"all_true":True,"new_scientific_calls":0})
full=[]
for p in regulars(PKG):
    rel=p.relative_to(PKG).as_posix();m=meta(p,rel);m["source_absolute"]=str(p);m["original_source_absolute"]=origin[rel];full.append(m)
source_map={"schema":"p15-interval-publication-source-file-map-v1","root":str(PKG),"regular_file_count":len(full),"total_bytes":sum(x["bytes"] for x in full),"files":full,"nested_transport_archives":[],"library_payloads_not_copied":True}
put_json(DELIVERY/"SOURCE_FILE_MAP.json",source_map)
archive=DELIVERY/"P15_INTERVAL_SSE_QUALIFIED_20261221_V1.tar.gz"
with archive.open("xb") as fp:
    with gzip.GzipFile(filename="",mode="wb",fileobj=fp,mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode="w") as tf:
            tf.add(PKG,arcname=PKG.name,recursive=False)
            for p in sorted(PKG.rglob("*")):tf.add(p,arcname=PKG.name+"/"+p.relative_to(PKG).as_posix(),recursive=False)
archive.chmod(0o600)
expected={x["path"]:x for x in full};seen=set();dirs=0
with tarfile.open(archive,"r:gz") as tf:
    for member in tf:
        if member.isdir():dirs+=1;continue
        need(member.isfile(),"non-regular archive payload")
        rel=PurePosixPath(member.name).relative_to(PKG.name).as_posix()
        need(rel in expected and rel not in seen,"archive roster "+rel);seen.add(rel)
        b=tf.extractfile(member).read();m=expected[rel]
        need(len(b)==m["bytes"] and digest(b)==m["sha256"] and blob(b)==m["git_blob"],"archive bytes "+rel)
        need(oct(member.mode)==m["mode"],"archive mode "+rel)
need(seen==set(expected),"incomplete archive")
tar_receipt={"schema":"p15-interval-transport-tar-verification-v1","archive":meta(archive,archive.name),"regular_files":len(seen),"directory_entries":dirs,"total_members":len(seen)+dirs,"all_original_bytes_and_modes_verified":True}
put_json(DELIVERY/"TAR_VERIFICATION_V1.json",tar_receipt)
receipt={"schema":"p15-interval-delivery-receipt-v1","status":"COMPLETE_READY_FOR_ROOT_PUBLICATION","package_root":str(PKG),"regular_file_count":len(full),"total_member_bytes":sum(x["bytes"] for x in full),"package_manifest":meta(PKG/"PACKAGE_MANIFEST.json","PACKAGE_MANIFEST.json"),"source_file_map":meta(DELIVERY/"SOURCE_FILE_MAP.json","SOURCE_FILE_MAP.json"),"archive":tar_receipt["archive"],"tar_verification":meta(DELIVERY/"TAR_VERIFICATION_V1.json","TAR_VERIFICATION_V1.json"),"link_verification":meta(DELIVERY/"LINK_CHECK_V1.json","LINK_CHECK_V1.json"),"report":meta(PKG/"RESULTS_20261221_ZH.md","RESULTS_20261221_ZH.md"),"saved_width_summary":meta(PKG/"summary/WIDTH_AND_MARGIN_SUMMARY_V1.json","summary/WIDTH_AND_MARGIN_SUMMARY_V1.json"),"new_scientific_calls_during_packaging":0}
put_json(DELIVERY/"DELIVERY_RECEIPT.json",receipt)
print(json.dumps(receipt,ensure_ascii=False,sort_keys=True))
