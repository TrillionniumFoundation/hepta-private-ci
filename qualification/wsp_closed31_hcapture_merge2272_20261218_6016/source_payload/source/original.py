"""Pinned definitions-only context; original Actor MatMult is never rewritten."""
from pathlib import Path
from types import SimpleNamespace
import ast,copy,hashlib,importlib.metadata,io,os,platform,struct,sys
from common import need,read,parse,identity,canonical
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")

def numeric_profile(np,expected=None):
    from threadpoolctl import threadpool_info
    core=Path(np._core._multiarray_umath.__file__).resolve()
    pools=threadpool_info()
    need(0<len(pools)<=8,"bounded actual BLAS provider set")
    need(all(x.get("num_threads")==1 for x in pools),"actual BLAS single-thread")
    need(all(os.environ.get(k)=="1" for k in THREAD_KEYS),"all fixed thread variables")
    libraries={}
    for row in pools:
        p=Path(row["filepath"]).resolve()
        with p.open("rb") as f:ident=identity(f.read(64*1024*1024+1))
        need(ident["bytes"]<=64*1024*1024,"bounded BLAS image")
        need(p.name not in libraries or libraries[p.name]==ident,"no conflicting same-name numerical images")
        libraries[p.name]=ident
    with core.open("rb") as f:core_id=identity(f.read(64*1024*1024+1))
    need(core_id["bytes"]<=64*1024*1024,"bounded NumPy core")
    profile={"python":list(sys.version_info[:3]),"numpy":np.__version__,
      "byteorder":sys.byteorder,"pointer_bits":struct.calcsize("P")*8,
      "machine":platform.machine(),"numpy_core":core_id,"threadpool_images":libraries,
      "threadpool_apis":[{k:x.get(k) for k in ("user_api","internal_api","num_threads","version","architecture")} for x in pools],
      "thread_environment":{k:os.environ[k] for k in THREAD_KEYS},
      "affinity":sorted(os.sched_getaffinity(0))}
    if expected is not None:
        need(expected["kind"]=="root-observed-runtime-manifest" and expected["numerical_contract"]==profile,
             "exact prebound actual numerical runtime manifest")
    return profile


def definitions(raw,names,ns,filename):
    tree=ast.parse(raw.decode("utf-8"),filename=filename)
    nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    need(set(n.name for n in nodes)==set(names) and len(nodes)==len(names),"exact original definition closure")
    for node in nodes:
        need(not node.decorator_list,"no definition decorators")
        if isinstance(node,ast.FunctionDef):
            need(not node.args.defaults and all(x is None for x in node.args.kw_defaults),"no default execution")
    exec(compile(ast.Module(body=nodes,type_ignores=[]),filename,"exec"),ns)
    return ns

def original_inputs(paths,pins,evidence,cost):
    need(set(paths)==set(pins),"complete original execution-source closure")
    result={}
    for n,p in pins.items():
        b=read(paths[n],{"bytes":p["bytes"],"sha256":p["sha256"]},2*1024*1024)
        evidence.raw("private/original_sources/"+n,b)
        cost["original_source_and_truth_reads"]=cost.get("original_source_and_truth_reads",0)+1
        result[n]=identity(b)
    return result

def load_context(np,source_root,pins,cost):
    # Verify complete frozen inputs immediately before original code loads them.
    source_root=Path(source_root);raw={}
    for n,p in pins.items():
        raw[n]=read(str(source_root/n),p,2*1024*1024)
        cost["execution_source_and_truth_byte_reads"]=cost.get("execution_source_and_truth_byte_reads",0)+1
    planning=definitions(raw["planning.py"],("load_context","enumerate_states","OwnTableLaw"),
        {"np":np,"ast":ast,"Path":Path,"SimpleNamespace":SimpleNamespace,
         "canonical":lambda x:canonical(x).decode()},str(source_root/"planning.py"))
    # The original loader executes definitions/startup table load under a
    # non-main name. Original training/main/reconstruct functions are not called.
    ctx=planning["load_context"](source_root)
    cost["original_context_loads"]=1;cost["truth_NPZ_container_loads"]=1
    cost["original_definition_file_reads_by_loader"]=7
    audit=definitions(raw["run_audit.py"],("law_graph",),
        {"np":np,"canonical":lambda x:canonical(x).decode()},str(source_root/"run_audit.py"))
    actor_pins={n:pins[n] for n in ("legacy_task.py","joint_task.py","joint_deploy.py")}
    # Use exactly the same complete NumpyPolicy class/public feature extraction
    # as the original four-source Actor factory; run_compile is not imported.
    text={n:raw[n].decode() for n in actor_pins}
    old=definitions(raw["legacy_task.py"],("public_features",),{"np":np},str(source_root/"legacy_task.py"))["public_features"]
    pub=definitions(raw["joint_task.py"],("public_features",),
         {"np":np,"legacy_public_features":old},str(source_root/"joint_task.py"))["public_features"]
    t=ast.parse(text["joint_deploy.py"])
    nodes=[n for n in t.body if getattr(n,"name",None) in ("prior_mass","NumpyPolicy") or isinstance(n,ast.Assign)]
    pred=next(n for n in next(x for x in nodes if isinstance(x,ast.ClassDef)).body
              if isinstance(n,ast.FunctionDef) and n.name=="predict")
    need(sum(isinstance(n,ast.MatMult) for n in ast.walk(pred))==2,"two original Actor MatMult expressions")
    namespace={"np":np,"public_features":pub}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source_root/"joint_deploy.py"),"exec"),namespace)
    cost["original_Actor_AST_loads"]=1
    return ctx,namespace["NumpyPolicy"],planning,audit["law_graph"],raw["run_kaggle_holdout.py"]
