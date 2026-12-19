"""Read the one frozen B lock artifact; never execute its archived contents."""
import hashlib,io,json,math,os,stat,sys,tempfile,urllib.request,urllib.parse,zipfile
from pathlib import Path,PurePosixPath

def require(value,message):
    if not value: raise ValueError(message)
def ident(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def save(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream: stream.write(raw)
def js(value):
    return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(rows):
        out={}
        for key,value in rows:
            require(key not in out,"duplicate JSON key")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

request=parse(sys.stdin.read())
metadata=request["git"]
require(metadata["source_commit"]=="d7d93a4ea8d5cb405f215856e139cf11f1d1483e"
    and metadata["source_tree"]=="6deb4ba7a5f0326f93de221c52fb9a5135ca2224"
    and metadata["git_tree_entries"]==12729 and metadata["truncated"] is False
    and len(metadata["files"])==247,"fixed actual Git metadata differs")
root=Path(tempfile.mkdtemp(prefix="hepta-owner-rpc-lock-readback-fadf-")).resolve()
os.chmod(root,0o700)
save(root/"reader.py",request["reader"].encode())
save(root/"SOURCE_GIT_INPUT.json",js(metadata))
print(json.dumps(dict(status="started",output=str(root))),flush=True)
try:
    url=request["url"]
    require(urllib.parse.urlsplit(url).scheme=="https","artifact URL must use HTTPS")
    # The connector supplies the signed artifact URL. No Authorization header,
    # credential or account query is used, including on HTTP redirects.
    with urllib.request.urlopen(url,timeout=60) as response:
        raw=response.read(802837+1)
    require(len(raw)==802837 and hashlib.sha256(raw).hexdigest()
        =="c2a8deff446d5a8d96c624bd92c0d8a80c67e5423a9c7f2e45b92819cd4be4ef",
        "fixed original ZIP identity differs")
    save(root/"ORIGINAL.zip",raw)
    archive=zipfile.ZipFile(io.BytesIO(raw))
    infos=archive.infolist()
    require(len(infos)==274 and sum(x.file_size for x in infos)<=32*1024*1024,
        "archive member count or expansion bound differs")
    files={}
    for entry in infos:
        name=entry.filename
        path=PurePosixPath(name)
        require(name not in files and not entry.is_dir() and not path.is_absolute()
            and ".." not in path.parts and path.as_posix()==name and "\\" not in name
            and not entry.flag_bits&1 and not stat.S_ISLNK(entry.external_attr>>16),
            "unsafe or duplicate ZIP member")
        files[name]=archive.read(entry)
    manifest=parse(files["MANIFEST.json"])
    require(len(manifest)==273 and set(manifest)==set(files)-{"MANIFEST.json"},
        "manifest is not the complete original file set")
    for name,item in manifest.items():
        require(type(item["bytes"]) is int and item["bytes"]==len(files[name])
            and item["sha256"]==hashlib.sha256(files[name]).hexdigest(),
            "manifest identity differs: "+name)
    source=parse(files["SOURCE.json"])
    require(source["commit"]==metadata["source_commit"] and source["tree"]==metadata["source_tree"]
        and source["product"]=="9e0ccd802e425e369934ac583b84117850eb8002"
        and set(source["files"])==set(metadata["files"]),"source header or denominator differs")
    retained={name[len("SOURCE_BEFORE/"):] for name in files if name.startswith("SOURCE_BEFORE/")}
    require(retained==set(metadata["files"]),"raw source set differs from actual Git")
    compared=[]
    for path,pin in sorted(metadata["files"].items()):
        raw_source=files["SOURCE_BEFORE/"+path]
        actual=ident(raw_source)
        original=source["files"][path]
        require(pin["mode"] in ["100644","100755"] and actual["git_blob"]==pin["git_blob"]
            and actual["bytes"]==pin["bytes"]==original["bytes"]
            and actual["sha256"]==original["sha256"],"raw source differs from Git: "+path)
        compared.append(dict(path=path,mode=pin["mode"],**actual))
    expected=[
        ("just-version",["just","--version"]),
        ("bazel-version",["bazel","--version"]),
        ("source-fmt",["just","fmt","--check","--base","a468dec1a7b91e39c82b82f989c292853ce87294"]),
        ("bazel-lock-update",["just","bazel-lock-update"]),
        ("bazel-lock-check",["just","bazel-lock-check"]),
        ("new-binary-query",["bazel","query","//codex-rs/hepta-agentd:hepta-dev-memory-owner","--output=label"]),
        ("diff-check",["git","diff","--check"]),
    ]
    execution=parse(files["EXECUTION.json"])
    require(execution["status"]=="completed" and execution["original_error"] is None
        and execution["preservation_errors"]==[] and execution["native_tests_run"] is False
        and execution["model_evaluation_run"] is False and len(execution["commands"])==7,
        "original execution was incomplete")
    for (name,argv),command in zip(expected,execution["commands"]):
        require(command["name"]==name and command["argv"]==argv and command["exit_code"]==0
            and command==parse(files["logs/"+name+".json"]),"command completion differs")
        intent=parse(files["logs/"+name+".intent.json"])
        require(intent["name"]==name and intent["argv"]==argv and intent["cwd"],
            "command intent differs")
        require(all(type(command[key]) in [int,float] and math.isfinite(command[key])
            and command[key]>=0 for key in ["wall_seconds","child_cpu_seconds"]),"invalid command measurement")
        require("logs/"+name+".log" in files,"complete command log absent")
    original_lock=files["SOURCE_BEFORE/MODULE.bazel.lock"]
    generated_lock=files["MODULE.bazel.lock"]
    unchanged=original_lock==generated_lock
    if unchanged:
        require(files["SOURCE_DIFF.patch"]==b"" and files["SOURCE_STATUS.txt"]==b"",
            "unchanged lock has a dirty final source")
    else:
        require(files["SOURCE_STATUS.txt"].decode().splitlines()==[" M MODULE.bazel.lock"],
            "generated lock scope differs")
    for name in ["MODULE.bazel.lock","EXECUTION.json","SOURCE_DIFF.patch","SOURCE_STATUS.txt"]:
        save(root/name,files[name])
    result=dict(status="passed",run=46677692318,job=142750022470,artifact=15505085622,
        original_zip=ident(raw),archive_members=len(infos),manifest_files=len(manifest),
        source_commit=source["commit"],source_tree=source["tree"],product_source=source["product"],
        compared_source_count=len(compared),compared_sources=compared,
        git_tree_entries=metadata["git_tree_entries"],tree_truncated=False,
        source_metadata=ident(js(metadata)),commands=execution["commands"],
        original_lock=ident(original_lock),generated_lock=ident(generated_lock),
        lock_unchanged=unchanged,source_diff=ident(files["SOURCE_DIFF.patch"]),
        native_or_model_or_archive_code_execution=False,
        reader=ident(request["reader"].encode()),
        cost_scope="Historical child-command CPU and wrapper wall only; not total host or learning work.")
    save(root/"READBACK.json",js(result))
    print(json.dumps(dict(status="passed",output=str(root),original_zip=result["original_zip"],
        compared_sources=len(compared),manifest_files=len(manifest),
        lock_unchanged=unchanged,generated_lock=result["generated_lock"])),flush=True)
except BaseException as error:
    save(root/"READBACK_FAILURE.json",js(dict(status="failed",type=type(error).__name__,message=str(error))))
    print(json.dumps(dict(status="failed",output=str(root),type=type(error).__name__)),flush=True)
    raise
