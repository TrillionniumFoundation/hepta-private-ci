"""Explicit HOST fixtures; no phone, model, input or authentication.
Complete positive chains use actual consumer and unchanged C17 final-input API."""
from pathlib import Path
import argparse,ast,copy,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--consumer-dir",type=Path,default=Path(__file__).resolve().parents[3]/"controller/018")
parser.add_argument("--original-final-input",type=Path,required=True)
parser.add_argument("--parent-consumer",type=Path,required=True)
parser.add_argument("--original-observation",type=Path,required=True)
parser.add_argument("--out",type=Path,required=True)
args=parser.parse_args()
D=args.consumer_dir.resolve()
SOURCE=D/"ordinary_hcsn_jd_workflow.py"
ORIGINAL_SOURCE=args.original_final_input.resolve()
PARENT_SOURCE=args.parent_consumer.resolve()
assert hashlib.sha256(ORIGINAL_SOURCE.read_bytes()).hexdigest()=="b5f8c2fe2c4c14f354de6d4e0619780d95be32d7ca5be0655f8920db0cda69f1"
assert hashlib.sha256(PARENT_SOURCE.read_bytes()).hexdigest()=="78f5bd7104a94ee56f1ac63619328678c53df8e311bf5f11a11a430cd5942c29"
sys.path.insert(0,str(D))
import hcsn_receipt_common as C
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
M=module("jd018_auth_consumer",SOURCE)
ORIGINAL=module("unchanged_c17_final_input",ORIGINAL_SOURCE)
M.configure(ORIGINAL)
prior=Path(__file__).with_name("synthetic_fixture.py")
assert hashlib.sha256(prior.read_bytes()).hexdigest()=='8a00ee451daa421db99eaacaa971bd9cb494f05170dcc420b8663ed62c741e9d'
tree=ast.parse(prior.read_text())
parts=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ("sha","wire","fixture","record")]
exec(compile(ast.Module(body=parts,type_ignores=[]),str(prior),"exec"),globals())
checks=[]
def ok(name):checks.append({"name":name,"pass":True})
def refuse(name,call,code=None):
 try:call()
 except ValueError as e:
  if code is not None:assert code in str(e),(name,str(e))
  checks.append({"name":name,"pass":True,"refusal":str(e)});return
 raise AssertionError("unexpected acceptance: "+name)
def node(i,path,parent,children=0,**values):
 n={"id":"n"+str(i),"path":path,"parent":"" if parent is None else "n"+str(parent),
 "window":41,"text":"","description":"","hint":"","resource":"","class":"android.view.View",
 "visible":True,"enabled":True,"password":False,"editable":False,"clickable":False,
 "checkable":False,"scrollable":False,"showing_hint_text":False,"collection":False,
 "actions":[],"bounds":[0,0,800,1600],"children":children}
 n.update(values);return n
def surface(kind,query):
 if kind=="auth":
  return [node(0,"0",None,2),
   node(1,"0/0",0,description="关闭",resource="com.jd.lib.login.feature:id/fu",
     **{"class":"android.widget.Button"},clickable=True,actions=[16],bounds=[20,20,100,100]),
   node(2,"0/1",0,description="登录密码",editable=True,password=True,
     **{"class":"android.widget.EditText"},actions=[2097152],bounds=[20,200,700,300])]
 if kind=="home":
  return [node(0,"0",None,1),node(1,"0/0",0,2,resource=M.PACKAGE+":id/bwe",bounds=[0,100,700,200]),
   node(2,"0/0/0",1,text="手机",clickable=True,actions=[16],bounds=[0,100,600,200]),
   node(3,"0/0/1",1,text="搜索",clickable=True,actions=[16],bounds=[600,100,700,200])]
 if kind in ("editor","typed"):
  return [node(0,"0",None,1),node(1,"0/0",0,2,bounds=[0,100,700,200]),
   node(2,"0/0/0",1,text=query if kind=="typed" else "",hint="搜索",resource="synthetic/query",
     **{"class":"android.widget.EditText"},editable=True,actions=[2097152],bounds=[0,100,600,200]),
   node(3,"0/0/1",1,text="搜索",**{"class":"android.widget.Button"},clickable=True,actions=[16],bounds=[600,100,700,200])]
 if kind=="result":
  return [node(0,"0",None,2),
   node(1,"0/0",0,text=query,hint="搜索",resource="synthetic/query",
     **{"class":"android.widget.EditText"},editable=True,actions=[2097152],bounds=[0,0,700,100]),
   node(2,"0/1",0,1,description="搜索结果："+query,collection=True,bounds=[0,100,800,1600]),
   node(3,"0/1/0",2,2,bounds=[0,100,800,500]),
   node(4,"0/1/0/0",3,text="HOST 合成搜索商品",description="商品名称",bounds=[10,120,700,180]),
   node(5,"0/1/0/1",3,text="¥123.00",description="价格",bounds=[10,190,700,230])]
 raise AssertionError(kind)
