"""Post-fetch independent archive and pin verification. No RNG, fit or native load."""
import hashlib,json,pathlib,stat,tarfile,time,sys
ROOT=pathlib.Path("/home/qian-qi/hepta-cell-8250-learned-gate-hia-colab-v1")
ARCHIVE=ROOT/"learned-gate-hia-evidence.tar.gz"
DEST=ROOT/"independent_archive_v1"
SHA="2c4670cae11f80cbf66519e5199906edd687934d48a816f8738f6942121a3761"
EXPECTED_BYTES=37463539
def require(c,msg):
    if not c:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def rawfile(p):
    st=p.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"plain unlinked file: "+str(p))
    return p.read_bytes()
def dump(p,obj):
    with p.open("x",encoding="utf-8") as f:
        json.dump(obj,f,sort_keys=True,ensure_ascii=False,indent=2);f.write("\n")
def safe(name):
    p=pathlib.PurePosixPath(name)
    return isinstance(name,str) and bool(name) and "\\" not in name and "\0" not in name and not p.is_absolute() and all(x not in ("",".","..") for x in p.parts) and p.as_posix()==name
start=time.perf_counter()
data=rawfile(ARCHIVE)
require(len(data)==EXPECTED_BYTES and sha(data)==SHA,"original fetched archive SHA/size")
require(not DEST.exists(),"create-only independent extraction")
DEST.mkdir()
EX=DEST/"extracted";EX.mkdir()
with tarfile.open(ARCHIVE,"r:gz") as t:
    members=t.getmembers();names=[m.name for m in members]
    require(len(set(names))==len(names),"unique tar members")
    require(all(m.isfile() and safe(m.name) and m.name.startswith("run/") and 0<=m.size<512000 for m in members),"safe bounded regular members")
    require(sum(m.size for m in members)<200*1024*1024,"total archive expansion cap")
    indexraw=t.extractfile("run/ARCHIVE_MEMBERS.json").read()
    index=json.loads(indexraw);pins=index["members"]
    require(all(safe(p["path"]) and type(p["bytes"]) is int and p["bytes"]>=0 for p in pins),"member pins")
    require(len({p["path"] for p in pins})==len(pins),"unique inner pins")
    expected={"run/"+p["path"]:p for p in pins}
    expected["run/ARCHIVE_MEMBERS.json"]={"path":"ARCHIVE_MEMBERS.json","bytes":len(indexraw),"sha256":sha(indexraw)}
    require(set(expected)==set(names),"exact complete inner/outer inventory")
    actual=[]
    for m in members:
        raw=t.extractfile(m).read();p=expected[m.name]
        require(len(raw)==m.size==p["bytes"] and sha(raw)==p["sha256"],"tar member pin: "+m.name)
        out=EX/pathlib.PurePosixPath(m.name);out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as f:f.write(raw)
        actual.append({"path":m.name,"bytes":len(raw),"sha256":sha(raw)})
