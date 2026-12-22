"""Metadata-only regression: actual run control flow, numerical callbacks disabled."""
import ast,copy,hashlib,json,platform,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"checks-v1"
REF=Path("/private/tmp/hepta-p15-shared-schur-d01ae8c518bc-v1/candidate-v1/reference/original-sse-package")
def sha(b):return hashlib.sha256(b).hexdigest()
def save(n,v):
 b=(json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
 with (OUT/n).open("xb") as f:f.write(b)
 return {"path":n,"bytes":len(b),"sha256":sha(b)}
class Normalize(ast.NodeTransformer):
 def __init__(self):self.assigns=[];self.fields=[];self.alias=0
 def visit_Assign(self,n):
  if len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ("count_gate_entered","count_gate_completed"):
   assert isinstance(n.value,ast.Constant) and type(n.value.value) is bool
   self.assigns.append([n.targets[0].id,n.value.value]);return None
  return self.generic_visit(n)
 def visit_Dict(self,n):
  n=self.generic_visit(n);keys=[];values=[]
  for k,v in zip(n.keys,n.values):
   name=k.value if isinstance(k,ast.Constant) else None
   if name in ("complete_count_gate_entered","complete_count_gate_completed"):
    assert isinstance(v,ast.Name) and v.id==name.removeprefix("complete_")
    self.fields.append(name);continue
   if name=="complete_count_gate_applied":
    assert isinstance(v,ast.Name) and v.id=="count_gate_completed"
    v=ast.parse('book.counts["face_fully_completed"] == 16',mode="eval").body;self.alias+=1
   keys.append(k);values.append(v)
  n.keys=keys;n.values=values;return n
def static(old,new):
 a=ast.parse(old);b=ast.parse(new);n=Normalize();c=n.visit(copy.deepcopy(b))
 assert n.assigns==[["count_gate_entered",False],["count_gate_completed",False],["count_gate_entered",True],["count_gate_completed",True]]
 assert n.fields==["complete_count_gate_entered","complete_count_gate_completed"] and n.alias==1
 assert ast.dump(a)==ast.dump(c)
 ad={x.name:ast.dump(x) for x in a.body if isinstance(x,(ast.FunctionDef,ast.ClassDef))}
 bd={x.name:ast.dump(x) for x in b.body if isinstance(x,(ast.FunctionDef,ast.ClassDef))}
 same=[k for k in ad if k!="run" and ad[k]==bd[k]]
 assert ad.keys()==bd.keys() and len(same)==len(ad)-1
 return {"whole_module_equal_after_only_declared_metadata_reversion":True,
 "removed_assignments":n.assigns,"removed_fields":n.fields,"alias_reverted":1,
 "unchanged_functions_and_classes":same,"original_AST_sha256":sha(ast.dump(a).encode()),
 "normalized_new_AST_sha256":sha(ast.dump(c).encode()),"solver_calls":0}

def case(version,source,name,inputs):
 ns={"__name__":"control_only_"+version+"_"+name,"__file__":str(ROOT/(version+".py"))}
 exec(compile(source,ns["__file__"],"exec"),ns);forbidden_calls=[]
 def forbidden(*a,**k):
  forbidden_calls.append(1);raise AssertionError("numerical entry forbidden")
 for key in ("load_legacy_helpers","make_shared","solve_face","validate_face"):ns[key]=forbidden
 class Context:
  experiment_id="count-gate-unit-no-science/"+version+"/"+name
  def __init__(self):self.saved={};self.callbacks=0
  def guard(self):pass
  def append_progress(self,v):pass
  def read_reference(self,rel):return inputs[rel]
  def write_json(self,n,v):
   assert n not in self.saved;self.saved[n]=copy.deepcopy(v)
  def write_bytes(self,*a):forbidden()
 ctx=Context()
 def cell(c,i,collocation,helper,book,reader):
  ctx.callbacks+=1;n=3 if name=="only15" and i==3 else 4
  book.add("face_fully_completed",n)
  if i==3 and name=="selection_after16":book.check("injected.selection_after16",False)
  if i==3 and name=="gate_complete":
   for key,value in ns["EXPECTED_COMPLETE_COUNTS"].items():book.counts[key]=value
  return {"cell":c,"control_fixture_only":True},[{"status":"complete"} for unused in range(n)]
 ns["run_cell"]=cell
 report=ns["run"](ctx,helper={},serialization_counts={})
 counts=ctx.saved["COUNTS.json"]
 gates=[x for x in ctx.saved["CHECKS.json"]["checks"] if x["name"].startswith("complete_count.")]
 actual={"entered":counts.get("complete_count_gate_entered"),
 "completed":counts.get("complete_count_gate_completed"),
 "applied":counts["complete_count_gate_applied"],"status":report["status"],
 "gate_checks":len(gates),"failed_gate_checks":sum(not x["passed"] for x in gates)}
 if version=="before":
  expected={"entered":None,"completed":None,"applied":True,"status":"failed",
   "gate_checks":0 if name=="selection_after16" else 1,
   "failed_gate_checks":0 if name=="selection_after16" else 1}
 else:
  complete=name=="gate_complete";entered=name in ("gate_complete","gate_failure")
  expected={"entered":entered,"completed":complete,"applied":complete,
   "status":"completed_exact_equivalence" if complete else ("failed_incomplete_equivalence" if name=="only15" else "failed"),
   "gate_checks":len(ns["EXPECTED_COMPLETE_COUNTS"]) if complete else (1 if name=="gate_failure" else 0),
   "failed_gate_checks":1 if name=="gate_failure" else 0}
 passed=actual==expected and not forbidden_calls and ctx.callbacks==4
 return {"version":version,"case":name,"expected":expected,"actual":actual,"passed":passed,
 "numerical_entry_attempts":len(forbidden_calls),"control_callbacks":ctx.callbacks,
 "scope":"actual run control flow; fixture counters are not numerical/scientific work"}

def main():
 OUT.mkdir(exist_ok=False);wall,cpu=time.monotonic(),time.process_time()
 old=(ROOT/"before/shared_schur_v1.py").read_bytes()
 new=(ROOT/"after/shared_schur_v2.py").read_bytes()
 assert sha(old)=="205b73360e77423ed7306c15b165493eb418f1dd6367aa555624c0ef4640746f"
 frozen_raw=(ROOT/"FIX_FREEZE.json").read_bytes();freeze=json.loads(frozen_raw)
 for row in freeze["files"]:
  b=(ROOT/row["path"]).read_bytes();assert len(b)==row["bytes"] and sha(b)==row["sha256"]
 inputs={}
 for rel,digest,size in [
 ("frozen-source/inputs/COLLOCATION_ROWS.f64le","114e1a3d463bbc22ec95525809fc8b919e971f01bf1e4689994c8096de8fa928",737280),
 ("frozen-source/inputs/REGRESSION.json","f921fb8ba59ffb8e1eccbad725a218a1d3b9809207b0decac2befa5e0dab95a6",10792)]:
  b=(REF/rel).read_bytes();assert len(b)==size and sha(b)==digest;inputs[rel]=b
 proof=save("AST_STATIC_PROOF.json",static(old,new))
 cases=[case("before",old,n,inputs) for n in ("selection_after16","gate_failure")]
 cases += [case("after",new,n,inputs) for n in ("selection_after16","gate_failure","gate_complete","only15")]
 controls={"case_count":6,"passed":sum(x["passed"] for x in cases),"cases":cases,
 "numerical_callbacks_replaced":True,"solver_calls":0,"native_calls":0,
 "scientific_v1_reexecuted_or_modified":False,"v2_full_scientific_solver_run":False}
 control_pin=save("CONTROL_FLOW_CHECKS.json",controls)
 result={"status":"passed" if controls["passed"]==6 else "failed",
 "freeze_sha256":sha(frozen_raw),"before_sha256":sha(old),"after_sha256":sha(new),
 "python":sys.version,"system":platform.system(),"machine":platform.machine(),
 "cpu_seconds_before_receipt":time.process_time()-cpu,"wall_seconds_before_receipt":time.monotonic()-wall,
 "cases":6,"passed":controls["passed"],"proof":proof,"controls":control_pin,
 "solver_calls":0,"native_calls":0,"scientific_v1_reexecuted":False,"scientific_v2_executed":False}
 save("RESULT.json",result);print(json.dumps(result,sort_keys=True))
 return 0 if result["status"]=="passed" else 1
if __name__=="__main__":raise SystemExit(main())