def build(roles=("DISMISS_AUTHENTICATION","TYPE_QUERY","SEARCH")):
 f=fixture(work=30000);w=f["workflow"];q=w["owner_request"]["query_literal"]
 w.update(events=[],initial_read_recovery=None,authentication_dismiss_attempted="DISMISS_AUTHENTICATION" in roles,
   authentication_performed=False,failure_code=None,user_message=None,error=None,status="partial")
 f["observations"]=[];f["records"]={};f["phases"]=[];f["forwards"]=[]
 def add(kind,start):
  ax=copy.deepcopy(f["fresh"]);ax["observation_id"]=format(100+len(f["observations"]),"032x")
  ax.update(started_elapsed_ms=start,finished_elapsed_ms=start+10,nodes=surface(kind,q))
  ax["graph_sha256"]=C.sha(json.dumps(ax["nodes"],sort_keys=True,ensure_ascii=False))
  ax["editable_nodes"]=[n["id"] for n in ax["nodes"] if n["editable"] and not n["password"]]
  ax["click_nodes"]=[n["id"] for n in ax["nodes"] if n["clickable"]]
  ax["action_policy"]={i:"ordinary_local_navigation" for i in ax["click_nodes"]}
  active=kind=="auth";auth=ax["ordinary_authentication_surface_restriction"]
  for key in ("task_id","generation","owner_sha256","authorization_sha256","target_sha256","display_id",
    "window_id","task_id_android","graph_sha256","window_set_sha256"):auth[key]=ax[key]
  auth.update(authentication_page=active,observed_dismiss_nodes=["n1"] if active else [])
  ax["read_only_authentication_restriction"]={
   "schema":"hepta.read-only-authentication-restriction.v1","original_read_only_task_matched":True,
   "authentication_page":active,"owner_sha256":ax["owner_sha256"],"graph_sha256":ax["graph_sha256"],
   "window_set_sha256":ax["window_set_sha256"],"observed_dismiss_nodes":["n1"] if active else [],
   "denied_authentication_nodes":["n2"] if active else [],"grants_action_authority":False,
   "current_input_text_supplies_role":False,"authentication_performed":False}
  ax["jd_home_observed_roles"]=None
  if kind=="home":
   ax["jd_home_observed_roles"]={"schema":"hepta.jd-home-observed-roles.v1",
    "owner_sha256":ax["owner_sha256"],"target_sha256":ax["target_sha256"],"window_id":ax["window_id"],
    "search_bar_resource":M.PACKAGE+":id/bwe","explicit_read_only_search_owner":True,
    "read_only_search_request":copy.deepcopy(w["owner_request"]),"explicit_diagnostic_owner":False,
    "editable_query_node_observed":False,"editor_destination_verified":False,
    "query_input_or_submission_proved":False,"business_verified":False,"grants_action_authority":False,
    "text_region_node":"n2","right_button_node":"n3","text_region_path":"0/0/0",
    "right_button_path":"0/0/1","displayed_search_bar_text":"手机"}
  ax["literal_read_result"]={"schema":"hepta.general-read-task-result.v1","supported":True,
    "verified":False,"model_report_is_proof":False,"grants_action_authority":False}
  f["observations"].append(ax);return ax
 start_surface={"DISMISS_AUTHENTICATION":"auth","OPEN_SEARCH":"home","TYPE_QUERY":"editor","SEARCH":"typed"}
 current=add(start_surface[roles[0]],1200)
 f["ready"].update(began_elapsed_ms=1000,ready_elapsed_ms=1100,request_deadline_elapsed_ms=2000)
 state=[.5]*64;typed=None;commits=0
 for phase,role in enumerate(roles):
  if phase and role=="DISMISS_AUTHENTICATION":current=add("auth",current["finished_elapsed_ms"]+10)
  source=current;head=M.HEADS[role];mid=format(500+phase,"032x");ns=M.JD.nodes(source)[0]
  target="n1" if role=="DISMISS_AUTHENTICATION" else "n3" if role=="SEARCH" else "n2"
  n=ns[target];group=[];budget=4;start=source["finished_elapsed_ms"]+10;deadline=source["finished_elapsed_ms"]+1000
  for j,r in enumerate((role,"OBSERVE")):
   x=[0]*32
   expected={0:1,1:0,2:0,3:1,4:int(role in ("OPEN_SEARCH","DISMISS_AUTHENTICATION")),
     5:int(role not in ("OPEN_SEARCH","DISMISS_AUTHENTICATION")),6:0,7:0,14:1,15:1,16:1,
     17:int(r=="TYPE_QUERY"),18:0,19:int(commits>0),24:0,25:C.f32((budget-phase)/budget),
     26:.5,27:0 if r=="OBSERVE" else C.f32(1/budget),28:0,29:1,30:0,31:1}
   for k,v in expected.items():x[k]=v
   h=M.HEADS[r];x[h]=1
   if r!="OBSERVE":
    for k,key in enumerate(("visible","enabled","editable","clickable","scrollable"),8):x[k]=int(n[key])
   heads=[0]*28
   if r!="OBSERVE":heads[h]=1
   e={"kind":"actual_hcsn_numeric_candidate","model_run_id":mid,"task_id":source["task_id"],
    "observation_id":source["observation_id"],"graph_sha256":source["graph_sha256"],"role":r,
    "node_id":target if r!="OBSERVE" else None,"checkpoint_sha256":C.CHECKPOINT,"edit_epoch":1,
    "features":x,"parent_state":list(state),"next_state":list(state),"heads":heads,
    "selected_head_index":h,"abstain_head_index":27,"score":1 if r!="OBSERVE" else 0,
    "elapsed_nanos":1000,"original_deadline_elapsed_ms":deadline,
    "same_parent_state_for_all_candidates":True,"grants_input_authority":False,"selected":r!="OBSERVE"}
   if r!="OBSERVE":e.update(margin=1,minimum_score=.5,minimum_margin=C.f32(.1))
   group.append(e);w["events"].append(e)
   value=copy.deepcopy(f["clean"]);value={k:v for k,v in value.items() if k not in
    ("stage","gl_initialization_attempted","gl_ready_observed","gl_cleanup_known","forward_count",
     "model_slot_release_permitted_by_cleanup","process_exit_observed","ended_elapsed_ms")}
   numeric={"features":x,"state_before":list(state),"state_after":list(state),"heads":heads}
   for k,hsh in (("features","input_sha256"),("state_before","state_before_sha256"),
     ("state_after","state_after_sha256"),("heads","heads_sha256")):numeric[hsh]=C.float_hash(numeric[k])
   value.update(stage="gpu_forward_completed",sequence=len(f["forwards"])+1,
     state_committed_by_this_provider=False,numeric=numeric,began_elapsed_ms=start+j*10,
     completed_elapsed_ms=start+j*10+5,request_deadline_elapsed_ms=deadline)
   f["forwards"].append(value)
  action="type" if role=="TYPE_QUERY" else "click"
  typed_action={"action":action,"observation_id":source["observation_id"],"package":M.PACKAGE,"node_id":target,"node_label":"HOST fixture observed label"}
  if action=="type":typed_action["text"]=q
  packet={k:w[k] for k in ("task_id","owner_sha256","generation","target_sha256","display_id","runtime_generation")}
  packet.update(schema="hepta.hcsn-jd-typed-proposal.v1",model_run_id=mid,checkpoint_sha256=C.CHECKPOINT,
   edit_epoch=1,observation_id=source["observation_id"],graph_sha256=source["graph_sha256"],
   numeric_candidates=group,selected_numeric_candidate=group[0],owner_literal_preserved=True,
   language_model_generated_text=False,numeric_model_issued_selection=True,grants_input_authority=False,
   external_model_used=False,old_llm_used=False,typed_proposal=typed_action)
  psha=record(packet)["sha256"];f["records"]["hcsn-jd-proposal-"+mid+".json"]=packet
  fresh=copy.deepcopy(source);fresh["observation_id"]=format(100+len(f["observations"]),"032x")
  fresh.update(started_elapsed_ms=source["finished_elapsed_ms"]+100,finished_elapsed_ms=source["finished_elapsed_ms"]+110)
  f["observations"].append(fresh)
  aid="00000000-0000-4000-8000-"+format(phase+20,"012d")
  claim={k:source[k] for k in ("task_id","owner_sha256","generation","authorization_sha256","target_sha256","display_id")}
  claim.update(schema="hepta.general-app-action-attempt.v1",attempt_id=aid,model_run_id=mid,action=action,
   observation_id=source["observation_id"],source_graph_sha256=source["graph_sha256"],
   proposed_node_id=target,node_id=target,node_path=n["path"],actor_kind="hcsn_numeric_typed_proposal",
   model_issued=True,model_receipt_sha256=psha,hcsn_checkpoint_sha256=C.CHECKPOINT,hcsn_edit_epoch=1,
   typed_literal_parameters=True,language_model_generated_text=False,hcsn_numeric_proposal_only=True,
   physical_input=False,requires_human_confirmation=False,dispatch_attempted=False,accepted=None,
   text_utf8_bytes=len(q.encode()) if action=="type" else 0,text_sha256=C.sha(q) if action=="type" else None,
   fresh_observation_id=fresh["observation_id"],graph_sha256=fresh["graph_sha256"],
   source_window_set_sha256=source["window_set_sha256"],window_id=fresh["window_id"],
   task_id_android=fresh["task_id_android"],window_ownership=copy.deepcopy(fresh["window_after"]),
   target_continuity="same_live_ax_identity_and_subtree")
  receipt=copy.deepcopy(claim);finished=fresh["finished_elapsed_ms"]+30
  receipt.update(dispatch_attempted=True,accepted=True,finished_elapsed_ms=finished,
   final_input_read={"schema":"hepta.general-app-final-input-read.v1","complete":True,
    "original_observation_finished_elapsed_ms":fresh["finished_elapsed_ms"],"freshness_ms":2500,
    "freshness_origin":"actual_final_read_start","expected_graph_sha256":fresh["graph_sha256"],
    "expected_window_set_sha256":fresh["window_set_sha256"],"complete_graph_equality_required":False,
    "target_continuity":"same_live_ax_identity_and_subtree","window_set_sha256":fresh["window_set_sha256"],
    "display_id":source["display_id"],"window_id":fresh["window_id"],"task_id_android":fresh["task_id_android"],
    "original_window_ownership":copy.deepcopy(fresh["window_after"]),"proof_renewed":False,
    "graph_reads":1,"input_or_model_replayed":False,"started_elapsed_ms":fresh["finished_elapsed_ms"]+10,
    "finished_elapsed_ms":fresh["finished_elapsed_ms"]+20,"read_deadline_elapsed_ms":deadline,
    "original_preparation_deadline_elapsed_ms":deadline,"graph_sha256":fresh["graph_sha256"],
    "prepared_node_id":target,"current_node_path":n["path"]})
  rsha=record(receipt)["sha256"];f["records"]["attempt-"+aid+".claim.json"]=claim
  f["records"]["attempt-"+aid+".result.json"]=receipt
  returned={"kind":"original_dispatch_returned","model_run_id":mid,"proposal_sha256":psha,
   "attempt_id":aid,"receipt_sha256":rsha,"receipt":receipt,"numeric_state_committed":False}
  w["events"].append(returned)
  next_kind="home" if role=="DISMISS_AUTHENTICATION" and phase+1<len(roles) and roles[phase+1]=="OPEN_SEARCH" else "editor"
  if role=="TYPE_QUERY":next_kind="typed"
  if role=="SEARCH":next_kind="result"
  current=add(next_kind,finished+10)
  if role=="TYPE_QUERY":typed=(source,receipt)
  if role in ("TYPE_QUERY","SEARCH"):
   assert typed is not None
   ts,tr=typed
   progress={"schema":"hepta.jd-read-query-progress.v1","result_surface_verified":False,
    "model_report_is_proof":False,"grants_action_authority":False,"literal_query_edit_accepted":True,
    "literal_query_readback_verified":True,"query_chain_current":True,"query_attempt_id":tr["attempt_id"],
    "query_source_observation_id":ts["observation_id"],"query_source_graph_sha256":ts["graph_sha256"],
    "query_returned_elapsed_ms":tr["finished_elapsed_ms"]}
   if role=="SEARCH":progress.update(submit_accepted_and_bound=True,fresh_current_read_after_submit=True,
    submit={"attempt_id":aid,"source_observation_id":source["observation_id"],
      "source_graph_sha256":source["graph_sha256"],"returned_elapsed_ms":finished})
   current["literal_read_result"]["jd_query_progress"]=progress
  effect={"kind":"fresh_effect_read","observation_id":current["observation_id"],
   "graph_sha256":current["graph_sha256"],"expected_effect":role,"effect_readback_condition":True,
   "business_result_verified":False,"numeric_state_committed":False}
  w["events"].append(effect)
  if role!="SEARCH":
   commits+=1;w["events"].append({"kind":"verified_effect_numeric_commit",
    "observation_id":current["observation_id"],"accepted_receipt_sha256":rsha,"role":role,
    "model_run_id":mid,"state_sha256":C.float_hash(state),"numeric_state_committed":True})
  f["phases"].append({"role":role,"source":source,"fresh":fresh,"group":group,"packet":packet,
   "claim":claim,"receipt":receipt,"returned":returned,"effect":effect,"current":current})
 if roles[-1]=="SEARCH":
  candidate={k:w[k] for k in ("task_id","owner_sha256","generation","display_id","target_sha256")}
  candidate.update(schema="hepta.hcsn-jd-result-candidate.v1",observation_id=current["observation_id"],
   graph_sha256=current["graph_sha256"],actual_query_progress=current["literal_read_result"]["jd_query_progress"],
   accepted_query_dispatch_joined=True,fresh_ax_read_after_submit=True,literal_fields_are_product_results=False,
   product_price_attribution_verified=False,original_result_verified=False,independent_product_result_verified=False,
   business_success_claimed=False,grants_action_authority=False,status="partial",
   reason="jd_result_card_semantics_not_device_qualified",literal_fields_truncated=False)
  candidate["literal_ax_fields"]=[{k:n[k] for k in ("path","resource","text","description")} | {"node_id":n["id"]}
   for n in current["nodes"] if n["visible"] and not n["password"] and not n["editable"]
   and (n["text"] or n["description"])]
  w["result_candidate"]=candidate
  w["events"].append({"kind":"accepted_search_and_fresh_read_result_unverified",
   "observation_id":current["observation_id"],"graph_sha256":current["graph_sha256"],
   "numeric_state_committed":False,"result_candidate":candidate})
 else:w.update(result_candidate=None,status="failed",error="HOST_FIXTURE_STOP_AFTER_LOCAL_CLOSE")
 w.update(actual_gpu_forward_calls=len(f["forwards"]),typed_numeric_decisions=len(roles),
  verified_input_effects=commits,state_sha256=C.float_hash(state),numeric_branch_pending=roles[-1]=="SEARCH")
 f["terminal"].update(model_rounds=len(roles),action_attempts=len(roles),max_model_rounds=4,
  last_observation_id=current["observation_id"])
 f["clean"].update(forward_count=len(f["forwards"]),ended_elapsed_ms=current["finished_elapsed_ms"]+10)
 f["final"]=current;return f
