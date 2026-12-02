"""Complete private original4324 single-row evidence; no neural or optimizer work."""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys
import time
import zipfile

CPU0=time.process_time()
WALL0=time.monotonic()
MAX_BYTES=768*1024**2
MAX_FILES=4096

def guard():
    if time.process_time()-CPU0>90 or time.monotonic()-WALL0>150:
        raise TimeoutError("frozen evidence-pack budget")

def digest(path):
    before=path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and not path.is_symlink()
    result=hashlib.sha256();size=0
    with path.open("rb") as f:
        while block:=f.read(1048576):
            guard();result.update(block);size+=len(block)
    after=path.lstat()
    assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
    assert size==before.st_size
    return {"bytes":size,"sha256":result.hexdigest()}

def save(path,value):
    raw=(json.dumps(value,indent=2,sort_keys=True)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())

def main():
    root=Path(sys.argv[1]);prior=Path(sys.argv[2])
    assert root.is_absolute() and prior.is_absolute()
    assert digest(root/"SOURCE_SEAL.json")["sha256"]=="c74135814a399ba480c915e907bcee8b4da5d9d818088f4917c19e07006113c3"
    assert digest(root/"planning_v1/RESULT.json")["sha256"]=="8fddfb28684b200841a8534ae23a0528c9b074a693ef4afc5b5cadc768db9873"
    assert digest(root/"planning_v1/MANIFEST.json")["sha256"]=="fb75c8162c9ec12823058656032bdcc836a402d983bf784d1a9c1e4d3a7ed456"
    assert digest(root/"planning_independent_runtime_review_v1/REVIEW.json")["sha256"]=="13440093f6a56e2227d920da49ac7b8fb1526002910ae33ad11b1d55ebcd6a0a"
    assert not (root/"qualification_v1").exists()
    assert not (root/"planning_v1/CANDIDATE_CHECKPOINT.private.json").exists()
    assert not (root/"planning_v1/native/BIAS.REQUESTED.json").exists()
    os.umask(0o077)
    out=root/"evidence_v1";out.mkdir(mode=0o700,exist_ok=False)
    save(out/"INTENT.json",{"kind":"private complete evidence pack","source_sha256":digest(Path(__file__))["sha256"],
        "maximum_files":MAX_FILES,"maximum_source_bytes":MAX_BYTES,"new_neural_calls":0,"new_DP_calls":0,"new_optimizer_calls":0})
    planning_manifest=json.loads((root/"planning_v1/MANIFEST.json").read_text())
    for relative,expected in planning_manifest.items():
        p=Path(relative);assert not p.is_absolute() and ".." not in p.parts
        assert digest(root/"planning_v1"/p)==expected
    assert digest(prior)=={"bytes":116070665,"sha256":"7983ebfcd8194fdedda53963b579b9e25949d84835a9f0120d9495e1cc08dac0"}
    files=[]
    for path in sorted(root.rglob("*")):
        if out in path.parents:continue
        assert not path.is_symlink()
        if path.is_file():
            item=digest(path);files.append({"member":"current/"+str(path.relative_to(root)),"absolute_path":str(path),**item})
    files.append({"member":"prior/Hepta_Terminal_Permutation_Native_128_20261202.zip","absolute_path":str(prior),**digest(prior)})
    assert len(files)<=MAX_FILES and sum(x["bytes"] for x in files)<=MAX_BYTES
    target=out/"Hepta_Original4324_Single_Row_Exact_Exclusion_20261202.zip"
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for item in files:
            guard()
            method=zipfile.ZIP_STORED if item["member"].startswith("prior/") else zipfile.ZIP_DEFLATED
            z.write(item["absolute_path"],item["member"],compress_type=method)
    with target.open("rb") as f:os.fsync(f.fileno())
    with zipfile.ZipFile(target,"r") as z:
        assert z.namelist()==[item["member"] for item in files]
        for item in files:
            h=hashlib.sha256();size=0
            with z.open(item["member"]) as f:
                while block:=f.read(1048576):
                    guard();h.update(block);size+=len(block)
            assert size==item["bytes"] and h.hexdigest()==item["sha256"]
    current={str(p) for p in root.rglob("*") if p.is_file() and out not in p.parents}
    assert current=={x["absolute_path"] for x in files if x["member"].startswith("current/")}
    for item in files:assert digest(Path(item["absolute_path"]))=={k:item[k] for k in ("bytes","sha256")}
    save(out/"PACKAGE_MANIFEST.private.json",{"members":files,"all_members_streamed_sha256_and_CRC_verified":True,
        "source_files_unchanged":True,"contains_prior_complete131_packet":True,"model_and_state_data_private":True})
    package=digest(target)
    result={"status":"COMPLETE_PRIVATE_EVIDENCE_PACKAGE","package":str(target),**package,"members":len(files),
        "source_bytes":sum(x["bytes"] for x in files),"new_neural_calls":0,"new_DP_calls":0,"new_optimizer_calls":0,
        "cpu_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0}
    save(out/"COMPLETE.json",result)
    print(json.dumps(result),flush=True)

if __name__=="__main__":main()

