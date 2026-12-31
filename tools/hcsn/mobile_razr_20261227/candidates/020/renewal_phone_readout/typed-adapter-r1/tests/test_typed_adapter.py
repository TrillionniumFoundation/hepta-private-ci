#!/usr/bin/env python3
"""HOST tests of real historical bytes and typed events. Negative fixtures never become training data."""
from pathlib import Path
import argparse,copy,dataclasses,hashlib,json,subprocess,sys,threading
p=argparse.ArgumentParser()
for k in ("root","candidate","out"):p.add_argument("--"+k,required=True)
a=p.parse_args();R=Path(a.root);D=Path(a.candidate);O=Path(a.out);O.mkdir(mode=0o700)
sys.path.insert(0,str(D/"source"))
import phone_stem_contracts as c
import historical_sources as h
checks=[];negatives=[]
def ok(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name)
def reject(name,fn,code):
    try:fn()
    except c.Refused as e:
        ok(name,e.code==code);negatives.append({"name":name,"code":e.code});return
    raise AssertionError(name+": accepted")
def emit(path,value):
    with path.open("x") as f:f.write(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
def pin(path):
    b=path.read_bytes();return {"path":str(path),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def js(path):return json.loads(Path(path).read_bytes())
M=D/"corpus-pins.private.json";m=js(M);corpus=h.load_corpus(R,M)
ids=corpus.episodes();success=corpus.successful_episodes()
ok("two original episodes",len(ids)==2);ok("one complete success",len(success)==1)
ni=success[0];ji=next(x for x in ids if x!=ni);rows=[];by={}
for identity in ids:
    l=corpus.ledger(identity,historical_only=True)
    by[identity]=[l.encode(e) for e in corpus.events(identity)];rows+=by[identity]
ok("17 actual events",len(rows)==17)
cr=[r for e in rows for r in e.get("candidate_rows",[])]
ok("16 candidate rows",len(cr)==16);ok("all intent slots neutral",all(r["features32"][0]==0 for r in cr))
ok("7 original positive receipts",sum(e.get("receipt_input")==1 for e in rows)==7)
ok("0 invented negative receipts",sum(e.get("receipt_input")==-1 for e in rows)==0)
for kind in ("unknown","retired"):
    neutral=[e for e in by[ji] if e["kind"]==kind]
    ok(kind+" neutral fact preserved",len(neutral)==1 and neutral[0]["receipt_input"]==0 and neutral[0]["receipt_features32"] is None and neutral[0]["last_verified_receipt_before"]==neutral[0]["last_verified_receipt_after"]==1)
ok("no live authority or kernel state",all(e["historical_only"] and not e["grants_action_authority"] and not e["numeric_state_commit_allowed"] and not e["kernel_execution_performed"] and e["new_runtime_core_id"] is None for e in rows))
ok("BACK is not CLICK supervision",all(e["supervision"]==[] for e in by[ni] if e.get("semantic_role")=="leave_created_editor"))
ok("6 factual annotations",sum(len(e.get("supervision",[])) for e in rows)==6)
for identity in ids:
    for event,out in zip(corpus.events(identity),by[identity]):
        if event.kind=="candidate_batch":
            ok("31 slots preserved "+event.event_id,all(list(r[0][1:])==z["features32"][1:] for r,z in zip(event.rows,out["candidate_rows"])))
        elif out["receipt_input"]:
            ok("isolated receipt "+event.event_id,out["receipt_features32"]==[float(out["receipt_input"])]+[0.0]*31)
reject("private corpus",lambda:c.VerifiedCorpus(None,[]),"VERIFIED_CORPUS_CONSTRUCTOR_PRIVATE")
reject("private event",lambda:c.VerifiedEvent(None,None,None,0,"effect",0,"x"),"VERIFIED_EVENT_CONSTRUCTOR_PRIVATE")
reject("no live ledger",lambda:corpus.ledger(ni,historical_only=False),"LIVE_ADAPTER_NOT_IMPLEMENTED")
reject("JSON not authority",lambda:corpus.ledger(ni,historical_only=True).encode({"verified":True}),"VERIFIED_EVENT_CAPABILITY_REQUIRED")
reject("cross-task event",lambda:corpus.ledger(ni,historical_only=True).encode(corpus.events(ji)[0]),"ORIGINAL_EVENT_OBJECT_REQUIRED")
reject("wrong order",lambda:corpus.ledger(ni,historical_only=True).encode(corpus.events(ni)[1]),"EVENT_REPLAY_OR_ORDER")
l=corpus.ledger(ni,historical_only=True);l.encode(corpus.events(ni)[0])
reject("duplicate event",lambda:l.encode(corpus.events(ni)[0]),"EVENT_REPLAY_OR_ORDER")
l=corpus.ledger(ni,historical_only=True)
for e in corpus.events(ni):l.encode(e)
reject("closed episode",lambda:l.encode(corpus.events(ni)[-1]),"EXPORT_EPISODE_CLOSED")
reject("never dispatch",lambda:l.authorize_dispatch(),"NO_LIVE_DISPATCH_AUTHORITY")
l=corpus.ledger(ji,historical_only=True);tr=[]
def worker():
    try:l.encode(corpus.events(ji)[0])
    except c.Refused as e:tr.append(e.code)
t=threading.Thread(target=worker);t.start();t.join()
ok("thread custody",tr==["ORIGINAL_EXPORT_THREAD_REQUIRED"])
sp=corpus.source_pins;sp[0]["sha256"]="0"*64
ok("source defensive copy",corpus.source_pins[0]["sha256"]!="0"*64)
out=corpus.ledger(ni,historical_only=True).encode(corpus.events(ni)[0]);out["candidate_rows"][0]["features32"][0]=1
ok("output cannot mutate input",corpus.ledger(ni,historical_only=True).encode(corpus.events(ni)[0])["candidate_rows"][0]["features32"][0]==0)
try:corpus.events(ni)[0].kind="effect"
except dataclasses.FrozenInstanceError:checks.append("immutable token")
else:raise AssertionError("mutable token")
ev=next(e for e in corpus.events(ni) if e.supervision)
ok("immutable labels",type(ev.supervision) is tuple and type(ev.supervision[0]) is tuple)
# Trusted private test fixtures only: never exported as original evidence.
b=c.Binding("fixture","fixture-task","0"*64,"fixture-gen","fixture-runtime","1"*64,1000)
def event(k,o,t,i):return {"kind":k,"outcome":o,"elapsed_ms":t,"event_id":i,"evidence_sha256":("2"*64,)}
def fixture(events):
    v=c.VerifiedCorpus(c._SEAL,[]);v._add(c._SEAL,b,events,False);return v
def encode_fixture(events):
    v=fixture(events);l=v.ledger("fixture",historical_only=True);return [l.encode(e) for e in v.events("fixture")]
fr=encode_fixture([event("effect",c.Outcome.VERIFIED_FAILURE,10,"a"),event("retired",c.Outcome.RETIRED_UNCLAIMED,11,"b"),event("unknown",c.Outcome.UNKNOWN,12,"c")])
ok("synthetic failure vocabulary",fr[0]["receipt_features32"]==[-1.0]+[0.0]*31)
ok("synthetic neutral retains failure",all(e["last_verified_receipt_after"]==-1 and e["receipt_features32"] is None for e in fr[1:]))
reject("unknown is not failure",lambda:encode_fixture([event("unknown",c.Outcome.VERIFIED_FAILURE,1,"a")]),"UNKNOWN_IS_NOT_FAILURE")
reject("retirement is not failure",lambda:encode_fixture([event("retired",c.Outcome.VERIFIED_FAILURE,1,"a")]),"RETIREMENT_IS_NOT_FAILURE")
reject("effect cannot be unknown",lambda:encode_fixture([event("effect",c.Outcome.UNKNOWN,1,"a")]),"VERIFIED_FACT_KIND_REQUIRED")
reject("original deadline exclusive",lambda:encode_fixture([event("effect",c.Outcome.VERIFIED_SUCCESS,1000,"a")]),"ORIGINAL_EVENT_CLOCK_OR_DEADLINE")
reject("monotonic event clock",lambda:encode_fixture([event("effect",c.Outcome.VERIFIED_SUCCESS,20,"a"),event("effect",c.Outcome.VERIFIED_SUCCESS,10,"b")]),"ORIGINAL_EVENT_CLOCK_OR_DEADLINE")
f=fixture([event("effect",c.Outcome.VERIFIED_SUCCESS,10,"a")]);g=fixture([event("effect",c.Outcome.VERIFIED_SUCCESS,10,"a")])
reject("issuer cannot cross",lambda:f.ledger("fixture",historical_only=True).encode(g.events("fixture")[0]),"VERIFIED_EVENT_CAPABILITY_REQUIRED")
base=list(corpus.events(ni)[0].rows[0][0])
for name,index,value,code in (("bool",1,True,"OLD_FEATURE_DOMAIN"),("NaN",1,float("nan"),"OLD_FEATURE_DOMAIN"),("range",1,2,"OLD_FEATURE_DOMAIN"),("nonF32",1,.1,"OLD_FEATURE_F32_STORAGE"),("intent",0,0,"ORIGINAL_INTENT_AND_BIAS_CONTRACT")):
    r=base.copy();r[index]=value;reject("feature "+name,lambda r=r:c.original_features(r),code)
ad=c.edit_admission(corpus,train=[ni],protect=[ji],holdout=[],target_source="unprovided",feature71_materialized=False)
ok("business admission blocked by holdout",not ad["admitted"] and "NO_INDEPENDENT_COMPLETE_SUCCESS_HELDOUT" in ad["blockers"])
reject("episode leakage",lambda:c.edit_admission(corpus,train=[ni],protect=[ji],holdout=[ni],target_source="unprovided",feature71_materialized=False),"EPISODE_LEAKAGE")
reject("model output not target",lambda:c.edit_admission(corpus,train=[ni],protect=[ji],holdout=[],target_source="model_heads",feature71_materialized=False),"MODEL_OUTPUT_IS_NOT_ENVIRONMENT_TARGET")
reject("unproven71 replay claim",lambda:c.edit_admission(corpus,train=[ni],protect=[ji],holdout=[],target_source="verified_environment_effects",feature71_materialized=True),"UNTRUSTED_FEATURE71_MATERIALIZATION_CLAIM")
v=c.validate_readout_matrix([[0.0]*71],[[0.0]*28],[[True]*28])
ok("shape grants nothing",v=={"shape_valid":True,"evidence_validated":False,"edit_admitted":False,"business_model_qualified":False})
reject("old64 not71",lambda:c.validate_readout_matrix([[0.0]*64],[[0.0]*28],[[True]*28]),"FEATURE71_SHAPE_DOMAIN")
reject("partial target needs new solver",lambda:c.validate_readout_matrix([[0.0]*71],[[0.0]*28],[[True]+[False]*27]),"PARTIAL_TARGET_REQUIRES_EXPLICIT_MASKED_SOLVER")
reject("mask exact boolean",lambda:c.validate_readout_matrix([[0.0]*71],[[0.0]*28],[[1]*28]),"TARGET_MASK")
reject("F32 overflow",lambda:c.validate_readout_matrix([[0.0]*71],[[1e100]*28],[[True]*28]),"F32_TARGET_UNREPRESENTABLE")
def read(s):return js(s.get("host_path",s["path"]))
su=read(m["sources"]["notes_summary"]);ac=read(m["sources"]["notes_acceptance"])
no={s["path"]:(read(s),s["sha256"]) for s in ac["original_files"]}
nb="files/general-app-v1/"+ac["task_id"]+"/"
nw,ns=next(v for k,v in no.items() if k.startswith(nb) and v[0].get("schema")=="hepta.notally-write-workflow.v1")
nt=no[nb+"RESULT.json"][0];nf=[v for v in no.values() if v[0].get("stage")=="gpu_forward_completed" and v[0].get("task_id")==ac["task_id"]]
jo={s["logical"]:(read(s),s["sha256"]) for s in m["jd_originals"]}
jw,jsha=next(v for k,v in jo.items() if k.endswith("/hcsn-jd-query.json"))
jb="files/general-app-v1/"+jw["task_id"]+"/";jt=jo[jb+"RESULT.json"][0]
jf=[v for v in jo.values() if v[0].get("stage")=="gpu_forward_completed" and v[0].get("task_id")==jw["task_id"]]
before=c.digest([su,ac,nw,nt,no,nf,jw,jt,jo,jf])
def nn(name,mut,code):
    v=copy.deepcopy([su,ac,nw,nt,no,nf,ns]);mut(v);reject("original Notes mutation "+name,lambda:h._verify_notes(*v),code)
def ne(v,i=0):return [e for e in v[2]["hcsn_policy"]["events"] if e["kind"]=="independent_effect_readback"][i]
nn("acceptance absent",lambda v:v[1].update(historical_business_effects_verified=False),"ORIGINAL_HISTORICAL_ACCEPTANCE_REQUIRED")
nn("authority claimed",lambda v:v[1].update(grants_input_or_cleanup_authority=True),"HISTORICAL_ONLY_BOUNDARY")
nn("helper replaced",lambda v:v[0]["host_verification"].update(unmodified_C18_pure_helpers=["other"]),"ORIGINAL_HELPERS_RETAINED")
nn("live rejection erased",lambda v:v[0]["original_live_consumer"].update(accepted=True),"ORIGINAL_LIVE_REJECTION_RETAINED")
nn("goal absent",lambda v:v[3].update(goal_verified=False),"NOTES_REAL_TERMINAL_GOAL")
nn("physical input",lambda v:v[2].update(physical_input_count=1),"NOTES_LOCAL_BACKGROUND_SCOPE")
nn("effect unverified",lambda v:ne(v).update(verified=False),"NOTES_FRESH_EFFECT_JOIN")
nn("title mismatch",lambda v:ne(v)["actual_observation"].update(title_sha256="0"*64),"NOTES_EFFECT_FIELD_HASHES")
nn("effect clock changed",lambda v:ne(v)["actual_observation"].update(completed_elapsed_ms=0),"NOTES_FRESH_EFFECT_JOIN")
nn("BACK fake commit",lambda v:ne(v,3).update(numeric_state_committed=True),"NOTES_BACK_NOT_MODEL_CLICK")
nn("selected state changed",lambda v:ne(v).update(state_sha256="0"*64),"NOTES_EFFECT_SELECTED_STATE")
nn("GPU state changed",lambda v:v[5][0][0]["numeric"]["state_after"].__setitem__(0,0.0),"NUMERIC_ARRAY_JOIN")
def jn(name,mut,code):
    v=copy.deepcopy([jw,jt,jo,jf,jsha]);mut(v);reject("original JD mutation "+name,lambda:h._verify_jd(*v),code)
def je(v,k):return next(e for e in v[0]["events"] if e["kind"]==k)
def jr(v):return v[2][jb+"attempt-"+je(v,"original_dispatch_returned")["attempt_id"]+".result.json"][0]
def ja(v,after=False):
    e=je(v,"verified_effect_numeric_commit" if after else "actual_hcsn_numeric_candidate")
    return v[2][jb+"observation-"+e["observation_id"]+".json"][0]
def rc(v,key,value):
    jr(v)[key]=value;je(v,"original_dispatch_returned")["receipt"][key]=value
jn("auth performed",lambda v:v[0].update(authentication_performed=True),"JD_ACTUAL_PARTIAL_SCOPE")
jn("false goal relabeled",lambda v:v[1].update(goal_verified=True),"JD_FAILED_GOAL_NOT_NEGATIVE_EFFECT")
jn("click rejected",lambda v:rc(v,"accepted",False),"JD_ORIGINAL_ACCEPTED_CLICK")
jn("model receipt differs",lambda v:rc(v,"model_receipt_sha256","0"*64),"JD_PROPOSAL_EXACT_SHA")
jn("display differs",lambda v:rc(v,"display_id",0),"HISTORICAL_SCOPE_MISMATCH")
jn("owner differs",lambda v:rc(v,"owner_sha256","0"*64),"HISTORICAL_SCOPE_MISMATCH")
jn("auth remains",lambda v:ja(v,True)["ordinary_authentication_surface_restriction"].update(authentication_page=True),"JD_AUTH_SCOPE_AND_FRESH_FALSE")
jn("UID differs",lambda v:ja(v,True)["ordinary_authentication_surface_restriction"].update(full_uid=1010488),"JD_AUTH_SCOPE_AND_FRESH_FALSE")
def fc(v,key,value):
    jr(v)["final_input_read"][key]=value;je(v,"original_dispatch_returned")["receipt"]["final_input_read"][key]=value
jn("proof renewed",lambda v:fc(v,"proof_renewed",True),"JD_ORIGINAL_FINAL_INPUT_GUARDS")
jn("deadline crossed",lambda v:fc(v,"finished_elapsed_ms",jr(v)["final_input_read"]["read_deadline_elapsed_ms"]),"JD_ORIGINAL_CLOCK_NO_RENEWAL")
def password(v):
    nid=jr(v)["proposed_node_id"];next(n for n in ja(v)["nodes"] if n["id"]==nid)["password"]=True
jn("password close node",password,"JD_REAL_CLOSE_NODE")
for key in ("claim_stamp_seen","retired_proposal_dispatch_attempted","numeric_state_committed","input_replayed","old_proposal_deadline_extended","dispatch_gate_replaced","task_or_lease_replaced"):
    jn("retired "+key,lambda v,key=key:je(v,"unclaimed_home_proposal_retired_for_new_round").update({key:True}),"JD_UNCLAIMED_RETIREMENT_BOUNDARY")
jn("post-retire commit",lambda v:je(v,"fresh_home_new_round_read").update(numeric_state_committed=True),"JD_NO_POST_RETIRE_COMMIT")
ok("original fixtures unchanged",before==c.digest([su,ac,nw,nt,no,nf,jw,jt,jo,jf]))
bad=O/"untrusted.json";emit(bad,{"verified":True})
reject("untrusted manifest",lambda:h.load_corpus(R,bad),"TRUSTED_CORPUS_MANIFEST_REQUIRED")
temp=O/"private-fixture";temp.mkdir();f=temp/"source.json";f.write_text("{}")
s={"path":"/original-fixture/source.json","bytes":2,"sha256":"0"*64}
reject("wrong byte SHA",lambda:h._read(temp,Path("/original-fixture"),s,{},[]),"ORIGINAL_SOURCE_SHA_CHANGED")
(temp/"link.json").symlink_to(f)
s={"path":"/original-fixture/link.json","bytes":2,"sha256":hashlib.sha256(b"{}").hexdigest()}
reject("symlink original",lambda:h._read(temp,Path("/original-fixture"),s,{},[]),"REGULAR_CANONICAL_SOURCE_REQUIRED")
argv=[sys.executable,"-I","-B",str(D/"source/export_audited_phone_episodes.py"),"--root",str(R),"--manifest",str(M),"--out",str(O/"actual-export")]
emit(O/"export.ARGV.json",argv)
run=subprocess.run(argv,capture_output=True,text=True)
(O/"export.stdout.txt").write_text(run.stdout);(O/"export.stderr.txt").write_text(run.stderr)
ok("actual CLI export exit0",run.returncode==0)
exp=js(O/"actual-export/RESULT.json")
ok("CLI provenance and refusal",exp["pass"] and exp["source_file_closure_count"]==len(corpus.source_pins) and not exp["edit_admission"]["admitted"])
raw=(O/"actual-export/EPISODES.json").read_text()
ok("note literals not exported",ac["title"] not in raw and ac["content"] not in raw)
if type(jw.get("owner_request")) is str and len(jw["owner_request"])>5:ok("owner literal not exported",jw["owner_request"] not in raw)
result={"schema":"hepta.phone-stem.typed-adapter-host-qualification.v1","pass":True,
"scope":"Actual historical source byte closure and typed codec. Synthetic negatives are not training data.",
"checks_passed":len(checks),"checks":checks,"negative_controls":negatives,
"actual_source_file_closure_count":len(corpus.source_pins),"actual_complete_successful_episodes":1,
"independent_complete_successful_holdout":0,"actual_positive_receipts":7,"actual_negative_receipts":0,
"synthetic_failure_vocabulary_tested":True,"synthetic_failure_added_to_corpus":False,
"actual_export":pin(O/"actual-export/RESULT.json"),
"source_files":[pin(x) for x in sorted((D/"source").glob("*.py"))],"test_source":pin(Path(__file__)),
"corpus_manifest":pin(M),"original_notes_312_checks_recounted":False,"phone_calls":0,"kernel_forward_calls":0,
"model_weights_edited":False,"live_currentness_or_action_authority_verified":False,"business_model_qualified":False}
emit(O/"RESULT.json",result)
print(json.dumps({"pass":True,"checks":len(checks),"negatives":len(negatives),"result":pin(O/"RESULT.json")},sort_keys=True))