def seal(f):
 data=f["data"];data["files"]={};base=f["base"];gbase=f["gbase"]
 for p in f["phases"]:
  psha=record(p["packet"])["sha256"]
  p["claim"]["model_receipt_sha256"]=psha;p["receipt"]["model_receipt_sha256"]=psha
  p["returned"]["proposal_sha256"]=psha;rsha=record(p["receipt"])["sha256"]
  p["returned"]["receipt_sha256"]=rsha
  for e in f["workflow"]["events"]:
   if e.get("kind")=="verified_effect_numeric_commit" and e.get("model_run_id")==p["group"][0]["model_run_id"]:
    e["accepted_receipt_sha256"]=rsha
 for name,v in f["records"].items():data["files"][base+name]=record(v)
 for ax in f["observations"]:data["files"][base+"observation-"+ax["observation_id"]+".json"]=record(ax)
 data["files"][base+"hcsn-jd-query.json"]=record(f["workflow"])
 data["files"][gbase+"READY.json"]=record(f["ready"])
 for i,v in enumerate(f["forwards"],1):data["files"][gbase+"FORWARD-%06d.json"%i]=record(v)
 data["files"][gbase+"GPU-CLEANUP.json"]=record(f["clean"])
 f["terminal"]["model_cleanup"]["receipt_sha256"]=data["files"][gbase+"GPU-CLEANUP.json"]["sha256"]
 f["state"]["hcsn_jd_model_generation"]=f["terminal"]["model_cleanup"]["generation"]
 f["state"]["hcsn_jd_evidence_paths"]=M.paths_for(f["terminal"],f["state"]["general_task_id"],data)
 return f
