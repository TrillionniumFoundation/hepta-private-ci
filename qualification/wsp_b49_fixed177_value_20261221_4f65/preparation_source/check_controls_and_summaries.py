"""One recorded synthetic control and hand-computed summary qualification."""
import copy,gzip,hashlib,json,os,sys,time
from pathlib import Path
from fractions import Fraction as F
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/"source"))
from parent_control import launch
from contract import KEY,ARMS,LAWS,PAIRS,EXPECTED,WATCH_EXPECTED
from terminal_contract import validate_terminals
from capture_observer import ObservingNumpy
from durability import DurableEvidence
from forward_storage import ForwardWriter
from summary_stats import difference_summary,action_matrix,pair_name,aggregate
from numeric_environment import THREAD_ENV
from value_io import need,canonical
start=time.process_time();wall=time.monotonic();out=ROOT/"control_preflight_v2";out.mkdir(mode=0o700)
protocol_path=ROOT/"PROTOCOL_FOR_REVIEW_V2.json";p=json.loads(protocol_path.read_bytes())
protocol_sha=hashlib.sha256(protocol_path.read_bytes()).hexdigest()
need(not p["review_complete"] and not (ROOT/"execution_v1").exists(),"no scientific admission")
for pin in p["source_pins"].values():
 raw=Path(pin["path"]).read_bytes();need(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"frozen sources")
lim=dict(p["limits"]);lim.update(CPU_soft_hard_seconds=[2,3],parent_wall_timeout_seconds=3,TERM_grace_seconds=.1,KILL_reap_seconds=1)
env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8",**{k:"1" for k in THREAD_ENV}}
tests=[("natural_success","print('synthetic_success',flush=True)",0,False),
       ("natural_failure","raise SystemExit(7)",7,False),
       ("timeout_KILL","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);print('ready',flush=True);time.sleep(10)",-9,True)]
controls=[]
for name,code,exit_code,timeout in tests:
 l=dict(lim)
 if timeout:l["parent_wall_timeout_seconds"]=.35
 r=launch([p["Python_binary"]["path"],"-B","-I","-c",code],env,p["workspace_root"],l,out/(name+".stdout"),out/(name+".stderr"))
 (out/(name+".json")).write_bytes(canonical(r)+b"\n")
 need(r["reaped"] and r["exit_code"]==exit_code and r["timed_out"]==timeout and not r["error"],"expected independent fake terminal")
 if timeout:need(r["term_sent"] and r["kill_sent"] and (out/(name+".stdout")).read_text().strip()=="ready","TERM ignored; KILL reaped")
 controls.append({"name":name,**r})
for k in THREAD_ENV:os.environ[k]="1"
import numpy as np
q=np.array([[0,.1,.1,0,.1,-1],[0,-.1,0,0,-.3,-.2],[0,1,2,3,-1,-2]],dtype=np.float64)
mask=np.array([[0,1,1,0,1,0],[0,1,0,0,1,1],[0,0,0,0,1,1]],dtype=bool)
need(np.where(mask,q,-np.inf).argmax(axis=1).tolist()==[1,1,4],"first legal max, negative legal max, illegal score exclusion")
fixture=[{"baseline":[F(0),F(1)],"direct":[F(1),F(0)],"bp":[F(1,2),F(1)]},
         {"baseline":[F(1),F(-1)],"direct":[F(1),F(0)],"bp":[F(2),F(0)]}]
acts=[{"baseline":[1,4],"direct":[4,1],"bp":[1,1]},
      {"baseline":[2,5],"direct":[2,5],"bp":[3,5]}]
counts={"paired_exact_value_difference_rows":0};reports=[]
for i,v in enumerate(fixture):
 reports.append({"case_id":str(i),"states":2,"source_group_key":"fixture_"+str(i),
  "values":{law:{"pairs":{pair_name(a,b):difference_summary(v[a],v[b],0,counts) for a,b in PAIRS}} for law in LAWS},
  "action_changes":{pair_name(a,b):action_matrix(acts[i][a],acts[i][b]) for a,b in PAIRS}})
summary=aggregate(reports);allrow=summary["all_exposed_177"]
need(counts["paired_exact_value_difference_rows"]==24,"hand fixture paired count")
for law in LAWS:
 s=allrow["laws"][law]
 need(s["direct_minus_baseline"]["root_delta_mean_exact"]=="1/2"
  and s["bp_minus_baseline"]["root_delta_mean_exact"]=="3/4"
  and s["direct_minus_bp"]["root_delta_mean_exact"]=="-1/4","hand-computed exact root means")
 need(s["direct_minus_baseline"]["root_sign_counts"]=={"positive":1,"zero":1,"negative":0}
  and s["direct_minus_baseline"]["all_state_sign_counts"]=={"positive":2,"zero":1,"negative":1},"root/state distinction")
 need(s["direct_minus_baseline"]["worst_state_location"]=={"case_id":"0","state_index":1},"negative off-root retained")
