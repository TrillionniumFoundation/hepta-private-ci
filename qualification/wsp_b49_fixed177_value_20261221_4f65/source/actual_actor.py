"""Original AST definitions only. No numerical import or model call on import."""
import ast, copy, hashlib, json, struct
from pathlib import Path
from value_io import need, canonical
def _defs(raw,names,namespace,filename):
    tree=ast.parse(raw.decode(),filename=filename)
    nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    need(len(nodes)==len(names) and {n.name for n in nodes}==set(names),"exact definition closure")
    for n in nodes:
        need(not n.decorator_list,"no definition decorator")
        if isinstance(n,ast.FunctionDef):
            need(not n.args.defaults and all(x is None for x in n.args.kw_defaults),"no default execution")
    exec(compile(ast.Module(body=nodes,type_ignores=[]),filename,"exec"),namespace)
    return namespace
def load_actor(np,raw,counter):
    old=_defs(raw["legacy_task.py"],("public_features",),{"np":np},"frozen_legacy_task.py")["public_features"]
    pub=_defs(raw["joint_task.py"],("public_features",),{"np":np,"legacy_public_features":old},"frozen_joint_task.py")["public_features"]
    tree=ast.parse(raw["joint_deploy.py"].decode())
    nodes=[n for n in tree.body if getattr(n,"name",None) in ("prior_mass","NumpyPolicy") or isinstance(n,ast.Assign)]
    names=[n.name for n in nodes if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
    need(names==["prior_mass","NumpyPolicy"],"unmodified complete Actor definitions")
    assignments=[n for n in nodes if isinstance(n,ast.Assign)]
    need([n.targets[0].id for n in assignments]==["SCHEMA","THRESHOLDS"],"only original literal constants")
    need(ast.literal_eval(assignments[0].value)=="joint-policy-v1" and ast.literal_eval(assignments[1].value)==(-.5,0.,.5),"original constants")
    klass=next(n for n in nodes if isinstance(n,ast.ClassDef))
    pred=next(n for n in klass.body if isinstance(n,ast.FunctionDef) and n.name=="predict")
    need(sum(isinstance(n,ast.MatMult) for n in ast.walk(pred))==2,"two original predict MatMult nodes")
    ns={"np":np,"public_features":pub}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),"frozen_joint_deploy.py","exec"),ns)
    counter["original_Actor_AST_loads"]=counter.get("original_Actor_AST_loads",0)+1
    return ns["NumpyPolicy"]
def load_signature(raw,counter):
    ns=_defs(raw,("schedule_signature",),{"json":json},"frozen_signature_source.py")
    counter["original_signature_AST_loads"]=counter.get("original_signature_AST_loads",0)+1
    return ns["schedule_signature"]
def check_models(models,counter):
    need(tuple(models)==("reference_r3","native_final","adam_final"),"fixed three-arm insertion order")
    ref=models["reference_r3"]
    need(ref["schema"]=="joint-policy-v1" and ref["head_dimensions"]==[85,48,4]
         and ref["public_dimensions"]==43 and ref["n_grid"]==31 and ref["family"]!="gru","fixed analytic Actor family")
    for arm,model in models.items():
        v=copy.deepcopy(model)
        v["network"]["w2"][:3]=copy.deepcopy(ref["network"]["w2"][:3])
        v["network"]["b2"][:3]=copy.deepcopy(ref["network"]["b2"][:3])
        need(canonical(v)==canonical(ref),"all non-Q literal model fields fixed")
        counter["complete_model_nonQ_bindings"]=counter.get("complete_model_nonQ_bindings",0)+1
def bind_actor_arrays(np,actor,model,counter):
    shapes={"w1":(48,85),"b1":(48,),"w2":(4,48),"b2":(4,)}
    need(set(actor.network)==set(shapes),"complete original four-array network")
    for name,shape in shapes.items():
        a=actor.network[name]
        need(a.shape==shape and a.dtype==np.dtype("<f8") and np.isfinite(a).all(),"actual finite model array "+name)
        values=model["network"][name]
        flat=[v for row in values for v in row] if len(shape)==2 else values
        expected=b"".join(struct.pack("<d",v) for v in flat)
        need(a.tobytes(order="C")==expected,"JSON F64 words survived actual array construction")
        counter["actual_model_F64_word_bindings"]=counter.get("actual_model_F64_word_bindings",0)+len(flat)

