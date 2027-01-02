#!/usr/bin/env python3
"""Functional numerical/contract tests. Synthetic cases are never training or held-out episodes."""
from pathlib import Path
import argparse,copy,hashlib,json,math,struct,subprocess,sys
p=argparse.ArgumentParser()
for k in ("root","candidate","experiment","out"):p.add_argument("--"+k,required=True)
a=p.parse_args();R=Path(a.root);D=Path(a.candidate);E=Path(a.experiment);O=Path(a.out);O.mkdir(mode=0o700)
sys.path[:0]=[str(D/"source"),str(R/"hcsn-renewal-phone-adapter-candidate-r1/source")]
import masked_readout as m
import historical_plan as hp
from historical_sources import load_corpus
from phone_stem_contracts import Refused
checks=[];negatives=[]
def ok(name,v):
    if not v:raise AssertionError(name)
    checks.append(name)
def reject(name,fn,code):
    try:fn()
    except (m.EditRefused,Refused) as e:
        actual=getattr(e,"code",str(e));ok(name,actual==code);negatives.append({"name":name,"code":actual});return
    raise AssertionError(name+": accepted")
def emit(path,v):
    with path.open("x") as f:f.write(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n")
def pin(p):
    b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def js(p):return json.loads(p.read_bytes())
def zero():return [[0.0]*71 for unused in range(28)]
def vector(*pairs):
    x=[0.0]*71
    for j,v in pairs:x[j]=v
    return x
def sample():
    x=[vector((0,1)),vector((1,1)),vector((0,1),(2,1))]
    y=[[None]*28 for unused in x];t=[[False]*28 for unused in x];p=[[True]*28 for unused in x]
    y[0][21]=1.0;t[0][21]=True;p[0][21]=False;p[2][21]=False
    return zero(),x,y,t,p
b,x,y,t,pr=sample();w,raw,report=m.masked_edit(b,x,y,t,pr)
expected=1/(1+m.RIDGE)
ok("analytic one-row ridge",abs(w[21][0]-expected)<1e-7)
ok("unknown is not pinned to zero",m.outputs(w,x)[2][21]>.99)
ok("explicit protection exactly retained",m.outputs(w,x)[1][21]==0)
ok("all25 untrained rows unchanged",all(w[h]==b[h] for h in range(28) if h not in (21,22,23)))
ok("fact columns zero",all(row[68]==row[69]==0 for row in w))
ok("actual F32 storage roundtrip",len(raw)==7952 and m.as_f32(w)[1]==raw)
ok("numerical fit no business grant",report["f32_local_fit_pass"] and not report["business_adoption_allowed"])
ok("unknown metric counted independently",report["f32"]["unknown_unconstrained_coordinates"]==1)
q=sample();q[0][21][1]=.25
w2,unused,r2=m.masked_edit(*q)
ok("explicit nonzero baseline protection",m.outputs(w2,q[1])[1][21]==.25)
ok("one supervised coordinate only",r2["f32"]["target_count"]==1)
b2,x2,y2,t2,p2=sample();x2[1]=x2[0].copy()
w3,unused,r3=m.masked_edit(b2,x2,y2,t2,p2)
ok("inconsistent protection remains honest failure",not r3["f32_local_fit_pass"] and r3["f32"]["max_target_residual"]==1)
ok("conflict does not loosen threshold",r3["f32_fit_atol"]==1e-4 and r3["protection_atol"]==1e-4)
sp=m.projected_spectrum([vector((0,1)),vector((1,1))])
ok("orthogonal spectrum",sp["singular_values"]==[1,1] and sp["condition_number"]==1 and sp["identifiable_rank"]==2)
sp=m.projected_spectrum([[1,0],[1,1e-6]])
ok("near parallel min singular",abs(sp["min_singular_value"]-1e-6/math.sqrt(2))<1e-18)
ok("near parallel condition",abs(sp["condition_number"]/2e6-1)<1e-10)
sp=m.projected_spectrum([[1,0],[1,0]])
ok("duplicate target rank reported",sp["identifiable_rank"]==1 and sp["min_singular_value"]==0 and sp["condition_unbounded"])
basis,bi=m.row_basis([[1,0,0],[2,0,0],[0,1,0]])
ok("protection duplicates not extra rank",bi["rank"]==2)
ok("protection nullspace",m.project([1,2,3],basis)==[0,0,3])
for name,mut,code in (
 ("implicit zero target",lambda q:q[2][1].__setitem__(21,0.0),"UNSUPERVISED_TARGET_MUST_BE_ABSENT"),
 ("false label",lambda q:q[2][0].__setitem__(21,0.0),"ONLY_VERIFIED_POSITIVE_ACTION_COORDINATES"),
 ("model score label",lambda q:q[2][0].__setitem__(21,.9),"ONLY_VERIFIED_POSITIVE_ACTION_COORDINATES"),
 ("target/protection overlap",lambda q:q[4][0].__setitem__(21,True),"TARGET_AND_PROTECTION_MUST_BE_DISJOINT"),
 ("integer target mask",lambda q:q[3][0].__setitem__(21,1),"EXACT_BOOLEAN_MASK"),
 ("integer protection mask",lambda q:q[4][0].__setitem__(21,0),"EXACT_PROTECTION_MASK"),
 ("NaN feature",lambda q:q[1][0].__setitem__(0,float("nan")),"FEATURE_ROWS71"),
 ("old64 feature",lambda q:q[1].__setitem__(0,[0.0]*64),"FEATURE_ROWS71"),
 ("trained unknown head",lambda q:q[0][27].__setitem__(0,1.0),"UNTRAINED_HEADS_REMAIN_ZERO"),
 ("receipt shortcut",lambda q:q[0][21].__setitem__(68,1.0),"FACT_COLUMNS_NOT_PHONE_ACTIONS"),
 ("nonF32 prior",lambda q:q[0][21].__setitem__(0,.1),"ORIGINAL_READOUT_F32_STORAGE")):
    q=sample();mut(q);reject(name,lambda q=q:m.masked_edit(*q),code)
q=sample();q[2][0][21]=None;q[3][0][21]=False
reject("zero target set",lambda:m.masked_edit(*q),"AT_LEAST_ONE_REAL_TARGET_REQUIRED")
q=sample();q[2][0][21]=None;q[3][0][21]=False;q[2][0][20]=1.0;q[3][0][20]=True;q[4][0][20]=False
reject("no executed OBSERVE label",lambda:m.masked_edit(*q),"ONLY_VERIFIED_POSITIVE_ACTION_COORDINATES")
for value in (0,-1,True,float("nan"),2):
    reject("ridge "+str(value),lambda value=value:m.masked_edit(*sample(),ridge=value),"POSITIVE_BOUNDED_RIDGE")
reject("no unreported spectrum approximation",lambda:m.projected_spectrum([[1],[1],[1]]),"BOUNDED_IDENTIFIABILITY_ROWS")
A=R/"hcsn-renewal-phone-adapter-candidate-r1"
corpus=load_corpus(R,A/"corpus-pins.private.json")
raw,plan=hp.prepare(corpus);pre=js(E/"before.json");post=js(E/"after.json")
features,targets,mask,protect,keys=hp.masked_targets(pre,plan,corpus)
ok("exact frozen binary plan",raw==(E/"events.private.bin").read_bytes())
ok("5 targets and618 protections",sum(sum(x) for x in mask)==5 and sum(sum(x) for x in protect)==618)
ok("21 unknown action coordinates",sum(not a and not b for x,y in zip(mask,protect) for a,b in zip(x,y))==21)
ok("one full train and one whole protect episode",len(plan["episodes"])==2 and sum(x["partition"]=="train" for x in plan["episodes"])==1 and all(x["whole_episode"] for x in plan["episodes"]))
ok("JD effect is protection annotation not training label",sum(x["partition"]=="protect" for x in plan["labels"])==1)
ok("no future receipt in supervised candidate",all(x["future_effect_not_in_candidate_x0"] and not x["model_output_used_as_target"] for x in plan["labels"]))
reject("JSON not sealed corpus",lambda:hp.prepare({"verified":True}),"ACTUAL_SEALED_CORPUS_REQUIRED")
for name,mut in (
 ("target changed",lambda p:p["labels"][0].update(target=0.0)),
 ("protection relabeled",lambda p:p["episodes"][1].update(partition="train")),
 ("effect hash changed",lambda p:p["labels"][0].update(fact_sha256="0"*64)),
 ("invent target on unused row",lambda p:next(v for v in p["candidates"].values() if v["supervision"] is None).update(supervision={"head":21,"target":1})),
 ("source pin changed",lambda p:next(iter(p["source_events"].values()))["source_evidence_sha256"].__setitem__(0,"0"*64))):
    bad=copy.deepcopy(plan);mut(bad)
    reject("original plan "+name,lambda bad=bad:hp.masked_targets(pre,bad,corpus),"MASKED_PLAN_MUST_MATCH_ORIGINAL_SEALED_CORPUS")
bad=copy.deepcopy(pre);bad["input_sha256"]="0"*64
reject("replay wrong input",lambda:hp.masked_targets(bad,plan,corpus),"ACTUAL_REPLAY_PLAN_JOIN")
bad=copy.deepcopy(pre);bad["rows"][0]["role"]="SET_TEXT"
reject("replay wrong candidate role",lambda:hp.masked_targets(bad,plan,corpus),"REPLAY_CANDIDATE_IDENTITY")
q=js(E/"RESULT.json");fit=js(E/"FIT.json");contract=js(E/"CONSTRAINTS-BEFORE-SOLVE.private.json")
ok("actual experiment passes fixed local gate",q["pass"] and q["actual_java_f32_max_target_residual"]<=1e-4 and q["actual_java_f32_max_protection_delta"]<=1e-4)
ok("actual F32 thresholds not relaxed",fit["f32_fit_atol"]==fit["protection_atol"]==1e-4)
ok("actual numerical row counts",pre["kernel_forward_calls"]==post["kernel_forward_calls"]==23 and len(pre["rows"])==23)
ok("6 original branch adoptions and7 facts",pre["verified_branch_adoptions"]==6 and pre["receipt_steps"]==7)
ok("state and clock exact before/after",pre["transitions"]==post["transitions"] and pre["finals"]==post["finals"])
for before,after in zip(pre["rows"],post["rows"]):
    x=dict(before);y=dict(after);x.pop("phone_output28");y.pop("phone_output28")
    ok("exact numeric row "+before["event_id"]+":"+str(before["row_index"]),x==y)
ok("zero initialization explicit",set((E/"phone-readout-before.f32le").read_bytes())=={0})
stored=struct.unpack("<1988f",(E/"phone-readout-edited.f32le").read_bytes())
ok("F32 protected weights exact",all(stored[h*71+c]==0 for h in range(28) for c in range(71) if h not in (21,22,23) or c in (68,69)))
ok("original ACT rules stay receipt-only",all(r["original_stem_output28"][20:24]==[-r["receipt"],r["receipt"],.5 if r["receipt"]==0 else 0,-1] for r in post["rows"]))
ok("constraint freeze bound before solve",pin(E/"CONSTRAINTS-BEFORE-SOLVE.private.json")==fit["constraints_before_solve"]==q["constraints_before_solve"] and contract["frozen_before_solve"])
ok("target/source hashes retained",all(x["source_refs"] for x in contract["coordinates"]) and sum(len(x["targets"]) for x in contract["coordinates"])==5)
ok("rank and conditioning reported",all("projected_design" in h and h["projected_design"]["identifiable_rank"]<=h["target_count"] and h["remaining_unidentified_dimensions"]>0 for h in fit["head_reports"]))
ok("underdetermined not called generalization",not q["generalization_claimed"] and not q["business_adoption_allowed"] and q["independent_complete_success_heldout"]==0)
ok("r1 failure remains false",not js(R/"hcsn-renewal-masked-readout-candidate-r1/experiment-r1/RESULT.json")["pass"])
# Corrupt copies of the actual binary plan/weights exercise the actual frozen-JAR consumer.
data=(E/"events.private.bin").read_bytes();pos=8
def integer():
    global pos
    v=struct.unpack_from(">i",data,pos)[0];pos+=4;return v
def text():
    global pos
    n=integer();s=data[pos:pos+n].decode();pos+=n;return s
episodes=integer();offsets=[];deadlines=[]
for ep in range(episodes):
    identity=text();pos+=1;dp=pos;deadline=struct.unpack_from(">q",data,pos)[0];pos+=8;deadlines.append((dp,deadline))
    count=integer()
    for n in range(count):
        ordinal=integer();kp=pos;kind=integer();eid=text();semantic=text();tp=pos;pos+=8;ap=pos;adopt=integer();sp=pos;sign=integer()
        row={"kind":kind,"kind_offset":kp,"time":tp,"adopt":ap,"sign":sp,"episode":ep,"ordinal":ordinal,"features":[]}
        if kind==1:
            count2=integer()
            for unused in range(count2):
                role=text();pos+=1;row["features"].append(pos);pos+=256
        offsets.append(row)
ok("complete plan offset parser",pos==len(data))
J=O/"java-negatives";J.mkdir();baseargv=js(E/"before.ARGV.json")
def jreject(name,expected,changed=None,weights=None,argv_change=None):
    folder=J/name;folder.mkdir();argv=baseargv.copy()
    if changed is not None:
        pp=folder/"events.bin";pp.write_bytes(changed);argv[7]=str(pp);argv[8]=pin(pp)["sha256"]
    if weights is not None:
        pp=folder/"weights.f32le";pp.write_bytes(weights);argv[9]=str(pp);argv[10]=pin(pp)["sha256"]
    if argv_change:argv_change(argv)
    emit(folder/"ARGV.json",argv);r=subprocess.run(argv,capture_output=True,text=True)
    (folder/"stdout.txt").write_text(r.stdout);(folder/"stderr.txt").write_text(r.stderr)
    ok("actual JVM "+name,r.returncode!=0 and expected in r.stderr)
    emit(folder/"RESULT.json",{"expected_rejection":True,"returncode":r.returncode,"expected_error":expected,
      "stdout":pin(folder/"stdout.txt"),"stderr":pin(folder/"stderr.txt")})
    negatives.append({"name":"actual JVM "+name,"code":expected})
def patch(fmt,offset,value):
    out=bytearray(data);struct.pack_into(fmt,out,offset,value);return bytes(out)
batch=next(x for x in offsets if x["kind"]==1);effect=next(x for x in offsets if x["kind"]==2)
retired=next(x for x in offsets if x["kind"]==4)
jreject("intent_as_receipt","candidate neutral receipt",patch(">d",batch["features"][0],1.0))
jreject("candidate_claims_effect","candidate has no receipt or adoption",patch(">i",batch["sign"],1))
jreject("wrong_selected_branch","effect links pending original selected row",patch(">i",effect["adopt"],1))
jreject("retirement_failure_fact","retired and unknown are neutral",patch(">i",retired["sign"],-1))
jreject("expired_original_event","original event clock and deadline",patch(">q",batch["time"],deadlines[0][1]))
jreject("partial_episode_set","exact historical episode count",patch(">i",8,1))
jreject("trailing_bytes","no trailing replay input",data+b"x")
jreject("bad_input_sha","bounded exact replay input",argv_change=lambda a:a.__setitem__(8,"0"*64))
jreject("wrong_reference_classpath_claim","actual frozen reference CodeSource",argv_change=lambda a:a.__setitem__(11,a[5]))
wb=bytearray((E/"phone-readout-edited.f32le").read_bytes());struct.pack_into("<f",wb,(21*71+68)*4,1.0)
jreject("phone_fact_shortcut","protected untrained rows and receipt columns",weights=bytes(wb))
wb=bytearray((E/"phone-readout-edited.f32le").read_bytes());struct.pack_into("<f",wb,(27*71)*4,1.0)
jreject("untrained_row_edit","protected untrained rows and receipt columns",weights=bytes(wb))
wb=bytearray((E/"phone-readout-edited.f32le").read_bytes());struct.pack_into("<f",wb,(21*71)*4,float("nan"))
jreject("nonfinite_weights","finite stored readout",weights=bytes(wb))
# No original source or historical evidence has been rewritten by the fixtures.
ok("original binary still byte exact",(E/"events.private.bin").read_bytes()==data)
ok("original experiment report unchanged",pin(E/"RESULT.json")["sha256"]=="4a76de0bab2542c7de5e5dcda00dd97a551ba7810c5acb932af11a00f63aa34c")
result={"schema":"hepta.phone-stem.masked-edit-host-qualification.v2","pass":True,
 "scope":"Functional solver, original typed historical plan, actual JVM replay refusal and exact pre/post state checks",
 "checks":len(checks),"check_names":checks,"negative_controls":negatives,"original_experiment":pin(E/"RESULT.json"),
 "test_source":pin(Path(__file__)),"source_files":[pin(p) for p in sorted((D/"source").glob("*")) if p.is_file()],
 "synthetic_solver_examples_are_not_training_or_holdout":True,"actual_positive_training_coordinates":5,
 "actual_negative_training_coordinates":0,"independent_complete_success_holdout":0,
 "phone_calls":0,"business_adoption_allowed":False,"generalization_claimed":False,
 "original_model_and_production_files_unchanged":True}
emit(O/"RESULT.json",result);print(json.dumps({"pass":True,"checks":len(checks),"negatives":len(negatives),"result":pin(O/"RESULT.json")}))