m=allrow["action_changes"]["direct_minus_baseline"]
need(m["changed"]==2 and m["matrix"][1][4]==m["matrix"][4][1]==m["matrix"][2][2]==m["matrix"][5][5]==1,"action orientation and unchanged cells")
pp={"path":str(protocol_path),"bytes":protocol_path.stat().st_size,"sha256":protocol_sha}
worker={"schema":"wsp.existing-b49-three-arm.fixed177.actual-value.v1","scientific_key":KEY,"protocol":pp,
 "status":"COMPLETE_EXISTING_THREE_ARM_FIXED177_COMPARISON","scientific_completed":True,"completed_worlds":177,
 "errors":[],"denied_events":[],"partial_streams":{},"counts":dict(EXPECTED),"baseline_observer_counts":dict(WATCH_EXPECTED),
 "new_deployment_admission":False,"historical_B49_rejections_retained":True,"all_worlds_already_exposed":True,
 "Fresh6_read":False,"evaluation_law_claimed_candidate_own":False,"automatic_retry":False}
entry={"schema":"wsp.b49-fixed177.worker-entry.v1","scientific_key":KEY,"protocol":pp,
 "status":"WORKER_RETURNED","worker_invoked":True,"scientific_completed":True,"worker_counts":dict(EXPECTED)}
cases=[("valid",entry,worker,True),("list_entry",[1],worker,False),("list_worker",entry,[1],False),("missing_entry",None,worker,False)]
for name,key,value in [("empty_counts","counts",{}),("list_counts","counts",[]),("partial","partial_streams",{"x":1}),
 ("missing_world","completed_worlds",176),("wrong_key","scientific_key","wrong"),("worker_failure","scientific_completed",False),
 ("nonempty_errors","errors",["failure"]),("wrong_protocol","protocol",{}),("list_watch","baseline_observer_counts",[])]:
 w=copy.deepcopy(worker);w[key]=value;cases.append((name,entry,w,False))
w=copy.deepcopy(worker);w["counts"]["native_calls"]=False;cases.append(("boolean_count",entry,w,False))
e=copy.deepcopy(entry);e["worker_counts"]=[];cases.append(("entry_count_disagreement",e,worker,False))
terminal_tests=[]
for name,e,w,expected in cases:
 verdict=validate_terminals(e,w,pp);need(verdict["passed"] is expected,"strict malformed terminal case "+name)
 terminal_tests.append({"name":name,"expected_pass":expected,"verdict":verdict})
z=np.arange(48,dtype=np.float64);h=np.full(48,.125,dtype=np.float64);received=[]
class FakeNumpy:
 ndarray=np.ndarray
 dtype=staticmethod(np.dtype)
 def tanh(self,x):received.append(x);return h
cost={k:0 for k in WATCH_EXPECTED};observer=ObservingNumpy(FakeNumpy(),cost)
observer.begin_row({"synthetic":True});answer=observer.tanh(z);saved,(zb,hb)=observer.finish_row()
need(answer is h and saved is h and len(received)==1 and received[0] is z and zb==z.tobytes() and hb==h.tobytes(),"same argument and return object observation")
evidence=DurableEvidence(out/"synthetic_hidden_storage",8192,4096)
stream=ForwardWriter(evidence,"nested/H48.f64le.gz",384);stream.append(hb);stream.checkpoint();stream.append(hb);sp=stream.finish()
need(gzip.decompress((evidence.root/sp["path"]).read_bytes())==hb+hb and sp["uncompressed_bytes"]==768
 and sp["rows"]==2 and sp["record_bytes"]==384,"hidden record compression exact")
result={"status":"PASS_SYNTHETIC_CONTROL_AND_HAND_SUMMARIES","protocol_sha256":protocol_sha,
 "fake_child_processes":3,"fake_results":controls,"synthetic_masked_argmax_calls":1,"synthetic_argmax_rows":3,
 "hand_exact_difference_rows":24,"parent_CPU_seconds":time.process_time()-start,
 "fake_child_CPU_seconds":sum(r["child_CPU_seconds"] for r in controls),"wall_seconds":time.monotonic()-wall,
 "actual_model_parses":0,"Actor_calls":0,"DP_calls":0,"scientific_execution_directory_exists":(ROOT/"execution_v1").exists(),
 "strict_terminal_tests":terminal_tests,"synthetic_observer_argument_return_identity_checks":1,
 "synthetic_hidden_records":2,"synthetic_hidden_original_NumPy_tanh_calls":0,"hand_summary":summary}
(out/"RESULT.json").write_bytes(canonical(result)+b"\n")
print(json.dumps({k:v for k,v in result.items() if k not in ("hand_summary","fake_results","strict_terminal_tests")}))
