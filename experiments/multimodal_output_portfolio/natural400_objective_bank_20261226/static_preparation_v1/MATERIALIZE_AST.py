import ast, hashlib, json, os, pathlib, sys, time
started=time.monotonic()
data=json.load(sys.stdin)
root=pathlib.Path(data["root"])
root.mkdir(exist_ok=False)
manifest={}
try:
    for name,text in data["files"].items():
        relative=pathlib.PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative)!=name:
            raise ValueError("noncanonical member")
        path=root/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        raw=text.encode("utf-8")
        with path.open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if path.read_bytes()!=raw:raise ValueError("write mismatch")
        manifest[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    asts=[]
    for name,text in data["files"].items():
        if name.endswith(".py"):
            ast.parse(text,filename=name)
            asts.append(name)
    result={"passed":True,"scope":"materialize and AST only; no source import or numerical execution",
            "root":str(root),"files":manifest,"ast_files":asts,
            "source_imports":0,"model_calls":0,"codec_calls":0,
            "wall_seconds":time.monotonic()-started}
except BaseException as e:
    result={"passed":False,"error_type":type(e).__name__,"error":str(e),
            "root":str(root),"files":manifest,"wall_seconds":time.monotonic()-started}
    (root/"STATIC_PREPARATION.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result),flush=True)
    raise
(root/"STATIC_PREPARATION.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result),flush=True)
