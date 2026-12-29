"""Saved JSON/bytes/integers/Fraction audit; no candidate imports or scientific entries."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import ast,hashlib,json,math,struct,sys,time,zipfile
P=Path(sys.argv[1]);O=P/"originals";S=Path(sys.argv[2]);START=time.monotonic()
checks=[];errors=[];deltas=[];out={"schema":"ndu.video-mix.saved-peer.v1","new_model_curve_solver_risk_entries":0,"new_remote_processes":0,"validation_gamma_fit":False,"test_decompressions":0}
def ck(name,test,detail=None):
 checks.append(dict(name=name,passed=bool(test),detail=detail))
 if not test:raise AssertionError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(n):return (O/n).read_bytes()
def j(n):return json.loads(raw(n))
def pin(n,r):
 b=raw(n);ck("pin:"+n,len(b)==r["bytes"] and sha(b)==r["sha256"]);return b
def F(x):
 if type(x) not in (int,float) or not math.isfinite(x):raise ValueError("finite saved scalar")
 return Fraction(x)
def qr(x):return dict(numerator=str(x.numerator),denominator=str(x.denominator))
def close(n,x,y):
 d=abs(F(x)-y);deltas.append(dict(name=n,absolute=float(d),exact=qr(d)));ck(n,d<=TOL)
def poly(t,g):return F(t["L0"])+2*F(t["B"])*g+F(t["A"])*g*g
def output(r):
 ck("completed output:"+r["file"],r["complete"] and r["written"]==r["bytes"]);pin("output/"+r["file"],r)
try:
 config={}
 for n in ast.parse(raw("source/video_mix/config.py")).body:
  if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in {"TOLERANCE","BATCH","ARMS","SPLITS","EXPECTED"}:config[n.targets[0].id]=ast.literal_eval(n.value)
 TOL=F(config["TOLERANCE"]);ck("original 1e-12",config["TOLERANCE"]==1e-12)
 b=(S/"SOURCE_BUNDLE.json").read_bytes()
 ck("source bundle whole",len(b)==661179 and sha(b)=="a2c836337b49007e60d75fb71f7c8d5da66904ed0e6c4db99cd615af32d53242")
 ck("source Git blob",hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()=="4dd7affedafa71fd7ef8c770123c39abf05d088a")
 source={x["filename"]:x for x in json.loads(b)["files"]};ck("40 source members",len(source)==40)
 for name,r0 in source.items():
  bb=r0["content"].encode();ck("bundle member:"+name,len(bb)==r0["bytes"] and sha(bb)==r0["sha256"])
 sf=j("SOURCE_FREEZE.json");ck("18 plus freeze",len(sf["files"])==sf["source_count"]==18 and sf["deployment_count_including_freeze"]==19)
 for r0 in sf["files"]:
  name=r0["path"];bb=pin(name,r0);ck("original source:"+name,bb==source[name]["content"].encode())
  if name.endswith(".py"):ast.parse(bb,filename=name)
 ck("original freeze",raw("SOURCE_FREEZE.json")==source["SOURCE_FREEZE.json"]["content"].encode())
 deployment=j("control/DEPLOYMENT.original.json");ck("19 deploy",len(deployment["files"])==19)
 for r0 in deployment["files"]:
  name=r0.get("path",r0.get("filename"));ck("deployed:"+name,raw(name)==r0["content"].encode())
 binding=j("INPUT_BINDING.json")
 for r0 in binding["private_inputs"]:pin(r0["destination"],r0)
 oldagg=source["authority/AGGREGATE.original.json"]["content"].encode()
 ck("parent aggregate whole",len(oldagg)==164944 and sha(oldagg)=="9f017a520ac1b78857dc5560e4ce98c51ff8629062ded2bb5dbd8d7fbabd7236")
 (P/"authority/OLD_VIDEO_AGGREGATE.original.json").write_bytes(oldagg)
 out["parent_aggregate_keys"]=list(json.loads(oldagg))
 outer=json.loads((P/"authority/OUTER_RESULT.original.json").read_text())
 bb=pin("output/RESULT.json",outer["scientific_result_pin"]);r=json.loads(bb)
 ck("RESULT whole",len(bb)==451828 and sha(bb)=="ad95dd525abbf0efa2d588e49f6eb12fb8697e2007ddc79991d0da03321f1308")
 remote=json.loads(json.loads((P/"audit/ARCHIVE_FILE_INFO_AFTER.original.json").read_text())["value"]["content"][0]["text"]);rcfg=json.loads((P/"READ_CONFIG.json").read_text())
 ck("remote version/hash after",all(remote[k]==rcfg[v] for k,v in [("version","expected_version"),("sha256","sha256"),("size","size")]))
 for a,b,n in [("original_before","original_after",3),("copy_before","copy_after",3),("source_before","source_after",22),("interpreter_before","interpreter_after",2)]:
  ck(a+"=="+b,outer[a]==outer[b] and len(outer[a])==n)
 ck("runtime before after",outer["launcher_profile"]["runtime_before"]==outer["launcher_profile"]["runtime_after"])
 for v in binding["private_inputs"]:ck("parent metadata:"+v["destination"],all(outer["original_before"][v["destination"]][k]==v[k] for k in ("path","bytes","sha256","metadata_decimal")))
 ck("outer complete",all(outer[k] is True for k in ("complete","capture_complete","scientific_complete","source_input_after_complete")))
 ck("one child",outer["child_attempts"]==len(outer["children"])==1 and outer["children"][0]["returncode"]==0)
 ck("outer errors absent",outer["first_error"] is None and not outer["later_errors"] and not outer["cleanup_errors"])
 ix=j("ARTIFACT_INDEX.json");pin("ARTIFACT_INDEX.json",outer["artifact_index"])
 ck("index rows",ix["rows"]==[x for x in outer["artifact_rows"] if x["member"]!="ARTIFACT_INDEX.json"])
 ck("negative results allowed",ix["positive_quality_not_an_acceptance_gate"] is True)
 ck("282 original checks",len(r["checks"])==282 and all(x["passed"] is True for x in r["checks"]))
 ck("science complete",r["complete"] and r["first_error"] is None and not r["cleanup_errors"])
 ck("runtime",r["runtime"]=={"python":"3.12.3","torch":"2.9.1+cpu"})
 ck("scope flags",r["new_holdout"] is False and r["ndu_choice"] is None and r["old_selected_step0_and_learned_false_preserved"] is True and r["test_pixels_loaded"] is False)
 expected=config["EXPECTED"];ck("count joins",expected==sf["expected_counts"]==r["counts_attempted"]==r["counts_completed"]==outer["actual_counts"])
 ck("exact integer counters",all(type(x) is int and x>=0 for x in expected.values()))
 ck("fixed batch",config["BATCH"]==8 and config["ARMS"]==("residual_hcsn_state","residual_mlp"))
 ck("input same fd",all(x["complete"] and x["before"]==x["after"] for x in r["input_reads"]))
 ck("read sum",sum(x["bytes"] for x in r["input_reads"])==r["read_bytes"])
 for x in r["input_reads"]:pin(x["path"],x)
 ck("no test decompression",[x["member"] for x in r["archive_reads"]]==["manifest.json","UPSTREAM_README.md","ATTRIBUTION.md","train.rgb8","validation.rgb8"] and all(x["complete"] for x in r["archive_reads"]))
 ck("decompression sum",sum(x["bytes"] for x in r["archive_reads"])==r["archive_decoded_bytes"])
 with zipfile.ZipFile(O/"inputs/video_subset.zip") as z:ck("directory only",len(z.infolist())==6 and set(z.namelist())=={"manifest.json","UPSTREAM_README.md","ATTRIBUTION.md","train.rgb8","validation.rgb8","test.rgb8"})
 for x in r["archive_reads"]:
  if x["member"].endswith(".rgb8"):
   e=binding["manifest"]["splits"][x["member"].split(".")[0]]["files"][x["member"]];ck("decoded original:"+x["member"],all(x[k]==e[k] for k in ("bytes","sha256")))
 ck("nine before RESULT",len(r["outputs_before_result"])==9)
 for x in r["outputs_before_result"]:output(x)
 ck("normal write sum",sum(x["bytes"] for x in r["outputs_before_result"] if not x["emergency"])==r["write_bytes_before_result"])
 oi=j("output/OUTPUT_INDEX.json");ck("10 before index",len(oi["outputs"])==10 and oi["includes_index_itself"] is False)
 for x in oi["outputs"]:output(x)
 stdout=json.loads(raw("logs/diagnostic.stdout"));ck("final stdout join",stdout==outer["scientific_stdout"] and stdout["complete"] and stdout["first_error"] is None and not stdout["cleanup_errors"])
 for k in ("result","index"):output(stdout[k])
 ck("final write joins",stdout["normal_written"]==r["write_bytes_before_result"] and stdout["emergency_written"]==len(raw("output/RESULT.json"))+len(raw("output/OUTPUT_INDEX.json")))
 pol=j("output/TRAIN_POLICIES.json");output(r["policy_before_validation"])
 ck("policy source",pol["policies"]==r["policies"] and not pol["validation_loaded"] and not pol["test_loaded"] and pol["fit_only_train"])
 names=[x["file"] for x in r["outputs_before_result"]];ck("write order",names.index("TRAIN_POLICIES.json")<names.index("residual_hcsn_state.validation.prediction.f32le"))
 params={}
 for arm,group in r["parameters"].items():
  ck("parameters unchanged:"+arm,group["before"]==group["after"])
  params[arm]={x["name"]:x for x in group["before"]}
  ck("parameter manifest:"+arm,len(params[arm])==len(group["before"]) and all(x["gradient_is_none"] and not x["requires_grad"] and x["dtype"]=="torch.float32" and x["bytes"]==4*math.prod(x["shape"]) and isinstance(x["object_id"],str) for x in group["before"]))
 calls=r["calls"];ck("826 returned",len(calls)==826 and all(x["started"] and x["returned"] for x in calls))
 groups={k:[x for x in calls if x["kind"]==k] for k in ("linear","stem","full_forward")}
 ck("kinds counts",[len(groups[k]) for k in ("linear","stem","full_forward")]==[742,56,28])
 costs={a:Counter() for a in config["ARMS"]};bad=[]
 for i,x in enumerate(groups["linear"]):
  n=math.prod(x["input_shape"]);w=params[x["arm"]].get(x["name"]+".weight");mac=x["rows"]*x["in_features"]*x["out_features"];bias=x["rows"]*x["out_features"] if x["name"]+".bias" in params[x["arm"]] else 0
  if not(n%x["in_features"]==0 and x["rows"]==n//x["in_features"] and w is not None and w["shape"]==[x["out_features"],x["in_features"]] and x["dense_macs"]==mac and x["bias_adds"]==bias):bad.append(i)
  costs[x["arm"]].update(linear_calls=1,dense_macs=mac,bias_adds=bias)
 ck("742 independent Linear costs",not bad,{"bad_rows":bad})
 for x in groups["stem"]:
  ck("stem tokens",x["sample_tokens"]==x["input_shape"][0]*x["input_shape"][1]);costs[x["arm"]].update(hcsn_stem_calls=1,hcsn_sample_tokens=x["sample_tokens"])
 menu=[]
 for split in ("train","validation"):
  count=len(config["SPLITS"][split])*17
  for arm in config["ARMS"]:menu +=[(arm,split,k,min(8,count-k)) for k in range(0,count,8)]
 ck("28 exact forwards",[(x["arm"],x["split"],x["start"],x["windows"]) for x in groups["full_forward"]]==menu)
 for x in groups["full_forward"]:costs[x["arm"]].update(full_forwards=1,window_presentations=x["windows"],predicted_frames=4*x["windows"])
 totals=sum(costs.values(),Counter());ck("independent sums",all(totals[k]==expected[k] for k in ("linear_calls","dense_macs","bias_adds","hcsn_stem_calls","hcsn_sample_tokens","full_forwards","window_presentations","predicted_frames")))
 ck("2 fits 12 metrics",expected["gamma_fits"]==expected["initializations"]==expected["weight_loads"]==2 and expected["metric_calls"]==12)
 ck("no extra science",all(expected[k]==0 for k in ("backwards","optimizer_updates","test_pixel_loads","ndu_root_calls")))
 summaries=[];caps=[];windows=[];preds=[]
 ck("4 cases",[(c["arm"],c["split"]) for c in r["cases"]]==[(a,s) for s in ("train","validation") for a in config["ARMS"]])
 for c in r["cases"]:
  arm,split=c["arm"],c["split"];label=arm+":"+split;st=c["statistics"];g=st["gamma_evaluated"];gf=F(g);cn=config["SPLITS"][split];nw=len(cn)*17
  ck("case:"+label,c["complete"] and c["step"]==100 and j("output/"+arm+"."+("TRAIN" if split=="train" else "VALIDATION")+".json")==c)
  ck("fixed train gamma:"+label,g==r["policies"][arm]["gamma"] and 0<=g<=1)
  pr=c["prediction"];data=pin("output/"+pr["file"],pr);ck("full prediction shape:"+label,pr["shape"]==[nw,4,3,32,32] and pr["dtype"]=="<f4" and len(data)==nw*4*3*32*32*4)
  count=0;lo=1.0;hi=0.0
  for(v,)in struct.iter_unpack("<f",data):
   if not(math.isfinite(v) and 0<=v<=1):raise ValueError("saved prediction range")
   count+=1;lo=min(lo,v);hi=max(hi,v)
  ck("all coordinates:"+label,count==math.prod(pr["shape"]))
  preds.append(dict(arm=arm,split=split,file=pr["file"],bytes=len(data),sha256=sha(data),coordinates=count,minimum=lo,maximum=hi))
  ck("window identity:"+label,[(x["capture"],x["start"]) for x in st["per_window"]]==[(n,k) for n in cn for k in range(17)])
  ck("capture identity:"+label,[x["capture"] for x in st["per_capture"]]==list(cn) and st["overlap_preserved"])
  for f in ("L0","A","B"):
   close("global window mean:"+label+":"+f,st["aggregate"][f],sum(F(x[f]) for x in st["per_window"])/nw)
   close("global capture mean:"+label+":"+f,st["aggregate"][f],sum(F(x[f]) for x in st["per_capture"])/len(cn))
  ck("nonnegative square means:"+label,all(x["A"]>=0 and x["L0"]>=0 for x in [st["aggregate"],*st["per_capture"],*st["per_window"]]))
  if split=="train":
   policy=r["policies"][arm];A=st["aggregate"]["A"];B=st["aggregate"]["B"]
   ck("training triple:"+arm,policy["training_triple"]==st["aggregate"] and policy["fit_split"]=="train")
   if A==0:gg=0.;branch="identical_choose_COPY";ck("zero A",B==0 and st["identical_to_COPY"])
   elif B>=0:gg=0.;branch="nonnegative_directional_derivative"
   elif B<=-A:gg=1.;branch="right_endpoint"
   else:gg=-B/A;branch="interior"
   ck("original train fit:"+arm,g==gg and policy["branch"]==branch and policy["gamma_binary64_word"]==struct.pack(">d",g).hex() and not policy["NDU_optimality_claim"] and not policy["exact_machine_optimality_certificate"])
  else:
   ck("validation not fit:"+arm,c["validation_used_for_gamma_fit"] is False and c["old_selected_step"]==0)
   old=next(x for x in binding["old_selected_outcome"] if x["kind"]==arm)
   close("old final global:"+arm,st["metrics"]["final100"]["mse"],F(old["final_validation"]["mse"]))
   close("old COPY global:"+arm,st["metrics"]["COPY"]["mse"],F(old["copy_validation_mse"]))
   for n in cn:close("old final capture:"+arm+":"+n,st["metrics"]["final100"]["per_capture"][n]["mse"],F(old["final_validation"]["per_capture"][n]["mse"]))
   for h in range(4):close("old final horizon:"+arm+":"+str(h),st["metrics"]["final100"]["per_horizon"][h]["mse"],F(old["final_validation"]["per_horizon"][h]["mse"]))
  for ca in st["per_capture"]:
   selected=[x for x in st["per_window"] if x["capture"]==ca["capture"]]
   for f in ("L0","A","B"):
    close("capture window mean:"+label+":"+ca["capture"]+":"+f,ca[f],sum(F(x[f]) for x in selected)/17)
    close("capture horizon mean:"+label+":"+ca["capture"]+":"+f,ca[f],sum(F(x[f]) for x in ca["per_horizon"])/4)
  for name,gg in (("COPY",Fraction(0)),("final100",Fraction(1)),("train_gamma_mixture",gf)):
   m=st["metrics"][name];ck("metric dimensions:"+label+":"+name,m["windows"]==nw and m["frames"]==4*nw and m["pixels"]==nw*4*3*32*32)
   close("quadratic global:"+label+":"+name,m["mse"],poly(st["aggregate"],gg))
   for ca in st["per_capture"]:close("quadratic capture:"+label+":"+name+":"+ca["capture"],m["per_capture"][ca["capture"]]["mse"],poly(ca,gg))
   for h in range(4):close("quadratic horizon:"+label+":"+name+":"+str(h),m["per_horizon"][h]["mse"],sum(poly(ca["per_horizon"][h],gg) for ca in st["per_capture"])/len(cn))
  for key,metric in (("COPY_minus_mixture","train_gamma_mixture"),("COPY_minus_final100","final100")):close("reported gain:"+label+":"+key,st[key],F(st["aggregate"]["L0"])-F(st["metrics"][metric]["mse"]))
  for ca in st["per_capture"]:
   gain=F(ca["L0"])-F(st["metrics"]["train_gamma_mixture"]["per_capture"][ca["capture"]]["mse"]);caps.append(dict(arm=arm,split=split,capture=ca["capture"],gamma=g,loss_triple={k:ca[k] for k in ("L0","A","B")},COPY_minus_mixture=float(gain),exact_saved_difference=qr(gain),mixture_mse=st["metrics"]["train_gamma_mixture"]["per_capture"][ca["capture"]]["mse"]))
  if split=="validation":
   for w in st["per_window"]:
    gain=F(w["L0"])-poly(w,gf);windows.append(dict(arm=arm,capture=w["capture"],start=w["start"],gamma=g,loss_triple={k:w[k] for k in ("L0","A","B")},COPY_minus_mixture=float(gain),exact_saved_polynomial_difference=qr(gain)))
  nd=c["ndu_polynomial_input"];ck("no evaluated NDU:"+label,nd["NDU_evaluations"]==nd["root_calls"]==0 and all(nd[k] is None for k in ("clock_h","rho","lambda","beta","quality_unit_conversion","COPY_full_cost","positive_gamma_full_activation_cost","NDU_optimal_gamma")))
  ck("empirical law:"+label,len(nd["atoms"])==len(cn) and sum(Fraction(a["probability_numerator"],a["probability_denominator"]) for a in nd["atoms"])==1)
  for a,ca in zip(nd["atoms"],st["per_capture"]):ck("saved coefficient interface:"+label+":"+ca["capture"],a["capture"]==ca["capture"] and a["probability_numerator"]==1 and a["probability_denominator"]==len(cn) and a["negative_loss_coefficients"]==[-ca["L0"],-2*ca["B"],-ca["A"]])
  summaries.append(dict(arm=arm,split=split,gamma=g,aggregate=st["aggregate"],MSE={k:v["mse"] for k,v in st["metrics"].items()},COPY_minus_mixture=st["COPY_minus_mixture"],COPY_minus_final100=st["COPY_minus_final100"]))
 ck("all full prediction bytes",sum(x["bytes"] for x in preds)==10027008 and sum(x["coordinates"] for x in preds)==2506752)
 out.update(complete=True,original_science_checks=282,actual_counts=expected,independent_per_arm_costs={a:dict(x) for a,x in costs.items()},parameter_tensors={a:len(x) for a,x in params.items()},summaries=summaries,captures=caps,all_validation_windows=windows,predictions=preds,validation_negative_windows=sum(x["COPY_minus_mixture"]<0 for x in windows),validation_negative_captures=sum(x["split"]=="validation" and x["COPY_minus_mixture"]<0 for x in caps),max_saved_algebra_difference=max(deltas,key=lambda x:x["absolute"]),original_science_elapsed=r["elapsed_seconds"],original_outer_elapsed=outer["wall_seconds"],cost_scope="complete saved nn.Linear weight MAC/bias counts; separate HCSN stem/token counts; not total FLOPs or calibrated utility cost")
except BaseException as e:out.update(complete=False,first_error=dict(type=type(e).__name__,message=str(e)))
finally:
 out.update(checks=checks,check_count=len(checks),saved_arithmetic=deltas,all_passed=out.get("complete",False) and all(x["passed"] for x in checks),audit_elapsed=time.monotonic()-START)
 with(P/"audit/SAVED_AUDIT.json").open("xb")as f:f.write((json.dumps(out,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode())
 print(json.dumps({k:out[k] for k in ("complete","all_passed","check_count","first_error","actual_counts","validation_negative_windows","validation_negative_captures","max_saved_algebra_difference","audit_elapsed") if k in out}))
raise SystemExit(0 if out["all_passed"] else 1)