run=EX/"run"
def verify_manifest(base,manifest,field="files",pin=None,expected_count=None,exact_dirs=False):
    raw=rawfile(base/manifest)
    if pin:require(sha(raw)==pin,"manifest pin: "+manifest)
    document=json.loads(raw);items=document[field]
    require(len({p["path"] for p in items})==len(items),"unique file pins")
    if expected_count is not None:require(len(items)==expected_count,"pin count")
    for p in items:
        require(safe(p["path"]),"safe pin")
        payload=rawfile(base/p["path"])
        require(len(payload)==p["bytes"] and sha(payload)==p["sha256"],"file pin: "+str(base/p["path"]))
    if exact_dirs:
        actual={p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
        require(actual=={p["path"] for p in items}|{manifest},"exact directory")
    return document
payload=verify_manifest(run,"PAYLOAD_MANIFEST.json",pin="b35630a44dea9f74a00d78b20da6f3c46e870c9a28f8d1be450c0e2f0cbfb80d",expected_count=21)
qfreeze=verify_manifest(run/"source","FROZEN_QUALIFICATION.json",pin="4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef",expected_count=7,exact_dirs=True)
up=json.loads(rawfile(run/"UPSTREAM_PINS.json"));require(len(up["files"])==439,"439 copied upstream files")
for p in up["files"]:
    require(safe(p["path"]),"safe upstream")
    raw=rawfile(run/"upstream"/p["path"])
    require(len(raw)==p["bytes"] and sha(raw)==p["sha256"],"upstream pin")
require({p.relative_to(run/"upstream").as_posix() for p in (run/"upstream").rglob("*") if p.is_file()}=={p["path"] for p in up["files"]},"complete upstream exact set")
verify_manifest(run/"upstream"/"source","FROZEN_SOURCE.json",pin="3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e",expected_count=19,exact_dirs=True)
verify_manifest(run/"upstream"/"evidence_v1","MANIFEST.json",pin="472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414",expected_count=416,exact_dirs=True)
for rel,pin in {
"upstream/verification_v1/VERIFICATION.json":"f8550492382901a0ece229ea05be967e2d9772b573874b92f9c85f6370e4e014",
"upstream/CAPSULE_RESULT.json":"343e7163ea144e7c36a25f8afed8bf028163ed5373c336eaf440025bf298d46a",
"build/BUILD_RESULT.json":"9940ddb08394fc9f93ac0940c81468f67ea1bf9ea078af37ec2aaa611fa1d06e",
"build/libcell_head_affine_q24.so":"c8635ebdb6339ee380c46cce1d9aaabe6cb3391d7a8f17ea5f25135168f9c730",
"build/cell_head_affine_q24.o":"260329ba9a2a285f5ea3a765815ab0c6c568b44c0fbc96876a20bb8a466bf023",
"build/prepared.hepta":"26444a0848f81212b5c3f5923e77ad4ec3db3eb45755db6a59bedf381ad1e562"}.items():
    require(sha(rawfile(run/rel))==pin,"external historical pin "+rel)
capsule=json.loads(rawfile(run/"CAPSULE_RESULT.json"))
require(capsule["status"]=="SUCCEEDED_FIXED_HIA_AND_SAVED_VERIFICATION","original capsule result")
verify_manifest(run/"inputs_v1","MANIFEST.json",pin=capsule["input_manifest_sha256"],exact_dirs=True)
verify_manifest(run/"native_v1","MANIFEST.json",pin=capsule["native_manifest_sha256"],exact_dirs=True)
verify_manifest(run/"verification_v1","MANIFEST.json",exact_dirs=True)
reports={}
for rel in ("CAPSULE_RESULT.json","inputs_v1/PREPARATION_RESULT.json","native_v1/NATIVE_RESULT.json","verification_v1/VERIFICATION.json"):
    raw=rawfile(run/rel);reports[rel]={"bytes":len(raw),"sha256":sha(raw),"document":json.loads(raw)}
dump(DEST/"ACTUAL_ARCHIVE_MEMBERS.json",{"artifact_sha256":SHA,"members":actual})
report={"status":"PASS_INDEPENDENT_COMPLETE_ARCHIVE_AND_PIN_VERIFICATION","archive_sha256":SHA,"archive_bytes":EXPECTED_BYTES,
"archive_members":len(actual),"archive_uncompressed_bytes":sum(p["bytes"] for p in actual),
"max_member_bytes":max(p["bytes"] for p in actual),"large_git_blobs_over_500KiB":[p for p in actual if p["bytes"]>500*1024],
"all_qualification_source_files":8,"all_payload_source_build_files":21,"complete_original_upstream_files":439,
"raw_original_preserved":True,"fits":0,"rng_draws":0,"native_calls":0,
"wall_seconds":time.perf_counter()-start,"reports":reports}
dump(DEST/"POSTFETCH_VERIFICATION.json",report)
print(json.dumps(report,sort_keys=True),flush=True)
