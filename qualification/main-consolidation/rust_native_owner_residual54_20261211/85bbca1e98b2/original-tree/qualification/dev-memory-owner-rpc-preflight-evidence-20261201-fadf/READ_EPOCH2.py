"""Inspect only the two fixed failed B preflight artifacts; execute no archived code."""
import gzip, hashlib, io, json, os, stat, sys, tempfile, urllib.parse, urllib.request, zipfile
from pathlib import Path, PurePosixPath

def require(value, message):
    if not value: raise ValueError(message)
def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())
def parse(raw):
    def pairs(rows):
        result={}
        for key,value in rows:
            require(key not in result,"duplicate JSON key")
            result[key]=value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def save(path,raw):
    with path.open("xb") as stream: stream.write(raw)
def js(value):
    return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()

data=parse(sys.stdin.read())
meta=data["git"]
require(meta["source_commit"]=="e4bf91b21e212c2a5f8ac2b6ab5ec480860bb55d" and
        meta["source_tree"]=="837bc534a0c3cfdf5aba667438246df00eb5141e" and
        meta["git_tree_entries"]==12732 and meta["truncated"] is False and
        len(meta["files"])==159,"fixed source metadata")
root=Path(tempfile.mkdtemp(prefix="hepta-owner-rpc-preflight-readback-fadf-")).resolve()
os.chmod(root,0o700)
save(root/"SOURCE_GIT_INPUT.json",js(meta))
save(root/"reader.py",data["reader"].encode())
fixed = [
    (15509897339,142789886419,949093,"7fe3dccfaf7e49b42758267b84fdeed6bc6220bb13662765eb4fead0a8a0a992"),
    (15508503842,142789885814,949171,"d9c23c53650d4d4791ccee627ddee77838b473bac0970699b36933186e027014"),
]
require([tuple(row[key] for key in ("id","job","bytes","sha256")) for row in data["artifacts"]]==fixed,
        "exact failed artifacts differ")
