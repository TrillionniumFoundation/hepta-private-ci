import hashlib, json, os, stat
from pathlib import Path
base=Path("/home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1")
payload=base/"MATERIALIZE_EXTERNAL_SOURCES_PAYLOAD_98.json"
roots={base/"parent_integration_v1",base/"outer_integration_v1",base/"interface_qualification_v1",base/"assembly_review_v1"}
assert __debug__ and os.sys.flags.isolated==os.sys.flags.no_site==1 and os.sys.dont_write_bytecode
def read(path, size, digest):
    assert path.resolve(strict=True)==path
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==size
        raw=f.read(size+1)
        after=os.fstat(f.fileno())
    assert len(raw)==size and hashlib.sha256(raw).hexdigest()==digest
    assert all(getattr(before,k)==getattr(after,k) for k in
      ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))
    return dict(bytes=size,sha256=digest)
fd=os.open(payload,os.O_RDONLY|os.O_NOFOLLOW)
with os.fdopen(fd,"rb") as f:
    st=os.fstat(f.fileno())
    assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==444671
    raw=f.read(444672)
assert len(raw)<1048576 and hashlib.sha256(raw).hexdigest()==os.sys.argv[1]
plan=json.loads(raw)
assert set(plan)=={"schema","files","external","interpreter"}
assert plan["schema"]=="ndu.external-evaluation-source.materialization.v1" and len(plan["files"])==62
created,reused,observed=[],[],{}
assert base.resolve(strict=True)==base
for root in roots:
    root.mkdir(exist_ok=True)
    assert root.resolve(strict=True)==root
for item in plan["files"]:
    assert set(item)=={"path","bytes","sha256","text"}
    path=Path(item["path"])
    assert path.parent in roots and path.name not in (".","..") and str(path)==item["path"]
    data=item["text"].encode()
    assert len(data)==item["bytes"] and hashlib.sha256(data).hexdigest()==item["sha256"]
    if path.exists() or path.is_symlink():
        read(path,len(data),item["sha256"])
        reused.append(str(path))
    else:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            assert f.write(data)==len(data)
            f.flush()
            os.fsync(f.fileno())
        created.append(str(path))
    observed[str(path)]=read(path,len(data),item["sha256"])
for path,pin in plan["external"].items():
    got=read(Path(path),pin["bytes"],pin["sha256"])
    assert path not in observed or observed[path]==got
    observed[path]=got
assert len(observed)==193
python=plan["interpreter"]
read(Path(python["path"]),python["bytes"],python["sha256"])
result=dict(schema="ndu.external-evaluation-source.materialization-result.v1",passed=True,
 created=created,reused=reused,source_files=observed,source_count=len(observed),
 source_bytes=sum(v["bytes"] for v in observed.values()),interpreter=python,
 candidate_imports=0,model_calls=0,AD_calls=0,scientific_run_dispatched=False)
path=base/"MATERIALIZATION_EXTERNAL_SOURCES_RESULT_98.json"
fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,"wb") as f:
    b=(json.dumps(result,separators=(",",":"))+"\n").encode()
    assert f.write(b)==len(b)
    f.flush()
    os.fsync(f.fileno())
print(json.dumps(dict(passed=True,source_count=len(observed),created=len(created),reused=len(reused)),separators=(",",":")))