def validate(f):
 seal(f);return M.validate(*(f[k] for k in ("data","state","identity","owner","terminal","control")))
positives=[]
for roles in [
 ("DISMISS_AUTHENTICATION","OPEN_SEARCH","TYPE_QUERY","SEARCH"),
 ("DISMISS_AUTHENTICATION","TYPE_QUERY","SEARCH"),
 ("OPEN_SEARCH","TYPE_QUERY","SEARCH"),("TYPE_QUERY","SEARCH")]:
 f=build(roles);result=validate(f)
 assert result["numeric_policy"]["query_submission_and_fresh_read_verified"]
 assert result["independent_visible_products"]["verified"]
 assert result["independent_visible_products"]["visible_product_count"]==1
 assert result["independent_visible_products"]["products"][0]["displayed_price"]["literal"]=="¥123.00"
 assert result["producer_goal_verified"] is False and result["application_e2e_success_claimed"] is False
 assert f["terminal"]["goal_verified"] is False
 positives.append({"roles":roles,"result":result})
 ok("complete original-input/search/card contract "+",".join(roles))
closed=build(("DISMISS_AUTHENTICATION",));r=validate(closed)
assert not r["numeric_policy"]["query_submission_and_fresh_read_verified"] and r["independent_visible_products"] is None
assert r["producer_goal_verified"] is False and r["verified"] is False
ok("close alone has no query result or business success")
closed["terminal"]["goal_verified"]=True
refuse("close alone cannot promote producer goal",lambda:validate(closed),"JD_PARENT_PARTIAL_UNCHANGED")
for roles in [("DISMISS_AUTHENTICATION","DISMISS_AUTHENTICATION","TYPE_QUERY","SEARCH"),
 ("TYPE_QUERY","DISMISS_AUTHENTICATION","SEARCH")]:
 refuse("auth phase cannot repeat or follow query "+str(roles),lambda roles=roles:validate(build(roles)),
  "JD_AUTHENTICATION_ONE_FIRST_CANDIDATE")
