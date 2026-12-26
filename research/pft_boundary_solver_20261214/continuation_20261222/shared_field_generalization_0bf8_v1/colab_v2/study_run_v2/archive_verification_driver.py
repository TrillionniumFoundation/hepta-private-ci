import hashlib, json, os, pathlib, sys, time
wall_start=time.perf_counter()
cpu_start=time.process_time()
p=json.loads(sys.stdin.read())
root=pathlib.Path(p["directory"])
root.mkdir(mode=0o700, exist_ok=False)
def version(path):
    s=path.stat()
    return ":".join(str(v) for v in (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns))
def sha(data):
    return hashlib.sha256(data).hexdigest()
def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data).hexdigest()
for name, content in p["files"].items():
    with (root/name).open("x",encoding="utf-8",newline="") as f:
        f.write(content)
manifest=p["manifest"]
source=pathlib.Path(manifest["provenance"]["source_path"])
before=version(source)
assert before==manifest["provenance"]["source_version"], (before,manifest["provenance"]["source_version"])
raw=source.read_bytes()
assert len(raw)==manifest["output"]["bytes"] and sha(raw)==manifest["output"]["sha256"]
part_checks=[]
for part in manifest["parts"]:
    data=raw[part["offset"]:part["offset"]+part["bytes"]]
    assert len(data)==part["bytes"] and sha(data)==part["sha256"]
    blob=git_blob(data)
    assert blob==part["git_blob_sha"]
    with (root/part["path"]).open("xb") as f:
        f.write(data)
    part_checks.append({"path":part["path"],"bytes":len(data),"sha256":sha(data),"git_blob_sha":blob})
after=version(source)
assert after==before
coeff=p["coefficients"]
coeff_path=pathlib.Path(coeff["source"]["path"])
coeff_before=version(coeff_path)
assert coeff_before==coeff["source"]["version"]
coeff_raw=coeff_path.read_bytes()
assert len(coeff_raw)==coeff["bytes"] and sha(coeff_raw)==coeff["sha256"]
coeff_git=git_blob(coeff_raw)
assert coeff_git==coeff["git_blobs"][0]["sha"]
assert version(coeff_path)==coeff_before
code=(root/"rebuild_raw_parts.py").read_bytes()
assert sha(code)==p["script_sha256"]
namespace={"__name__":"archive_rebuild_checked"}
exec(compile(code,str(root/"rebuild_raw_parts.py"),"exec"),namespace)
result=namespace["rebuild"](root/"FIT_INPUTS.parts.json")
rebuilt=(root/"FIT_INPUTS.npz").read_bytes()
assert rebuilt==raw
checks={"real_file_reconstruction_equal_original":True,"python_hashlib_verified_git_blob_ids":True}
try:
    namespace["rebuild"](root/"FIT_INPUTS.parts.json")
except FileExistsError:
    checks["existing_target_refused"]=True
else:
    raise AssertionError("Existing target was not refused")
assert (root/"FIT_INPUTS.npz").read_bytes()==raw
checks["existing_target_unchanged"]=True
checkdir=root/"negative_checks"
checkdir.mkdir()
for label,change in [("gap",lambda m:m["parts"][1].update(offset=m["parts"][1]["offset"]+1)),
                     ("wrong_hash",lambda m:m["parts"][0].update(sha256=("0" if m["parts"][0]["sha256"][0]!="0" else "1")+m["parts"][0]["sha256"][1:]))]:
    m=json.loads(json.dumps(manifest))
    change(m)
    path=root/("NEGATIVE_"+label+".json")
    with path.open("x",encoding="utf-8") as f:
        json.dump(m,f)
    out=checkdir/(label+".npz")
    try:
        namespace["rebuild"](path,out)
    except ValueError as e:
        checks[label+"_rejected"]={"rejected":True,"exception":str(e)}
    else:
        raise AssertionError(label+" was not rejected")
    assert not out.exists()
checks["no_partial_outputs_after_rejection"]=not list(root.glob(".*.partial-*")) and not list(checkdir.glob(".*.partial-*"))
assert checks["no_partial_outputs_after_rejection"]
summary={"schema":"raw-byte-parts-verification-v1","scientific_computation_executed":False,
"source_versions_unchanged":{"FIT_INPUTS.npz":before,"COEFFICIENTS.npz":coeff_before},
"rebuild_source_sha256":sha(code),"rebuild":result,"checks":checks,
"git_objects":{"COEFFICIENTS.npz":{"bytes":len(coeff_raw),"sha256":sha(coeff_raw),"git_blob_sha":coeff_git},"FIT_INPUTS.npz":part_checks},
"whole_archive_verification_wall_seconds":time.perf_counter()-wall_start,
"whole_archive_verification_cpu_seconds":time.process_time()-cpu_start}
with (root/"ARCHIVE_VERIFICATION.json").open("x",encoding="utf-8") as f:
    json.dump(summary,f,indent=2,sort_keys=True)
    f.write("\n")
files=[]
for path in sorted(root.iterdir()):
    if path.is_file():
        data=path.read_bytes()
        files.append({"name":path.name,"path":str(path),"bytes":len(data),"sha256":sha(data)})
print(json.dumps({"directory":str(root),"checks":checks,"files":files,"verification":summary},sort_keys=True))
