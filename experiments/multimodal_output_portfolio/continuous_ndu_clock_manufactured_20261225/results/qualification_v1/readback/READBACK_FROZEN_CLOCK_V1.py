"""Read saved clock evidence; no scientific-source import, solver or formula call."""
import hashlib,json,math,os,pathlib,struct,time,traceback,zipfile
BASE=pathlib.Path("/home/qian-qi/work/ndu-continuous-clock-grid-29c21622-20261225-v1")
ROOT=BASE/"first_qualification_q1"
OUT=BASE/"first_qualification_q1_readback"
COMMIT="9e31b15344edcd6b02cc0f368c5b25e3c0c81690"
SOURCE="d6273ca78b0a1b69cb5ee615e9d5f5a5fcd442549cc90f63f95a8ef276af2629"
ARCHIVE="48f86c959c86d47fd9fb43bb8b71fedfb75a38d74e68249fa09806025855e64e"
NODE=struct.Struct("<dddHH")
REF=struct.Struct("<dd")
WORK_KEYS=("entered","completed","equation_evaluations","derivative_evaluations","newton_or_bisection_updates")
COUNTS={"polynomial_point_rechecks":0,"stored_neighbor_tanh_rechecks":0,
        "solver_calls":0,"manufactured_formula_calls":0,"scientific_source_imports":0}
START=time.monotonic()