for field,bad in {"selected_head_index":22,"role":"TYPE_QUERY"}.items():
 f=build();f["phases"][0]["group"][0][field]=bad
 refuse("close numeric role/head cannot change "+field,lambda f=f:validate(f))
for field,bad in {"authentication_dismiss_attempted":False,"authentication_performed":True}.items():
 f=build();f["workflow"][field]=bad
 refuse("auth workflow flag "+field,lambda f=f:validate(f))
for key,bad in {"text_utf8_bytes":1,"text_sha256":"0"*64,"action":"type","physical_input":True,
 "requires_human_confirmation":True,"model_issued":False,"actor_kind":"llm","target_sha256":"0"*64,
 "owner_sha256":"0"*64,"generation":"00000000-0000-4000-8000-000000000099","display_id":0}.items():
 f=build()
 for which in ("claim","receipt"):f["phases"][0][which][key]=bad
 refuse("internally rehashed original close receipt "+key,lambda f=f:validate(f))
for side in ("source","fresh","current"):
 for flag in ("ordinary_authentication_surface_restriction","read_only_authentication_restriction"):
  f=build();f["phases"][0][side][flag]["authentication_page"]=side=="current"
  refuse("both current authentication policies required "+side+" "+flag,lambda f=f:validate(f))
for key,bad in {"graph_reads":2,"complete":False,"proof_renewed":True,"input_or_model_replayed":True,
 "freshness_ms":5000,"prepared_node_id":"n2","current_node_path":"0/1","read_deadline_elapsed_ms":0,
 "finished_elapsed_ms":30000}.items():
 f=build();f["phases"][0]["receipt"]["final_input_read"][key]=bad
 refuse("unchanged original final-input validator "+key,lambda f=f:validate(f))
