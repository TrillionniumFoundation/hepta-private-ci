import ast,hashlib,importlib.metadata,json,os,platform,re,sys,time,traceback,zipfile
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v3")
PRIOR=Path("/home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v2")
JOB=os.environ.get("HEPTA_RUNTIME_JOB_ID")
def check():
    if time.monotonic()-START>75: raise TimeoutError("Static-only preparation deadline")
def sha(raw): return hashlib.sha256(raw).hexdigest()
def encode(value): return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def write(path,raw):
    check();path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb",buffering=0) as stream:
        view=memoryview(raw)
        while view:
            count=stream.write(view)
            if not count: raise OSError("Non-progressing static write")
            view=view[count:]
        os.fsync(stream.fileno())
    if path.read_bytes()!=raw: raise OSError("Static write readback differs")
def identity(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":sha(raw)}
def apply_delta(old,lines):
    out=[];pos=0;i=0
    while i<len(lines):
        match=re.fullmatch(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n",lines[i])
        if not match: raise ValueError("Malformed exact static diff header")
        a,ac,b,bc=map(int,match.groups());start=a-1 if ac else a
        if start<pos: raise ValueError("Overlapping static diff")
        out.extend(old[pos:start]);pos=start;i+=1;na=nb=0
        while i<len(lines) and not lines[i].startswith("@@ "):
            tag,body=lines[i][0],lines[i][1:]
            if tag in (" ","-"):
                if pos>=len(old) or old[pos]!=body: raise ValueError("Static diff does not match original")
                pos+=1;na+=1
            if tag in (" ","+"): out.append(body);nb+=1
            if tag not in (" ","-","+"): raise ValueError("Unknown static diff line")
            i+=1
        if (na,nb)!=(ac,bc): raise ValueError("Static hunk lengths differ")
    out.extend(old[pos:]);return "".join(out)
payload_raw=sys.stdin.buffer.read((2<<20)+1)
if len(payload_raw)>2<<20: raise ValueError("Static input cap")
payload=json.loads(payload_raw)
ROOT.mkdir(parents=False,exist_ok=False)
write(ROOT/"STATIC_INPUT.json",payload_raw)
errors=[];rows=[];asts=[];same=[];closure_rows=[]
try:
    files=payload["files"];mf=json.loads(files["SOURCE_MANIFEST.json"])
    if sha(files["SOURCE_MANIFEST.json"].encode())!=payload["source_manifest_sha256"]:raise ValueError("New source identity")
    if set(files)!=set(mf["files"])|{"SOURCE_MANIFEST.json"}:raise ValueError("New source members")
    old_mf_raw=(PRIOR/"source/SOURCE_MANIFEST.json").read_bytes()
    if sha(old_mf_raw)!="c0717866a4927851fc741f32d57443da53e2be7ef1909dbd9575c26a70c2dfd3":raise ValueError("Original v2 source changed")
    old_mf=json.loads(old_mf_raw)
    for name,item in old_mf["files"].items():
        check()
        if identity(PRIOR/"source"/name)!=item:raise ValueError("Original v2 member changed:"+name)
    for name,text in files.items():
        check();path=Path(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix()!=name:raise ValueError("Unsafe source member")
        raw=text.encode()
        if name!="SOURCE_MANIFEST.json" and {"bytes":len(raw),"sha256":sha(raw)}!=mf["files"][name]:raise ValueError("New member differs")
        write(ROOT/"source"/name,raw);rows.append({"path":name,**identity(ROOT/"source"/name)})
        if name in old_mf["files"] and raw==(PRIOR/"source"/name).read_bytes():same.append(name)
        if name.endswith(".py"):
            node=ast.parse(text,filename=name);compile(node,name,"exec");asts.append("source/"+name)
        elif name.endswith(".json"):json.loads(text)
    if set(same)!=set(payload["unchanged_members"]):raise ValueError("Unchanged member set differs")
    binding=json.loads(files["UPSTREAM_BINDING.json"])
    for item in binding["closure_members"]:
        check();name=item["closure_path"];path=PRIOR/"closure"/name
        raw=path.read_bytes()
        if {"bytes":len(raw),"sha256":sha(raw)}!={"bytes":item["bytes"],"sha256":item["sha256"]}:raise ValueError("Closure source differs:"+name)
        write(ROOT/"closure"/name,raw);closure_rows.append({"path":name,"bytes":len(raw),"sha256":sha(raw)})
        if name.endswith(".py"):
            node=ast.parse(raw.decode(),filename=name);compile(node,name,"exec");asts.append("closure/"+name)
    patch=payload["minimal_patch"];chunks={};lines=patch.splitlines(keepends=True);i=0
    while i<len(lines):
        if not lines[i].startswith("--- ") or i+1>=len(lines) or not lines[i+1].startswith("+++ b/"):raise ValueError("Malformed static file diff")
        name=lines[i+1][6:].rstrip("\n");i+=2;start=i
        while i<len(lines) and not lines[i].startswith("--- "):i+=1
        chunks[name]=lines[start:i]
    changed={name for name,text in files.items() if not (PRIOR/"source"/name).exists() or (PRIOR/"source"/name).read_bytes()!=text.encode()}
    if set(chunks)!=changed:raise ValueError("Exact changed-file coverage differs")
    for name,lines in chunks.items():
        prior=(PRIOR/"source"/name).read_text() if (PRIOR/"source"/name).exists() else ""
        if apply_delta(prior.splitlines(keepends=True),lines)!=files[name]:raise ValueError("Patch reconstruction differs:"+name)
    old_protocol=json.loads((PRIOR/"source/PROTOCOL.json").read_bytes());new_protocol=json.loads(files["PROTOCOL.json"])
    equal_fields=["science","qualification","scientific_stage","fees","resources"]
    if any(old_protocol[name]!=new_protocol[name] for name in equal_fields):raise ValueError("Scientific protocol changed")
    class RemoveTiming(ast.NodeTransformer):
        def visit_Import(self,node):
            node.names=[x for x in node.names if x.name!="time"]
            return node if node.names else None
        def visit_Assign(self,node):
            if len(node.targets)==1 and isinstance(node.targets[0],ast.Tuple) and [getattr(x,"id",None) for x in node.targets[0].elts]==["call_wall","call_cpu"]:return None
            return self.generic_visit(node)
        def visit_Call(self,node):
            node=self.generic_visit(node)
            if isinstance(node.func,ast.Attribute) and node.func.attr=="capture":
                node.keywords=[x for x in node.keywords if x.arg!="completed_call"]
            return node
    old_tree=ast.parse((PRIOR/"source/fg_engine.py").read_text());new_tree=ast.parse(files["fg_engine.py"])
    if ast.dump(old_tree,include_attributes=False)!=ast.dump(RemoveTiming().visit(new_tree),include_attributes=False):raise ValueError("Engine changed beyond return diagnostics")
    write(ROOT/"MINIMAL_V2_TO_V3.patch",patch.encode())
    for name,text in payload["evidence"].items():write(ROOT/"evidence"/name,text.encode())
    env={"python_executable":sys.executable,"python_version":sys.version,"implementation":platform.python_implementation(),
        "python_executable_sha256":sha(Path(sys.executable).read_bytes()),"numpy":importlib.metadata.version("numpy"),
        "runtime_job":JOB,"affinity":sorted(os.sched_getaffinity(0)),"source_manifest_sha256":payload["source_manifest_sha256"],
        "executor_manifest_sha256":payload["executor_manifest_sha256"],"candidate_imports":0}
    write(ROOT/"ENVIRONMENT_STATIC.json",encode(env))
    result={"schema":"full885.retention-v3.static-preparation.v1","passed":True,"runtime_job":JOB,
        "source_manifest_sha256":payload["source_manifest_sha256"],"executor_manifest_sha256":payload["executor_manifest_sha256"],
        "source_files":rows,"closure_files":closure_rows,"ast_compile_only":asts,"unchanged_members":sorted(same),
        "engine_except_return_diagnostics_AST_equal":True,"scientific_protocol_equal_fields":equal_fields,
        "exact_patch_members":sorted(changed),"candidate_imports":0,"storage_cases":0,"model_calls":0,"old_array_reads":0,
        "wall_before_finalization":time.monotonic()-START}
    write(ROOT/"STATIC_RECEIPT.json",encode(result))
except BaseException as error:
    errors.append({"error":repr(error),"traceback":traceback.format_exc()})
    try:write(ROOT/"STATIC_FAILURE.json",encode(errors))
    except BaseException as nested:errors.append({"finalization_error":repr(nested)})
finally:
    if JOB!=os.environ.get("HEPTA_RUNTIME_JOB_ID"):errors.append({"error":"Runtime job identity changed"})
    try:
        members={str(p.relative_to(ROOT)):identity(p) for p in sorted(ROOT.rglob("*")) if p.is_file()}
        write(ROOT/"FILE_MANIFEST.json",encode({"files":members,"errors":errors}))
    except BaseException as error:errors.append({"manifest_error":repr(error)})
    archive=ROOT.with_name(ROOT.name+".static.original.zip")
    try:
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED) as bundle:
            for p in sorted(ROOT.rglob("*")):
                if p.is_file():bundle.write(p,p.relative_to(ROOT).as_posix())
        with zipfile.ZipFile(archive) as bundle:
            if bundle.testzip() is not None:raise ValueError("Static archive CRC failed")
        write(ROOT/"ARCHIVE_RECEIPT.json",encode({"path":str(archive),**identity(archive)}))
    except BaseException as error:errors.append({"archive_error":repr(error)})
    print(json.dumps({"passed":not errors,"root":str(ROOT),"runtime_job":JOB,"source":payload["source_manifest_sha256"],
        "executor":payload["executor_manifest_sha256"],"source_files":len(rows),"closure_files":len(closure_rows),
        "ast_compile_only":len(asts),"errors":errors,"wall":time.monotonic()-START},sort_keys=True),flush=True)
sys.exit(1 if errors else 0)
