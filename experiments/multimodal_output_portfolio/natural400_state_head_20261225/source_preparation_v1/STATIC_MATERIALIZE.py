import ast,hashlib,json,os,pathlib,sys,time,traceback
started=time.monotonic()
root=pathlib.Path("/home/qian-qi/work/ndu-natural400-composition-29c21622-20261225-v1")
raw=sys.stdin.buffer.read((1<<20)+1)
if len(raw)>1<<20:raise ValueError("Fixed static packet cap")
if hashlib.sha256(raw).hexdigest()!="8aef93b84ecb66287e5d95019836c908c5fd0a137a118ee8e72180c3572a90d4":
    raise ValueError("Exact immutable source packet required")
os.umask(0o077);root.mkdir(parents=True,exist_ok=False)
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        p=0
        while p<len(data):
            n=os.write(fd,memoryview(data)[p:])
            if not 0<n<=len(data)-p:raise OSError("Invalid static write progress")
            p+=n
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=data:raise OSError("Static written bytes differ")
def rec(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
save(root/"SOURCE_PACKET.original.json",raw)
rows={};parsed=[];trees={};failure=None;packet=None;checks={}
try:
    packet=json.loads(raw)
    if packet.get("scientific_execution") is not False:raise ValueError("Source-only packet")
    if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):raise ValueError("Unexpected NumPy import")
    for group,prefix,mf,pin in (
       ("science_files","source","SOURCE_MANIFEST.json","science_manifest"),
       ("executor_files","source/execution","EXECUTOR_MANIFEST.json","executor_manifest")):
        files=packet[group]
        if rec(files[mf].encode())["sha256"]!=packet[pin]:raise ValueError("Manifest differs")
        expected=json.loads(files[mf])["files"]
        if set(files)!=set(expected)|{mf}:raise ValueError("Complete packet map differs")
        for name,text in files.items():
            if "/" in name or name in (".","..") or not isinstance(text,str):raise ValueError("Flat source path")
            data=text.encode()
            if name!=mf and rec(data)!=expected[name]:raise ValueError("Member SHA differs")
            path=root/prefix/name;save(path,data);rows[prefix+"/"+name]=rec(data)
    for name,row in rows.items():
        path=root/name
        if path.suffix==".py":
            text=path.read_text()
            tree=ast.parse(text,filename=name)
            compile(tree,name,"exec",dont_inherit=True,optimize=0)
            parsed.append(name);trees[name]=tree
        elif path.suffix==".json":json.loads(path.read_bytes())
    run_text=(root/"source/RUN_FIRST_QUALIFICATION.md").read_text()
    if "science ZIP96MiB、outer ZIP192MiB" not in run_text or "ZIP125MiB" in run_text or "ZIP64MiB" in run_text:
        raise ValueError("Archive clause differs")
    protocol=json.loads((root/"source/PROTOCOL.json").read_bytes())
    plan=json.loads((root/"source/execution/PLAN_FIXED.json").read_bytes())
    if len(protocol["case_names"])!=10 or len(set(protocol["case_names"]))!=10:
        raise ValueError("Static fixed case list differs")
    if protocol["case_names"]!=plan["case_names"] or protocol["resources"]!=plan["resources"]:
        raise ValueError("Static plan/protocol disagree")
    if protocol["expected_actual_counts_on_complete_success"]!=plan["expected_actual_counts"]:
        raise ValueError("Static count declarations disagree")
    if plan["source_manifest"]!=packet["science_manifest"]:raise ValueError("Plan source differs")
    for name,wanted in protocol["original_modules_unchanged"].items():
        if rows["source/"+name]!=wanted:raise ValueError("Original module changed")
    fragment=(root/"source/HEAD_ARITHMETIC.txt").read_bytes()
    if rec(fragment)!={k:protocol["actual_head_arithmetic_fragment"][k] for k in ("bytes","sha256")}:
        raise ValueError("Original arithmetic fragment differs")
    for name in ("natural400_heads.py","natural400_composed.py"):
        if (root/"source"/name).read_bytes().count(fragment)!=1:
            raise ValueError("Original arithmetic fragment is not unique in "+name)
    literals={}
    for node in trees["source/qualify_composition.py"].body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            key=node.targets[0].id
            if key in ("POSITIVE_NAMES","REFUSAL_NAMES","EXPECTED"):literals[key]=ast.literal_eval(node.value)
    if list(literals["POSITIVE_NAMES"]+literals["REFUSAL_NAMES"])!=protocol["case_names"]:
        raise ValueError("Actual qualifier literal case order differs")
    actual_plan={}
    for phase,operations in literals["EXPECTED"].items():
        failed=phase in ("legacy_refusal","rejection")
        for name,n in operations.items():
            actual_plan[phase+":"+name]={"requested":n,"attempted":n,"returned":0 if failed else n,"failed":n if failed else 0}
    if actual_plan!=plan["expected_actual_counts"]["calls"]:raise ValueError("Qualifier count literals differ")
    local={name[:-3] for name in packet["science_files"] if name.endswith(".py")}
    unresolved={}
    for name,tree in trees.items():
        imports=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):imports.update(x.name.split(".")[0] for x in node.names)
            elif isinstance(node,ast.ImportFrom) and node.module:imports.add(node.module.split(".")[0])
        missing=imports-local-set(sys.stdlib_module_names)-{"numpy"}
        if missing:unresolved[name]=sorted(missing)
    if unresolved:raise ValueError("Unresolved source import closure: "+repr(unresolved))
    checks={"all_members_sha":True,"all_python_ast_compile_without_execution":True,
        "protocol_plan_qualifier_literal_matrix_equal":True,"original_three_modules_equal":True,
        "literal_head_arithmetic_unique_and_equal":True,"source_import_closure_complete":True,
        "source_member_count":len(packet["science_files"]),"executor_member_count":len(packet["executor_files"]),
        "fixed_cases_declared":10,"planned_api_attempts":sum(x["attempted"] for x in actual_plan.values())}
    if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):raise ValueError("Unexpected numerical import")
except BaseException as e:
    failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    save(root/"STATIC_FAILURE.json",(json.dumps(failure,indent=2)+"\n").encode())
result={"schema":"hepta.natural400.composition-static-preparation.v1","passed":failure is None,
    "packet":rec(raw),"source_manifest":None if packet is None else packet.get("science_manifest"),
    "executor_manifest":None if packet is None else packet.get("executor_manifest"),"files":rows,
    "checks":checks,"python_ast_compile_only":parsed,"scientific_imports":0,"numeric_qualification_calls":0,
    "model_calls":0,"parameter_updates":0,"actual_runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
    "wall_seconds":time.monotonic()-started,"error":failure}
save(root/"STATIC_PREPARATION.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps({"passed":result["passed"],"files":len(rows),"compiled_without_execution":len(parsed),
  "source_manifest":result["source_manifest"],"executor_manifest":result["executor_manifest"],
  "scientific_calls":0,"wall_seconds":result["wall_seconds"]},sort_keys=True))
sys.exit(0 if failure is None else 1)