for key,bad in {"description":"登录","resource":"foreign:id/close","password":True,"editable":True,
 "checkable":True,"actions":[2097152],"clickable":False,"text":"同意","hint":"手机号"}.items():
 f=build()
 for side in ("source","fresh"):
  f["phases"][0][side]["nodes"][1][key]=bad
 refuse("current close semantic "+key,lambda f=f:validate(f))
for field in ("read_only_authentication_restriction","ordinary_authentication_surface_restriction"):
 for key,bad in {"observed_dismiss_nodes":[],"graph_sha256":"0"*64,"window_set_sha256":"0"*64,
   "owner_sha256":"0"*64,"grants_action_authority":True}.items():
  f=build();f["phases"][0]["source"][field][key]=bad
  refuse("policy binding "+field+" "+key,lambda f=f:validate(f))
f=build();f["phases"][0]["source"]["read_only_authentication_restriction"]["denied_authentication_nodes"].append("n1")
refuse("policy-denied auth field cannot become close",lambda:validate(f))
f=build();f["phases"][0]["current"]["window_after"]["task_token_id"]="00000000-0000-4000-8000-000000000099"
refuse("fresh close effect must keep original owned task",lambda:validate(f))
f=build();f["phases"][0]["effect"]["effect_readback_condition"]=False
refuse("close effect event must agree with independent current policies",lambda:validate(f))
raw_path=args.original_observation.resolve()
raw=raw_path.read_bytes()
assert C.sha(raw)=="2908920e3072d40304726e36160c0917665b00dd5d28acacf5f78a6f03cb7111"
actual=json.loads(raw)
assert M._authentication_dismisses(actual)[0]["id"]=="n2"
ok("original017 complete AX identifies its already-allowed explicit n2 only")
for n in actual["nodes"]:
 if n["id"]=="n2":continue
 changed=copy.deepcopy(actual)
 for key in ("read_only_authentication_restriction","ordinary_authentication_surface_restriction"):
  changed[key]["observed_dismiss_nodes"]=[n["id"]]
 refuse("original017 other node never substitutes for n2 "+n["id"],lambda changed=changed:M._authentication_dismisses(changed))
