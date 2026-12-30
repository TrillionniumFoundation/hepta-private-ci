"""Text/AST and finite rational constant checks only. Never import/execute candidate."""
from pathlib import Path
from fractions import Fraction as F
import ast,json,hashlib
root=Path(__file__).resolve().parent
source=(root/"QUALIFY_C2_S23.py").read_bytes()
text=source.decode()
tree=ast.parse(text)
checks=[]
def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def assignment(name):
    for n in tree.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError("missing "+name)
funcs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
def body(name):
    return "\n".join(text.splitlines()[funcs[name].lineno-1:funcs[name].end_lineno])
def calls(name):
    return [n.func.id for n in ast.walk(funcs[name]) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)]
original=(root.parent/"QUALIFY_CRITIC.py").read_bytes()
check("parent_source_pin",pin(original)=={"bytes":31199,"sha256":"a1c132d8b9b74906276fc53b10a51f1aa82e34eaebc653148467e3f8094af8a0"})
old=original.decode()
core=old[old.index("class QualificationError"):old.index("# Training and qualification body")].rstrip()+"\n"
check("numeric_core_verbatim",text.count(core)==1)
raw=(root/"R362_C2_CERTIFICATE_INPUT.json").read_bytes()
check("complete_parent_row_embedded",assignment("R362_C2_TEXT").encode()==raw)
check("parent_row_pin",pin(raw)==assignment("R362_C2_PIN")=={"bytes":18183,"sha256":"be8ac2cb36157900d65c4f80403546d1b44daff1c14a5efb96c358bedaf7c1a2"})
actual=Path("/workspace/scratch/282018167c22/root_ndu_recovery/r362_critic_actual/CERTIFICATES.jsonl").read_bytes()
check("full_actual_certificates_pin",pin(actual)=={"bytes":68832,"sha256":"f6c169e0d4987569f91fccc514dbb6cdef49ef7cdc836ec56a80628af57d01e0"})
check("parent_row_matches_actual",next(b for b in actual.splitlines(keepends=True) if json.loads(b)["profile"]=="C2")==raw)
imports=set()
for n in tree.body:
    if isinstance(n,ast.Import):imports.update(a.name for a in n.names)
    if isinstance(n,ast.ImportFrom):imports.add(n.module)
check("standard_library_only",imports=={"fractions","math","pathlib","hashlib","json","os","sys","time"})
allcalls={n.func.id for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)}
check("no_dynamic_candidate_execution",not allcalls.intersection({"exec","eval","compile","__import__"}))
check("no_training_functions",not set(funcs).intersection({"fit","objective","gradient","optimizer","train"}))
check("A_uses_prior_only",not set(calls("qualify_A")).intersection({"value_backup","population_backup","true_objective","actual_update"}))
check("B_no_root_oracle_or_update",not set(calls("qualify_B")).intersection({"true_objective","actual_update","run_case"}))
check("B_complete_fixed_inputs",'inputs,probabilities=[f(-1,64),f(1,64)],[f(1,2),f(1,2)]' in body("qualify_B"))
check("B_real_weighted_encoder_bound",'error=sumq(mul(p,n["encoder_error_bound"]) for p,n in zip(probabilities,nodes))' in body("qualify_B"))
check("B_numerical_interval_residual",'(Interval(a)-pop[k]).abs_upper()' in body("qualify_B"))
check("B_full_parameter_future_term",'gamma_g=(omega[0]*g+omega[1]*add(g,k))/2' in body("population_backup"))
main=body("main")
check("all_qualifications_before_root_truth",main.index("Acert=qualify_A")<main.index("Bcert=qualify_B")<main.index("A=run_case")<main.index("B=run_case")<main.index("negatives("))
run=body("run_case")
check("proposal_before_true_objective",run.index("proposed=proposal")<run.index("before=true_objective")<run.index("delta=actual_update")<run.index("after=true_objective"))
check("proposal_has_no_oracle_call",not set(calls("proposal")).intersection({"true_objective","value_backup","population_backup","inverse_and_slope","square_root"}))
check("base_scope_includes_theta_inputs_law",all(k in body("scope") for k in ('"theta":theta','"inputs":inputs','"probabilities":probabilities','"law":[f(1,2),f(1,2)]')))
check("actual_update_before_after_identity",body("actual_update").index('require(actual==requested')<body("actual_update").index('state["theta"]=target'))
numbers=[n.args[0].value for n in ast.walk(funcs["negatives"]) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="record" and isinstance(n.args[0],ast.Constant)]
check("fourteen_fixed_negatives",sorted(numbers)==list(range(1,15)))
expected=assignment("EXPECTED")
check("fixed_complete_menu_counts",expected=={"encoder_evaluations":8,"transition_outcomes":16,"boundary_value_evaluations":16,
 "frozen_terminal_value_evaluations":4,"frozen_root_value_evaluations":2,"qualification_backups":2,
 "truth_objective_points":6,"physical_parameter_updates":2,"critic_training_steps":0,
 "critic_coefficient_updates":0,"AD_calls":0,"fresh_samples":0,"provider_calls":0,
 "ordinary_ref_writes":0,"certificate_rows":4,"update_trace_rows":4,"comparison_rows":2,"negative_rows":14})
check("eight_fixed_inverses",assignment("SQRT_ATTEMPTS")==assignment("INVERSE_ATTEMPTS")==8 and assignment("INVERSE_STEPS")==96)
check("finite_explicit_caps",assignment("RATIONAL_ATTEMPTS")==2000000 and assignment("INTEGER_BITS")==32768 and assignment("SCIENCE_SECONDS")==480 and assignment("FINALIZATION_SECONDS")==570 and assignment("OUTER_WALL_SECONDS")==600)
check("inherited_limits_no_alteration","setrlimit" not in text and "os.environ" not in text and "subprocess" not in text)
rx,rt=F(1,64),F(1,16)
check("constant_h_interval",F(1,16)-rx/8-3*rt/8==F(19,512) and F(1,16)+rx/8+3*rt/8==F(45,512))
check("constant_terminal_box",F(-9,16)-rx/4-5*rt/8==F(-155,256) and F(-7,16)+rx/2+11*rt/8==F(-11,32))
rawlo=F(1,2)-3*rx/8-rt-F(45,512)**2/8
check("constant_strict_branch",rawlo==F(903191,2097152)>0 and F(1,2)+3*rx/8+rt==F(291,512)<1)
check("constant_Hessian_bound",F(9,256)/2+F(1,4)/8==F(25,512))
check("constant_generic_counterexamples",F(1,16)-512*F(1,16)**3==F(-1,16) and F(3,160)-F(25,262144)>0)
report={"schema":"hepta.c2-s23.source-static-review.v1","status":"SOURCE_ONLY_STATIC_PASS",
 "checks":checks,"check_count":len(checks),"source_pin":pin(source),"input_pin":pin(raw),
 "numeric_core_pin":pin(core.encode()),"function_count":len(funcs),
 "candidate_imports":0,"candidate_executions":0,"new_scientific_evaluations":0,
 "new_training":0,"new_parameter_updates":0,"new_roots_or_inverse":0,"provider_calls":0,
 "finite_rational_constant_checks":5,"ordinary_ref_writes":0,
 "scope":"Text/AST and fixed rational constant identities only; no claim that next science menu executed or passed."}
data=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
with (root/"STATIC_RESULT.json").open("xb") as s:s.write(data)
assert (root/"STATIC_RESULT.json").read_bytes()==data
print(json.dumps(report,ensure_ascii=False,sort_keys=True))