def require(ok,label,detail=None):
 if not ok:raise AssertionError((label,detail))
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def load(name):
 return json.loads((ROOT/name).read_bytes(),parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def write(name,value):
 raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with (OUT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return identity(raw)
def event(phase,**fields):
 raw=json.dumps({"phase":phase,**fields},sort_keys=True,allow_nan=False)+"\n"
 with (OUT/"READBACK_EVENTS.jsonl").open("a",encoding="utf-8") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
def same(a,b,label):
 require(struct.pack("<d",a)==struct.pack("<d",b),label,{"observed":a,"saved":b})
def coeff(h,variant):
 scale=1. if variant=="reaction_unscaled" else h
 return 1+scale*.2,scale*.1,(h if variant=="risk_extra_h" else 1.)*.25
def known_rhs(left,right,h,variant):
 COUNTS["stored_neighbor_tanh_rechecks"]+=1
 risk=coeff(h,variant)[2]
 return (left+right)/2-risk*math.tanh((right-left)/2)**2
def root_check(rhs,h,variant,value,residual,updates,evaluations):
 a,b,_=coeff(h,variant)
 require(all(math.isfinite(v) for v in (rhs,value,residual)),"root finite")
 require(abs(rhs)<=8 and 0<=updates<=64 and evaluations==updates+1,"root domain/count")
 COUNTS["polynomial_point_rechecks"]+=1
 w=abs(value)
 check=(-1. if rhs<0 else 1.)*((a+b*w*w)*w-abs(rhs))
 same(check,residual,"signed cubic residual word")
 require(abs(residual)<=2.**-49*max(1.,abs(rhs)),"retained residual tolerance")
 require(value==0 or rhs==0 or value*rhs>0,"root sign")
def root_dict(rhs,h,variant,row):
 root_check(rhs,h,variant,row["value"],row["residual"],row["iterations"],row["evaluations"])
def add_root(work,row):
 work["entered"]+=1;work["completed"]+=1
 work["equation_evaluations"]+=row["evaluations"]
 work["derivative_evaluations"]+=row["iterations"]
 work["newton_or_bisection_updates"]+=row["iterations"]

def main():
 OUT.mkdir(exist_ok=False)
 report={"status":"started","science_replayed":False}
 try:
  receipt=json.loads((BASE/"first_qualification_q1.RECEIPT.json").read_bytes())
  zpath=BASE/"first_qualification_q1.original.zip"
  zraw=zpath.read_bytes()
  require(len(zraw)==11083917 and hashlib.sha256(zraw).hexdigest()==ARCHIVE,"original zip identity")
  manifest=load("FILE_MANIFEST.json")
  expected=manifest["files"]
  archive_rows={}
  with zipfile.ZipFile(zpath) as z:
   require(z.testzip() is None,"all ZIP CRC")
   require(len(z.namelist())==68 and len(set(z.namelist()))==68,"unique archive count")
   require(set(z.namelist())==set(expected)|{"FILE_MANIFEST.json"},"archive member set")
   for name in z.namelist():
    raw=z.read(name);disk=(ROOT/name).read_bytes()
    require(raw==disk,"archive/local byte identity",name)
    row=identity(raw);archive_rows[name]=row
    if name in expected:require(row==expected[name],"manifest member identity",name)
  require(len(expected)==67 and manifest["members"]==67,"payload count")
  source_raw=(ROOT/"source/SOURCE_MANIFEST.json").read_bytes()
  require(hashlib.sha256(source_raw).hexdigest()==SOURCE,"source manifest")
  sm=json.loads(source_raw)
  for name,row in sm["files"].items():
   require(identity((ROOT/"source"/name).read_bytes())==row,"complete frozen source",name)
  result=load("science/RESULT.json");process=load("science/PROCESS.json")
  admission=load("science/ADMISSION.json");execution=load("EXECUTION.json")
  require(result["source_commit"]==COMMIT and result["source_manifest"]==SOURCE,"scientific identity")
  require(result["passed"] and result["completed"] and process["passed"],"original scientific completion")
  require(execution["exit_code"]==0 and not execution["timeout"] and execution["termination_confirmed"],"original exit")
  require(receipt["passed"] and receipt["original_archive"]["transport_cap_passed"],"original transport")
  require(load("science/RESULT_BEFORE_FINAL_ASSERT.json")==result,"result pre-assert identity")
  require(load("science/GRID_STUDY_BEFORE_ASSERT.json")==result["grid_summary"],"grid pre-assert identity")
  event("archive_source_admission_checked",payloads=67,archive_members=68,source_members=len(sm["files"]))
  refs={}
  for m in (8,16,32,64):
   raw=(ROOT/("science/reference_M"+str(m)+".bin")).read_bytes()
   require(len(raw)==(m*m+1)*m*REF.size,"reference layout",m)
   values=list(REF.iter_unpack(raw));refs[m]=values
   require(all(math.isfinite(v) and math.isfinite(r) and abs(v)<=.5 and abs(r)<=3 for v,r in values),"retained reference domain",m)
  scalar=load("science/SCALAR_QUALIFICATION.json")
  require(len(scalar["roots"])==72 and len(scalar["refusals"])==12,"scalar matrix")
  totals={k:0 for k in WORK_KEYS};max_oracle_difference=0.
  for row in scalar["roots"]:
   root=row["returned_root"];root_dict(row["rhs"],row["h"],row["variant"],root)
   error=abs(root["value"]-row["reference"])
   same(error,row["absolute_error"],"saved Decimal comparison")
   require(error<=5e-13,"saved scalar difference")
   max_oracle_difference=max(max_oracle_difference,error)
   add_root(totals,root)
   require(row["work"]==totals,"scalar cumulative work")
  for row in scalar["refusals"]:
   require(row["error"]=="ValueError" and row["before"]==row["after"]==totals,"pre-root refusal")
  same(max_oracle_difference,result["scalar"]["maximum_reference_error"],"maximum saved scalar reference difference")
  local=load("science/LOCAL_CONSISTENCY.json")
  require(len(local["rows"])==20,"local matrix")
  for row in local["rows"]:
   m=row["M"];h=1/(m*m);v=row["variant"]
   if row["kind"]=="manufactured_x0":
    left=refs[m][m+m-1][0];right=refs[m][m+1][0]
    rhs=known_rhs(left,right,h,v)
    exact,forcing=refs[m][0]
   else:
    require(row["kind"]=="constant_reaction","local case")
    rhs=exact=.3;forcing=.2*.3+.1*.3**3
   root_dict(rhs,h,v,row["root"])
   defect=(row["root"]["value"]+h*forcing-exact)/h
   same(defect,row["defect_over_h"],"local defect from retained reference")
   add_root(totals,row["root"])
  event("scalar_and_local_saved_records_checked",scalar_roots=72,local_roots=20,refusals=12)
  cases=[];grid_nodes=0;global_residual=0.
  for item in result["grid_summary"]["cases"]:
   name=item["case"];m=item["M"];n=m*m;h=1/n;variant=item["variant"]
   require(load("science/"+name+"_RESULT_BEFORE_ASSERT.json")==item,"case result identity",name)
   raw=(ROOT/("science/"+name+"_terminal.bin")).read_bytes()
   require(len(raw)==8*m,"terminal layout",name)
   prior=list(struct.unpack("<"+"d"*m,raw))
   require(raw==struct.pack("<"+"d"*m,*(x[0] for x in refs[m][n*m:(n+1)*m])),"terminal reference words",name)
   raw=(ROOT/("science/"+name+"_layers.bin")).read_bytes()
   require(len(raw)==NODE.size*n*m,"layer layout",name)
   records=NODE.iter_unpack(raw)
   max_error=max_abs=max_residual=0.;worst=None
   work={k:0 for k in WORK_KEYS}
   for time_index in range(n-1,-1,-1):
    current=[]
    for j in range(m):
     value,w,residual,updates,evaluations=next(records)
     require(all(math.isfinite(x) for x in (value,w,residual)),"layer finite",name)
     rhs=known_rhs(prior[(j-1)%m],prior[(j+1)%m],h,variant)
     root_check(rhs,h,variant,w,residual,updates,evaluations)
     same(w+h*refs[m][time_index*m+j][1],value,"saved forcing update")
     require(abs(value)<=.5+3*(1-time_index/n)+1e-10,"retained stability")
     error=abs(value-refs[m][time_index*m+j][0])
     if error>max_error:
      max_error=error;worst={"n":time_index,"j":j,"t":time_index/n,"x":j/m}
     max_abs=max(max_abs,abs(value));max_residual=max(max_residual,abs(residual))
     current.append(value)
     add_root(work,{"iterations":updates,"evaluations":evaluations})
    prior=current
   require(next(records,None) is None,"no extra records",name)
   errors=[prior[j]-refs[m][j][0] for j in range(m)]
   final_sup=max(map(abs,errors));final_rms=math.sqrt(math.fsum(x*x for x in errors)/m)
   for key,value in (("final_sup_error",final_sup),("final_rms_error",final_rms),("space_time_sup_error",max_error),("maximum_absolute_value",max_abs),("maximum_cubic_residual",max_residual)):
    same(value,item[key],"case summary "+key)
   require(worst==item["worst_location"] and work==item["work"],"case location/work",name)
   require(work["entered"]==m*n and work["completed"]==m*n,"case root count")
   for key in totals:totals[key]+=work[key]
   grid_nodes+=m*n;global_residual=max(global_residual,max_residual)
   check={"case":name,"records":m*n,"raw_bytes":len(raw),"work":work,
          "final_sup_error":final_sup,"final_rms_error":final_rms,"maximum_residual":max_residual,
          "all_root_residual_words_and_forcing_updates_match":True,"all_summary_words_match":True}
   cases.append(check);event("saved_case_checked",**check)
  require(len(cases)==12 and grid_nodes==898560,"complete grid matrix")
  require(totals==result["work"]==process["work"],"full retained root ledger")
  require(totals["completed"]==898652 and COUNTS["polynomial_point_rechecks"]==898652,"total roots")
  require(COUNTS["stored_neighbor_tanh_rechecks"]==898572,"point-check count")
  reference_records=sum(len(v) for v in refs.values())
  require(reference_records==299640 and result["formula_entered"]==result["formula_returned"]==299652,"formula/reference counts")
  journal=[json.loads(x) for x in (ROOT/"science/journal.jsonl").read_text().splitlines()]
  require(len(journal)==200 and [x["sequence"] for x in journal]==list(range(200)),"journal sequence")
  phases={}
  for row in journal:phases[row["phase"]]=phases.get(row["phase"],0)+1
  require(phases=={"scalar_return_before_oracle":72,"scalar_comparison_before_assert":72,
   "refusal_before_assert":12,"local_return_before_diagnostic":12,"constant_return_before_diagnostic":8,
   "before_grid_case":12,"grid_case_complete":12},"journal phase counts")
  byvariant={v:[x for x in result["grid_summary"]["cases"] if x["variant"]==v] for v in ("correct","risk_extra_h","reaction_unscaled")}
  errors=[x["final_sup_error"] for x in byvariant["correct"]]
  rates=[math.log(errors[i]/errors[i+1],2) for i in range(3)]
  require(rates==result["grid_summary"]["correct_final_sup_orders"],"saved convergence orders")
  gates={"correct_final_error_strictly_decreases":all(errors[i]>errors[i+1] for i in range(3)),
   "correct_fine_final_error_below_0_01":errors[-1]<.01,
   "last_two_observed_orders_in_1_to_3":all(1<=r<=3 for r in rates[-2:]),
   "wrong_risk_fine_error_exceeds_four_times_correct":byvariant["risk_extra_h"][-1]["final_sup_error"]>4*errors[-1],
   "wrong_reaction_fine_error_exceeds_four_times_correct":byvariant["reaction_unscaled"][-1]["final_sup_error"]>4*errors[-1]}
  require(gates==result["grid_summary"]["preregistered_empirical_checks"] and all(gates.values()),"empirical gates")
  report.update(status="passed",source_commit=COMMIT,source_manifest=SOURCE,
   archive={"bytes":len(zraw),"sha256":ARCHIVE,"payload_members":67,"total_members":68,"all_CRC_SHA_local_bytes":True},
   source_members=len(sm["files"]),scalar_roots=72,local_roots=20,grid_roots=grid_nodes,refusals=12,
   root_ledger=totals,reference_records=reference_records,formula_counter=299652,
   raw_binary_bytes=sum(row["bytes"] for name,row in archive_rows.items() if name.endswith(".bin")),
   journal_events=len(journal),journal_phases=phases,cases=cases,correct_sup_orders=rates,
   maximum_grid_residual=global_residual,maximum_saved_scalar_oracle_difference=max_oracle_difference,
   checks=gates,point_recheck_operations=COUNTS,
   environmental_scope="same actual native host; no scientific-source import or solver/Decimal-oracle/manufactured-formula replay",
   retention_limit="Errors and local diagnostics checked against retained reference values; 12 earlier local formula outputs are not separately raw-recorded and are matched through the same planned points in retained grid reference. No new analytic/libm formula evaluation or rigorous interval claim.",
   original_scientific_seconds=result["scientific_wall_seconds"],original_native_seconds=receipt["native_total_seconds_through_archive"],
   original_CPU_seconds=process["usage"][0]+process["usage"][1])
  write("ARCHIVE_IDENTITIES.json",{"files":archive_rows})
 except BaseException as error:
  report.update(status="failed",error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc(),point_recheck_operations=COUNTS)
 report["readback_seconds"]=time.monotonic()-START
 pin=write("READBACK_RESULT.json",report)
 print(json.dumps({"status":report["status"],"result":pin,"point_recheck_operations":COUNTS,"readback_seconds":report["readback_seconds"]},sort_keys=True))
 return 0 if report["status"]=="passed" else 1

if __name__=="__main__":
 raise SystemExit(main())