parent=ast.parse(PARENT_SOURCE.read_text())
candidate=ast.parse(SOURCE.read_text())
def funcs(t):return {n.name:ast.dump(n,include_attributes=False) for n in t.body if isinstance(n,ast.FunctionDef)}
a,z=funcs(parent),funcs(candidate)
changed={n for n in a if a[n]!=z[n]}
assert changed=={"_observe","_options","_group","_returned","_effect","_policy","validate"},changed
assert set(z)-set(a)=={"_authentication_fields","_authentication_dismisses","_dismiss_observation_ids"}
ok("only seven reviewed consumer functions and three bounded helpers changed")
for name in ("_workflow","_domain","_binding","_target","_owner","_initial_read_recovery","_home_unclaimed_discard",
 "_home_node_unclaimed_discard","_home_recovery_read","_home_return_deadline","_fresh","_proposal","_candidate","allowed_path"):
 assert a[name]==z[name];ok("inherited AST preserved "+name)
report={"schema":"hepta.jd018-authentication-consumer-qualification.v1","pass":True,"checks":checks,
 "check_count":len(checks),"phone_calls":0,"input_or_authentication_operations":0,
 "actual_gpu_operations":0,"synthetic_contract_only":True,"business_success_claimed":False,
 "candidate_sha256":C.sha(SOURCE.read_bytes()),
 "original_final_input_source":str(ORIGINAL_SOURCE),
 "original_final_input_sha256":C.sha(ORIGINAL_SOURCE.read_bytes()),
 "actual017_observation_sha256":C.sha(raw),"new_phone_execution_required":True,
 "full_contract_positives":positives}
out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
(out/"RESULT.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
full=build(("DISMISS_AUTHENTICATION","OPEN_SEARCH","TYPE_QUERY","SEARCH"));seal(full)
export={k:full[k] for k in ("data","state","identity","owner","terminal","control")}
export["fixture_scope"]="HOST synthetic complete contract, never phone success or input authority"
(out/"SYNTHETIC-COMPLETE-CONTRACT.json").write_text(json.dumps(export,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"pass":True,"checks":len(checks),"candidate_sha256":report["candidate_sha256"]}))
