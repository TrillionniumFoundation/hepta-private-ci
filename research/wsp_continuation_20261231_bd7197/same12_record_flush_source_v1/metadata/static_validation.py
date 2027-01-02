import ast, copy, hashlib, json, os, pathlib, resource, signal, sys, time
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
signal.signal(signal.SIGALRM,lambda s,f:os._exit(124)); signal.alarm(10)
root=pathlib.Path(sys.argv[1])
data=json.load(sys.stdin)
started=time.monotonic_ns()
def sha(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write_once(p,raw):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view); assert n>0; view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    assert p.read_bytes()==raw
class RemoveObservation(ast.NodeTransformer):
    def visit_ImportFrom(self,n):
        return None if n.module=="phase_metrics" else n
    def visit_With(self,n):
        if (len(n.items)==1 and n.items[0].optional_vars is None
            and isinstance(n.items[0].context_expr,ast.Call)
            and isinstance(n.items[0].context_expr.func,ast.Name)
            and n.items[0].context_expr.func.id=="phase"):
            body=[]
            for item in n.body:
                v=self.visit(item)
                body.extend(v if isinstance(v,list) else [v] if v is not None else [])
            return body
        return self.generic_visit(n)
    def visit_Assign(self,n):
        if (len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
            and n.targets[0].id=="metrics"):
            assert ast.dump(n.value)=="Attribute(value=Name(id='evidence', ctx=Load()), attr='metrics', ctx=Load())"
            return None
        return self.generic_visit(n)
    def visit_FunctionDef(self,n):
        if n.name=="run":
            positions=[i for i,a in enumerate(n.args.kwonlyargs) if a.arg=="metrics"]
            for i in reversed(positions):
                assert isinstance(n.args.kw_defaults[i],ast.Constant) and n.args.kw_defaults[i].value is None
                del n.args.kwonlyargs[i]; del n.args.kw_defaults[i]
        return self.generic_visit(n)
    def visit_Call(self,n):
        if (isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name)
            and n.func.value.id=="BP" and n.func.attr=="run"):
            n.keywords=[k for k in n.keywords if k.arg!="metrics"]
        return self.generic_visit(n)
report={"schema":"hepta.same12.record-flush-static-validation.v1",
        "source_ast_compile_only":True,"task_imports":0,"target_calls":0,"numeric_tests":0,
        "files":{},"normalized_math":{}}
for name,source in data["new"].items():
    raw=source.encode("utf-8")
    p=root/"candidate"/name
    write_once(p,raw)
    tree=ast.parse(raw,filename=name)
    compile(tree,name,"exec")
    report["files"][name]=sha(raw)
for name in ("source/bp_phase.py","source/science.py"):
    old=ast.parse(data["old"][name])
    new=RemoveObservation().visit(ast.parse(data["new"][name]))
    assert ast.dump(old,include_attributes=False)==ast.dump(new,include_attributes=False),name
    report["normalized_math"][name]="EXACT_AST_AFTER_ONLY_OBSERVATION_ERASURE"
oldc=ast.parse(data["old"]["source/control.py"])
newc=ast.parse(data["new"]["source/control.py"])
def resource_expr(t):
    return next(n.value for n in t.body if isinstance(n,ast.Assign)
                and any(isinstance(v,ast.Name) and v.id=="RESOURCE" for v in n.targets))
assert ast.dump(resource_expr(oldc))==ast.dump(resource_expr(newc))
report["all_resource_literals_ast_equal"]=True
report["elapsed_metadata_prefix_ns"]=time.monotonic_ns()-started
raw=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode()
write_once(root/"STATIC_VALIDATION.json",raw)
print(raw.decode(),end="")