results=[]
for row in data["artifacts"]:
    folder=root/str(row["id"])
    folder.mkdir(mode=0o700)
    try:
        require(urllib.parse.urlsplit(row["url"]).scheme=="https","HTTPS only")
        with urllib.request.urlopen(row["url"],timeout=60) as response:
            raw=response.read(row["bytes"]+1)
        require(len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"],"fixed ZIP bytes")
        save(folder/"ORIGINAL.zip",raw)
        archive=zipfile.ZipFile(io.BytesIO(raw))
        infos=archive.infolist()
        require(len(infos)==174 and sum(item.file_size for item in infos)<=32*1024*1024,"archive bound")
        files={}
        for item in infos:
            name=item.filename
            path=PurePosixPath(name)
            require(name not in files and not item.is_dir() and not path.is_absolute() and
                    ".." not in path.parts and path.as_posix()==name and "\\" not in name and
                    not item.flag_bits&1 and not stat.S_ISLNK(item.external_attr>>16),"archive name")
            files[name]=archive.read(item)
        prefix="dev-memory-owner-rpc-native/"
        require(all(name.startswith(prefix) or name=="owner-tmp-controls.log" for name in files),"outer scope")
        inner={name[len(prefix):]:value for name,value in files.items() if name.startswith(prefix)}
        manifest=parse(inner["MANIFEST.json"])
        require(len(manifest)==172 and set(manifest)==set(inner)-{"MANIFEST.json"},"manifest denominator")
        for name,pin in manifest.items():
            require(type(pin["bytes"]) is int and len(inner[name])==pin["bytes"] and
                    hashlib.sha256(inner[name]).hexdigest()==pin["sha256"],"manifest identity "+name)
        source=parse(inner["SOURCE.json"])
        require(source["commit"]==meta["source_commit"] and source["tree"]==meta["source_tree"] and
                source["product_source"]=="8c2aff140e7d5bdffe1aaa4f497669e5ad263d69" and
                set(source["files"])==set(meta["files"]),"source header and denominator")
        retained={name[len("SOURCE_BEFORE/"):] for name in inner if name.startswith("SOURCE_BEFORE/")}
        require(retained==set(meta["files"]),"retained source denominator")
        compared=[]
        for name,pin in sorted(meta["files"].items()):
            actual=identity(inner["SOURCE_BEFORE/"+name])
            require(pin["mode"] in ["100644","100755"] and actual["git_blob"]==pin["git_blob"] and
                    actual["bytes"]==pin["bytes"] and actual["sha256"]==source["files"][name],"Git source identity "+name)
            compared.append(dict(path=name,mode=pin["mode"],**actual))
        execution=parse(inner["EXECUTION.json"])
        require(execution["status"]=="incomplete" and execution["preservation_errors"]==[] and
                execution["original_exception"]["type"]=="ValueError" and
                execution["original_exception"]["message"]=="source format preflight","original failed gate")
        require(len(execution["commands"])==1,"unexpected later command")
        command=execution["commands"][0]
        argv=["just","fmt","--check","--base","a468dec1a7b91e39c82b82f989c292853ce87294"]
        require(command["name"]=="preflight-format" and command["argv"]==argv and command["exit_code"]==1 and
                command==parse(inner["logs/preflight-format.json"]),"original command")
        intent=parse(inner["logs/preflight-format.intent.json"])
        require(intent["name"]=="preflight-format" and intent["argv"]==argv,"original intent")
        require(b"codex-rs/hepta-agentd/BUILD.bazel # reformat" in inner["logs/preflight-format.log"] and
                b"Formatting failed: Bazel/Starlark" in inner["logs/preflight-format.log"],"actual failure message")
        require(inner["FINAL_DIFF.patch"]==b"" and inner["INDEX_DIFF.patch"]==b"" and
                parse(inner["CHANGED_PATHS.json"])==[],"no product source change")
        tmp=parse(inner["TEMP_ROOT.json"])
        require(tmp["cleaned"] is True and tmp["root_exists"] is False and tmp["cleanup_error"] is None,
                "original temporary cleanup did not complete")
        require(inner["TEMP_CONTROLS.log"]==files["owner-tmp-controls.log"] and
                b"Ran 8 tests" in inner["TEMP_CONTROLS.log"] and inner["TEMP_CONTROLS.log"].rstrip().endswith(b"OK"),
                "original helper controls")
        report=dict(status="passed",meaning="Original failure bytes and cause verified; qualification remains failed",
            artifact=row["id"],run=46688687469,job=row["job"],original_zip=identity(raw),
            manifest_files=len(manifest),archive_members=len(infos),source_commit=source["commit"],
            source_tree=source["tree"],source_files=compared,source_count=len(compared),command=command,
            execution_status=execution["status"],original_exception=execution["original_exception"],
            temporary_root=tmp,native_tests_executed=0,cross_uid_parent_executed=0,
            source_change=False,archive_code_execution=False)
        for name in ["EXECUTION.json","TEMP_ROOT.json","logs/preflight-format.log"]:
            save(folder/Path(name).name,inner[name])
        report_raw=js(report)
        save(folder/"READBACK.json",report_raw)
        packed=gzip.compress(report_raw,compresslevel=9,mtime=0)
        require(gzip.decompress(packed)==report_raw,"readback gzip")
        save(folder/"READBACK.json.gz",packed)
        results.append(dict(artifact=row["id"],path=str(folder),original_zip=identity(raw),
                            readback=identity(report_raw),readback_gzip=identity(packed),
                            manifest_files=len(manifest),source_files=len(compared)))
    except BaseException as error:
        save(folder/"FAILURE.json",js(dict(type=type(error).__name__,message=str(error))))
        raise
print(json.dumps(dict(status="passed",output=str(root),artifacts=results,archive_code_execution=False)))
