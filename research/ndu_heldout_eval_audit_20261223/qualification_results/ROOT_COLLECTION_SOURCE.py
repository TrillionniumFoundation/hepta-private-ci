import hashlib,io,json,os,stat,sys,zipfile
from pathlib import Path
spec=json.load(sys.stdin);os.umask(0o077)
def ident(b):
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest())
def stamp(s):return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def read(p,cap=67108864):
    p=Path(p);s=p.lstat()
    assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap
    with p.open("rb") as f:
        assert stamp(os.fstat(f.fileno()))==stamp(s);b=f.read()
        assert stamp(os.fstat(f.fileno()))==stamp(s)
    assert len(b)==s.st_size and stamp(p.lstat())==stamp(s)
    return b
def check(b,w):
    got=ident(b)
    for k in ("bytes","sha256"):
        assert got[k]==w[k]
    return got
root=Path(spec["root"]);out=Path(spec["output"])
assert out.is_absolute() and out.resolve()==out and not out.exists() and not out.is_relative_to(root)
status=spec["status"];logs=spec["read"]
assert status["job_id"]==logs["job_id"]=="1a2a49fc15f-d253-15aeb"
assert status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and status["output_durable"]
assert status["terminal_publication_confirmed"] and not status["timed_out"] and not status["automatic_retry"]
for stream in ("stdout","stderr"):
    p=logs[stream];b=bytes.fromhex(p["bytes_hex"])
    assert p["offset"]==0 and p["eof"] and p["next_offset"]==p["size"]==len(b)
    assert p["text"].encode()==b and status["log_bytes"][stream]["seen"]==status["log_bytes"][stream]["stored"]==len(b)
    assert not status["log_truncated"][stream] and status["log_synced"][stream] and status["log_errors"][stream] is None
assert logs["stderr"]["text"]=="ValueError: Synthetic late finalization failure; not a scientific failure\n"
receipt=json.loads(read(spec["receipt"],65536))
assert receipt==json.loads(logs["stdout"]["text"]) and receipt["passed"] is True
assert receipt["checks"]==14 and receipt["rejections"]==20 and receipt["source_manifest_sha256"]==spec["manifest_sha256"]
raw=read(spec["archive"]);archive_id=check(raw,dict(bytes=691993,sha256="000c99f292b41c1920fd1e9f4088b71c87296844cf31b62069fc3b9f8926c148"))
words={};ids={};symlinks=[]
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    names=z.namelist();assert len(names)==len(set(names))==321
    assert sum(x.file_size for x in z.infolist())==13404936
    for info in z.infolist():
        name=info.filename
        assert not name.startswith("/") and "\\" not in name and all(x not in ("",".","..") for x in name.split("/"))
        assert not info.is_dir() and not info.flag_bits&1
        b=z.read(info);p=root/name
        if stat.S_ISLNK(info.external_attr>>16):
            assert name=="path_arena/link-to-bank" and p.is_symlink() and p.resolve().is_relative_to(root)
            assert os.readlink(p).encode()==b;symlinks.append(dict(name=name,target=b.decode()))
        else:
            assert stat.S_ISREG(info.external_attr>>16) and read(p,8388608)==b
        words[name]=b;ids[name]=ident(b)
assert len(symlinks)==1
index=json.loads(words["OUTPUT_INDEX.json"]);terminal=json.loads(words["TERMINAL.private.json"])
assert set(index["files"])|{"OUTPUT_INDEX.json","TERMINAL.private.json"}==set(words)
assert index["file_count"]==len(index["files"])==319
for name,item in index["files"].items():check(words[name],item)
check(words["OUTPUT_INDEX.json"],terminal["index"]);check(words["QUALIFICATION_CONTENT.json"],terminal["content"])
check(words["TERMINAL.private.json"],receipt["terminal"])
assert terminal["passed"] is True and terminal["checks"]==14
assert "FINALIZATION_FAILURE.private.json" not in words and "FIRST_FAILURE.traceback.original.txt" not in words
names=set();dirs=[]
for parent,children,files in os.walk(root,followlinks=False):
    dirs.append(Path(parent).relative_to(root).as_posix())
    for n in children+files:
        p=Path(parent)/n
        if not p.is_dir() or p.is_symlink():names.add(p.relative_to(root).as_posix())
assert names==set(words) and sorted(dirs)==index["directory_names"]
report=json.loads(words["QUALIFICATION_CONTENT.json"])
assert report["passed"] is True and report["error"] is None and report["checks"]==14 and len(report["results"])==14 and len(report["rejections"])==20
assert words["SOURCE_BEFORE.json"]==words["SOURCE_AFTER.json"]
before=json.loads(words["SOURCE_BEFORE.json"])
assert len(before)==39
source_root=Path(spec["source_root"])
for name,item in before.items():
    check(words["source/"+name],item);assert read(source_root/name,262144)==words["source/"+name]
checks=[]
for row in report["results"]:
    assert row["passed"] is True
    check(words[row["original"]["name"]],row["original"])
    case=json.loads(words[row["original"]["name"]]);assert case["passed"] is True
    checks.append(dict(name=row["name"],original=row["original"],content_keys=sorted(case),passed=True))
rejections=[]
for row in report["rejections"]:
    assert row["expected_rejection"] is True and row["type"]=="ValueError"
    name=row["traceback"]["name"];check(words[name],row["traceback"])
    text=words[name].decode();assert "Traceback" in text and "ValueError:" in text
    assert "rejections/"+row["name"]+".input.json" in words
    rejections.append(dict(name=row["name"],last_line=text.rstrip().splitlines()[-1]))
assert report["actual_eval_CLI_integration_qualified"] is False and report["ML_imported"] is False
result=dict(schema="fixed-eval-reader-qualification-root-collection-v1",passed=True,archive=archive_id,members=321,original_bytes=13404936,index_members=319,all_CRC_SHA_namespace_current_raw_verified=True,all39_sources_current_before_after_identical=True,checks=checks,rejections=rejections,symlinks=symlinks,actual_eval_or_model_or_qualification_reexecuted=False,scope="Full original integrity and declared14 synthetic wiring groups; no real evaluation CLI or model replay",native_job=status["job_id"],native_exit=0,expected_injected_stderr_exact=True)
out.mkdir(mode=0o700);written={}
payload={"ROOT_COLLECTION_SOURCE.py":spec["source"].encode(),"ROOT_COLLECTION.json":(json.dumps(result,sort_keys=True,indent=2)+"\n").encode(),"ALL_MEMBER_IDENTITIES.json":(json.dumps(ids,sort_keys=True,indent=2)+"\n").encode(),"NATIVE_STATUS.observed.json":(json.dumps(status,sort_keys=True,indent=2)+"\n").encode(),"NATIVE_STDOUT.original.txt":logs["stdout"]["text"].encode(),"NATIVE_STDERR.original.txt":logs["stderr"]["text"].encode()}
for name,b in payload.items():
    with (out/name).open("xb") as f:
        assert f.write(b)==len(b);f.flush();os.fsync(f.fileno())
    assert read(out/name)==b;written[name]=ident(b)
print(json.dumps(dict(passed=True,members=321,groups=14,rejections=20,files=written),sort_keys=True))
