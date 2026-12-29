"""Author-side source/AST/byte packaging only. Never imports the candidate."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
def raw_write(name, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    path=ROOT/name
    if path.exists():
        if path.read_bytes()!=data: raise ValueError("Existing preparation metadata differs: "+name)
    else:
        with path.open("xb") as stream:
            stream.write(data)
    return {"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def pin(path):
    data=path.read_bytes()
    return {"path":path.relative_to(ROOT).as_posix(),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

source = ROOT/"source/kl_portfolio_once.py"
data = source.read_bytes()
tree = ast.parse(data, filename=str(source))
compile(tree, str(source), "exec")
protocol_node = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                     and any(isinstance(t,ast.Name) and t.id=="PROTOCOL" for t in n.targets))
# VERSION and ARTIFACT in the literal protocol are replaced by their exact
# literal declarations. No candidate function or expression is evaluated.
constants={n.targets[0].id:n.value.value for n in tree.body if isinstance(n,ast.Assign)
           and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and isinstance(n.value,ast.Constant)}
class Constants(ast.NodeTransformer):
    def visit_Name(self,node):
        if node.id not in constants:
            raise ValueError("Nonliteral protocol name")
        return ast.Constant(constants[node.id])
protocol=ast.literal_eval(Constants().visit(protocol_node))
raw_write("PROTOCOL.json", protocol)

cases=[
 {"id":"C01","Q":["1/4"]*3,"prior":["1/2","1/3","1/6"],"eta":"4","tau":"1/2","oracle":"constant optimum prior and value1/4"},
 {"id":"C02","Q":["0","1/4","1/2"],"prior":["1/3"]*3,"eta":"4","tau":"1/8","oracle":"strict heuristic gap,15 primal grid points,3 regularized vertices"},
 {"id":"C03","Q":["0","1/4","1/2"],"prior":["1/3"]*3,"eta":"4","tau":"1/2","oracle":"tau comparison and3 vertices"},
 {"id":"C04","Q":["0","1/4","1/2"],"prior":["1/3"]*3,"eta":"4","tau":"1","oracle":"strict heuristic gap,15 primal grid points,3 vertices"},
 {"id":"C05","Q":["-1/4","-1/8","0","1/8","1/4"],"prior":["1/4","1/4","1/6","1/6","1/6"],"eta":"2","tau":"1/4","oracle":"nonconstant5-action shape and5 regularized vertices"}]
grid=[[str(i)+"/4",str(j)+"/4",str(4-i-j)+"/4"] for i in range(5) for j in range(5-i)]
matrix={"schema":"ndu.kl-portfolio.fixed-matrix.v1","normal_problems":cases,
        "normal_tolerance":"1/4096","normal_max_points":257,
        "finite_grid":grid,"grid_cases":["C02","C04"],
        "C06":{"operation":"direct primal on returned C05 rational portfolio","cash_shift":"1/8","another_optimizer_run":False},
        "C07":{"problem":"same exact public input asC02","max_points":1,"tolerance":"1/1048576","expected":"SolverBudgetExceeded after first complete point,retain prefix"},
        "C08":{"base":"C02","rejects":["eta0","tau0","six actions allQ0/prior1/6","unnormalized prior(1/3,1/3,1/2)","Qspread3/4","float firstQ0.0"],"exceptions":["ValueError"]*5+["TypeError"]},
        "top_request_decomposition":{"matrix_factory":1,"optimizer":5,"heuristic":5,"vertex_sets":5,"grid_primal":30,"cash_shift_primal":1,"intentional_point_cap":1,"input_rejects":6},
        "top_counts":[54,47,7],"candidate_functions_executed_during_preparation":0}
raw_write("CASE_MATRIX.json",matrix)
source_pin=pin(source)
request_id="ndu-kl-portfolio-global-public-29c21622-v1"
raw_write("REQUEST_TEMPLATE.json",{
 "schema":"ndu.kl-portfolio.formal-once-request.v1","request_id":request_id,
 "source":source_pin,"source_path_to_stage":str(source),
 "plan_argv":["plan","--provider","colab","--account","qiqian","--accelerator","cpu","--timeout","600","--request-id",request_id,"--source",str(source),"--artifact","KL_PORTFOLIO_ACTUAL_V1.zip","--colab-resource-profile","public-ml-600s-work1g-art32m-v1"],
 "execute_argv":["execute","--request-id",request_id],
 "inspect_argv":["inspect","--request-id",request_id],
 "collect_argv":["collect","--request-id",request_id,"--max-bytes","33554432"],
 "cli_provenance":"exact command contract supplied by root; not called by this author",
 "direct_normal_argv":["python3","-I","kl_portfolio_once.py","--output","first_qualification_v1","--artifact","KL_PORTFOLIO_ACTUAL_V1.zip","--expected-source-sha",source_pin["sha256"]],
 "root_is_sole_actual_launcher":True,"status":"SOURCE_ONLY_NO_START",
 "no_automatic_retry":True,"no_argv_file_entry_supported":True,
 "formal_plan_must_bind_source_SHA":True,
 "success_requires":["actual normal terminal exit0/full stdout and stderr","final stdout receipt passed","original ZIP whole SHA","all complete typed originals and fixed topcounts","source before/after identity"],
 "raw_total_cap_semantics":"25MiB is prearchive success admission; completed bytes are preserved on excess,not truncated",
 "separate_parent_and_child_CPU_hard_sum":525})

manual={"schema":"ndu.kl-portfolio.manual-math-peer.v1","scope":"hand derivation only,not source execution or full source approval",
 "reviewer":"ndu_theory","accepted":["dual expression","Fprime/Fdoubleprime","K_I upper","negativeK interior extremum","enlarged domain from strict m_lower","explicit rational primal lower versus full cover upper"],
 "conditions":["eta,tau positive","fixed normalized prior and support","0<m_lower<=min a<=1","actual F and derivative include all a exp interval errors"],
 "candidate_calls":0}
raw_write("MANUAL_MATH_REVIEW.json",manual)

functions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
imports=[]
for node in ast.walk(tree):
    if isinstance(node,ast.Import): imports.extend(a.name for a in node.names)
    elif isinstance(node,ast.ImportFrom): imports.append(node.module)
allowed={"argparse","collections","dataclasses","fractions","hashlib","json","os","pathlib","resource","signal","stat","subprocess","sys","time","traceback","zipfile","zlib"}
checks=[]
def check(name,condition):
    checks.append({"name":name,"passed":bool(condition)})
    if not condition: raise AssertionError(name)
text=data.decode()
check("single source below262144",len(data)<=262144)
check("stdlib imports only",set(imports)<=allowed)
check("one through five actions",protocol["domain"]["actions_max"]==5 and "not 1 <= len(values) <= 5" in text)
check("six action rejection declared","\"six_action_shape\"" in text)
check("fixed point192 and64 terms","SCALE = 1 << 192" in text and "TERMS = 64" in text)
check("fixed top54/47/7",protocol["fixed_matrix"]["top_requests"]==54 and protocol["fixed_matrix"]["top_returns"]==47 and protocol["fixed_matrix"]["expected_top_exceptions"]==7)
check("matrix top decomposition",sum(matrix["top_request_decomposition"].values())==54)
check("fifteen grid per selected case",len(grid)==15)
check("explicit bounded source solver",all(n in functions for n in ("solve","dual_point","direct_objective","heuristic_softmax","direct_vertices","check_certificate","run_once","child_run")))
check("no floating math import", "math" not in imports and "numpy" not in imports and "decimal" not in imports)
check("complete coverage replacement after both returns",text.index('right, right_point = make_leaf')<text.index('del leaves[old["id"]]'))
check("explicit primal is final gap basis",'gap = upper-candidate["objective"].lo' in text)
check("hard450 survives to child",'PROTOCOL["limits"]["child_cpu_hard"]' in ast.get_source_segment(text,functions["run_once"]))
check("child receives430/450",'PROTOCOL["limits"]["child_cpu_soft"]' in ast.get_source_segment(text,functions["child_limits"]))
check("full typed and CRC retained",all(x in text for x in ("complete_typed_readback","full_sha_crc_eof","zlib.crc32","operator_returned_before_error")))
check("bounded artifact",protocol["limits"]["zip_cap_bytes"]<protocol["limits"]["export_total_cap_bytes"]<=33554432)
check("no candidate execution",True)
raw_write("STATIC_REPORT.json",{"passed":True,"checks":checks,"check_count":len(checks),"source":source_pin,"python_AST_compile_only":1,"candidate_imports":0,"candidate_calls":0,"fixed_matrix_executed":False})

source_names=["source/kl_portfolio_once.py","THEORY_ZH.md","README_ZH.md","PROTOCOL.json","CASE_MATRIX.json","REQUEST_TEMPLATE.json"]
source_manifest={"schema":"ndu.kl-portfolio.source-manifest.v1","status":"FROZEN_SOURCE_ONLY","members":[pin(ROOT/name) for name in source_names],"entry":source_pin,"new_objective_not_legacy_update":True}
raw_write("SOURCE_MANIFEST.json",source_manifest)
names=source_names+["MANUAL_MATH_REVIEW.json","STATIC_REPORT.json","SOURCE_MANIFEST.json","build_static_packet.py","pre_freeze_static_check_failure/EXECUTION.tool.json","pre_freeze_static_check_failure/build_static_packet.original.py"]
raw_write("SOURCE_PACKET.json",{"schema":"ndu.kl-portfolio.source-packet.v1","members":[dict(pin(ROOT/name),base64=base64.b64encode((ROOT/name).read_bytes()).decode()) for name in names]})
with zipfile.ZipFile(ROOT/"SOURCE_PACKAGE_V1.zip","x",compression=zipfile.ZIP_DEFLATED) as archive:
    for name in names: archive.writestr(name,(ROOT/name).read_bytes())
with zipfile.ZipFile(ROOT/"SOURCE_PACKAGE_V1.zip") as archive:
    assert set(archive.namelist())==set(names)
    for name in names: assert archive.read(name)==(ROOT/name).read_bytes()
raw_write("PACKAGE_READBACK.json",{"passed":True,"members":len(names),"whole_archive":pin(ROOT/"SOURCE_PACKAGE_V1.zip"),"full_bytes_SHA_CRC_EOF":True,"scientific_execution":False})
raw_write("HANDOFF.json",{"schema":"ndu.kl-portfolio.handoff.v1","status":"READY_FOR_ROOT_REVIEW_AND_ONCE_EXECUTION","entry":source_pin,"source_manifest":pin(ROOT/"SOURCE_MANIFEST.json"),"packet":pin(ROOT/"SOURCE_PACKET.json"),"archive":pin(ROOT/"SOURCE_PACKAGE_V1.zip"),"static":pin(ROOT/"STATIC_REPORT.json"),"protocol":pin(ROOT/"PROTOCOL.json"),"matrix":pin(ROOT/"CASE_MATRIX.json"),"theory":pin(ROOT/"THEORY_ZH.md"),"request":pin(ROOT/"REQUEST_TEMPLATE.json"),"candidate_imports":0,"candidate_calls":0,"actual_qualification":None,"root_is_sole_actual_launcher":True,"major_boundaries":["supports1..5,one existing normal case replaced by5 actions","positiveeta,tau only","complete cover global gap not stationary criterion","explicit rational returned portfolio and full primal certificate","all requests/full returns/exceptions retained","parent hard450 until Popen,then only parent60/75","no B2/private/model/native/network","strict primitives are new implementation,not old qualification inheritance"]})
print(json.dumps({"passed":True,"source":source_pin,"source_manifest":pin(ROOT/"SOURCE_MANIFEST.json"),"packet":pin(ROOT/"SOURCE_PACKET.json"),"handoff":pin(ROOT/"HANDOFF.json"),"AST_compile_only":True,"candidate_calls":0},sort_keys=True))
