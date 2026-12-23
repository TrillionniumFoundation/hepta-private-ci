import hashlib,json,math,os,pathlib,resource,struct,sys,time
from fractions import Fraction as F

BASE=pathlib.Path(sys.argv[1]);START=time.perf_counter_ns();CPU=time.process_time_ns()
OUTPUT_BYTES=0
WORK={"dot_calls":0,"dot_scalar_products":0,"nearest_even_checks":0,"neighbor_reads":0,"inward_nextafter_calls":0,"fraction_input_reads":0,"max_reported_fraction_bits":0}
def watch():
    if time.perf_counter_ns()-START>100_000_000_000:raise TimeoutError("declared_wall_watchdog")
def stamp():return (time.perf_counter_ns(),time.process_time_ns())
def cost(s):return {"wall_ns":time.perf_counter_ns()-s[0],"process_cpu_ns":time.process_time_ns()-s[1],"max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
def record(x):
    if isinstance(x,F):
        bits=max(abs(x.numerator).bit_length(),x.denominator.bit_length())
        WORK["max_reported_fraction_bits"]=max(WORK["max_reported_fraction_bits"],bits)
        if bits>8192:raise ArithmeticError("reported_fraction_bit_cap")
        return {"numerator_hex":hex(x.numerator),"denominator_hex":hex(x.denominator)}
    if isinstance(x,dict):return {k:record(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [record(v) for v in x]
    return x
def fr(x):
    WORK["fraction_input_reads"]+=1
    y=F(int(x["numerator_hex"],0),int(x["denominator_hex"],0));record(y);return y
def dot(a,b):
    WORK["dot_calls"]+=1;WORK["dot_scalar_products"]+=len(a)
    return sum((x*y for x,y in zip(a,b)),F(0))
def need(ok,name):
    if not ok:raise AssertionError(name)
def rawread(p):return p.read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(x):return (json.dumps(record(x),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def put(name,b):
    global OUTPUT_BYTES
    need(OUTPUT_BYTES+len(b)<=8388608,"aggregate_output_byte_cap")
    OUTPUT_BYTES+=len(b)
    with open(BASE/name,"xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {"name":name,"bytes":len(b),"sha256":sha(b),"lines":len(b.splitlines())}
def nearest_even(x):
    y=float(x);need(math.isfinite(y),"nonfinite_rounded_target")
    lo=math.nextafter(y,-math.inf);hi=math.nextafter(y,math.inf);WORK["neighbor_reads"]+=2
    need(math.isfinite(lo) and math.isfinite(hi),"nonfinite_rounding_neighbor")
    fy=F.from_float(y);lm=(F.from_float(lo)+fy)/2;um=(fy+F.from_float(hi))/2
    even=(struct.unpack(">Q",struct.pack(">d",y))[0]&1)==0
    need((x>lm or (x==lm and even)) and (x<um or (x==um and even)),"nearest_even_certificate")
    WORK["nearest_even_checks"]+=1
    return y
def source_ok(v):
    raw=rawread(pathlib.Path(v["path"]))
    need(len(raw)==v["bytes"] and sha(raw)==v["sha256"],"source_byte_identity")
    return json.loads(raw)

freeze=json.loads(rawread(BASE/"FREEZE_BINDING.json"))
for e in freeze["files"]:
    b=rawread(BASE/e["name"]);need(len(b)==e["bytes"] and sha(b)==e["sha256"],"frozen_input_identity")
input_raw=rawread(BASE/"INPUTS.json");need(len(input_raw)<=524288,"input_byte_cap")
inp=json.loads(input_raw);plan=json.loads(rawread(BASE/"PLAN.json"))
need(plan["seeds"]==[7103,8207,9301] and plan["k_values"]==list(range(8)),"fixed_inputs")
beta=fr(inp["beta"]);r=fr(inp["radius"]);need(beta==F(1,2**20) and r==F(1,16),"fixed_constants")
saved=source_ok(inp["source_result"]);need(saved["schema"]=="hepta.root-priority-direction.exact-algebra.v1","source_schema")
source_check_cost=cost((START,CPU));checks=[];certificates=[];compact_by_seed={};outputs=[]
for item in inp["seeds"]:
    prep=stamp();seed=item["seed"];source_entry=next(s for s in saved["seeds"] if s["seed"]==seed)
    try:
        p=source_ok(item["proposal_source"]);lp=next(v for v in source_entry["results"] if v["name"]=="half_reference_guard")
        need(item["gradients"]==[p["gradients"][n] for n in ["root_net_CE","mean_quality","minus_mean_pixel_error"]],"gradient_binding")
        need(item["original_bias_hex"]==p["original_bias_hex"],"bias_binding")
        for key,expected in [("d_lp",lp["primal_direction"]),("d_ref",source_entry["diagnostics"]["reference"]["direction"]),("margins",lp["margins"]),("lp_linear_products",lp["linear_products"]),("reference_products",source_entry["diagnostics"]["reference"]["products"])]:
            need(item[key]==expected,"saved_field_binding_"+key)
        need(item["original_stored_declared_margin_feasible"]==lp["stored"]["stored_declared_margin_feasible"],"prior_failure_binding")
        if seed==9301:need(item["original_stored_declared_margin_feasible"] is False,"prior_failure_preserved")
        need(lp["primal_dual_equal"] is True and item["lp_primal_dual_equal"] is True,"prior_lp_certificate")
        bf=[float.fromhex(x) for x in item["original_bias_hex"]];need(all(math.isfinite(x) for x in bf),"finite_original_bias")
        b=[F.from_float(x) for x in bf];g=[[fr(x) for x in row] for row in item["gradients"]]
        dl=[fr(x) for x in item["d_lp"]];dr=[fr(x) for x in item["d_ref"]];m=[fr(x) for x in item["margins"]]
        need(len(b)==len(dl)==len(dr)==64 and all(len(row)==64 for row in g),"fixed_dimension")
        vl=[dot(row,dl) for row in g];vr=[dot(row,dr) for row in g]
        need(vl==[fr(x) for x in item["lp_linear_products"]] and vr==[fr(x) for x in item["reference_products"]],"saved_products")
        need(max(map(abs,dl))<=r and max(map(abs,dr))<=r,"direction_radius")
        need(all(m[i]>0 and vr[i+1]==2*m[i] and vl[i+1]>=m[i] for i in range(2)),"strict_guard_reference")
        need(vl[0]>=vr[0]>0,"root_reference_value")
        db=[(1-beta)*dl[j]+beta*dr[j] for j in range(64)]
        vb=[dot(row,db) for row in g];lp_slack=[vl[i+1]-m[i] for i in range(2)]
        beta_slack=[beta*x for x in m];ideal_slack=[vb[i+1]-m[i] for i in range(2)]
        need(ideal_slack==[(1-beta)*lp_slack[i]+beta_slack[i] for i in range(2)],"mixed_guard_identity")
        loss=beta*(vl[0]-vr[0]);need(vl[0]-vb[0]==loss and 0<=loss<beta*vl[0],"mixed_root_loss_identity")
        norm1=[sum(map(abs,row),F(0)) for row in g]
        cert={"schema":"hepta.interior-guard-patch.seed-certificate.v1","seed":seed,"beta":beta,"radius":r,"input":item,"d_beta":db,"lp_products":vl,"reference_products":vr,"mixed_products":vb,"lp_guard_slack":lp_slack,"beta_margin":beta_slack,"mixed_guard_slack":ideal_slack,"root_ideal_loss":loss,"root_relative_ideal_loss":loss/vl[0],"gradient_l1_norms":norm1,"source_binding_passed":True,"original_failure_unchanged":True}
        cert=record(cert);cert["preparation_cost"]=cost(prep);certificates.append(cert)
    except (AssertionError,ArithmeticError,ValueError,OverflowError,StopIteration) as ex:
        cert={"schema":"hepta.interior-guard-patch.seed-certificate.v1","seed":seed,"source_binding_passed":False,"error":type(ex).__name__+":"+str(ex),"preparation_cost":cost(prep)}
        certificates.append(cert)
        for k in range(8):checks.append({"seed":seed,"k":k,"status":"INPUT_CERTIFICATE_REJECTED","error":cert["error"],"algebraic_eligible":False})
        compact_by_seed[seed]={"seed":seed,"certificate_rejected":True,"checks":[c for c in checks if c["seed"]==seed]}
        continue
    compact=[]
    for k in range(8):
        watch();cs=stamp();t=F(1,2**k);limit=t*r;coordinates=[];before=dict(WORK)
        try:
            for j in range(64):
                target=b[j]+t*db[j];initial=nearest_even(target);y=initial;corrected=False
                if abs(F.from_float(y)-b[j])>limit:
                    y=math.nextafter(y,bf[j]);WORK["inward_nextafter_calls"]+=1;corrected=True
                need(math.isfinite(y),"nonfinite_inward_value");step=F.from_float(y)-b[j]
                need(abs(step)<=limit,"one_inward_step_insufficient")
                coordinates.append({"index":j,"initial_hex":initial.hex(),"bias_hex":y.hex(),"inward_corrected":corrected,"actual_step":step,"rounding_error":step-t*db[j]})
            s=[v["actual_step"] for v in coordinates];e=[v["rounding_error"] for v in coordinates]
            ps=[dot(row,s) for row in g];pe=[dot(row,e) for row in g]
            B=[sum((abs(row[j]*e[j]) for j in range(64)),F(0)) for row in g]
            einf=max(map(abs,e));coarse=[z*einf for z in norm1]
            need(all(abs(pe[i])<=B[i]<=coarse[i] for i in range(3)),"rounding_dot_bound")
            need(ps==[t*vb[i]+pe[i] for i in range(3)],"stored_product_identity")
            margin=[t*x for x in m];slack=[ps[i+1]-margin[i] for i in range(2)]
            lower=[t*ideal_slack[i]-B[i+1] for i in range(2)]
            need(all(slack[i]>=lower[i] for i in range(2)),"actual_guard_bound")
            actual_loss=t*vl[0]-ps[0];ideal_loss=t*loss
            need(actual_loss==ideal_loss-pe[0] and abs(actual_loss-ideal_loss)<=B[0],"actual_root_loss_identity")
            root_lower=t*vb[0]-B[0];root_positive=ps[0]>0;guard=[x>=0 for x in slack]
            eligible=all(guard) and root_positive
            if all(guard):need(actual_loss>=0,"scaled_lp_optimality_certificate")
            full={"seed":seed,"k":k,"t":t,"status":"CHECKED","radius":limit,"scaled_margins":margin,"coordinates":coordinates,"actual_products":ps,"actual_products_approx":[float(v) for v in ps],"rounding_products":pe,"rounding_weighted_bounds":B,"rounding_l1_linf_bounds":coarse,"rounding_error_inf":einf,"ideal_guard_slacks":[t*x for x in ideal_slack],"actual_guard_slacks":slack,"guaranteed_guard_lower":lower,"coarse_sufficient_guard":[B[i+1]<=t*beta*m[i] for i in range(2)],"tight_sufficient_guard":[lower[i]>=0 for i in range(2)],"actual_guard":guard,"root_positive":root_positive,"root_guaranteed_lower":root_lower,"root_ideal_loss":ideal_loss,"root_actual_loss":actual_loss,"root_loss_identity_verified":True,"radius_verified":True,"nearest_even_verified":True,"algebraic_eligible":eligible,"armijo_reference_threshold":ps[0]/4,"nextafter_corrections":sum(v["inward_corrected"] for v in coordinates),"changed_coordinates":sum(x!=0 for x in s),"endpoint_evaluated":False}
            full=record(full);full["algebra_cost"]=cost(cs);full["work_delta"]={n:WORK[n]-before[n] for n in before if n!="max_reported_fraction_bits"}
            checks.append(full)
            compact.append({key:full[key] for key in ["seed","k","t","status","radius","scaled_margins","actual_products","actual_products_approx","actual_guard_slacks","coarse_sufficient_guard","tight_sufficient_guard","actual_guard","root_positive","algebraic_eligible","armijo_reference_threshold","nextafter_corrections","changed_coordinates","endpoint_evaluated"]}|{"bias_hex":[v["bias_hex"] for v in full["coordinates"]]})
        except (AssertionError,ArithmeticError,ValueError,OverflowError) as ex:
            fail={"seed":seed,"k":k,"t":record(t),"status":"CHECK_REJECTED","error":type(ex).__name__+":"+str(ex),"algebraic_eligible":False,"partial_coordinates":record(coordinates),"algebra_cost":cost(cs),"endpoint_evaluated":False}
            checks.append(fail);compact.append(fail)
    compact_by_seed[seed]={"schema":"hepta.interior-guard-patch.candidates.v1","seed":seed,"certificate":"CERTIFICATE_"+str(seed)+".json","same_original_bias":True,"checks":compact}
need(len(checks)==24,"all_predeclared_checks_recorded")
for item in inp["seeds"]:source_ok(item["proposal_source"])
source_ok(inp["source_result"])
result={"schema":"hepta.interior-guard-patch.result.v1","plan_sha256":sha(rawread(BASE/"PLAN.json")),"input_sha256":sha(input_raw),"source_result":inp["source_result"],"beta":record(beta),"radius":record(r),"source_check_cost":source_check_cost,"certificates":certificates,"checks":checks,"all_24_recorded":True,"eligible_count":sum(v["algebraic_eligible"] for v in checks),"all_24_actual_guard_passed":all(v.get("actual_guard")==[True,True] for v in checks),"all_24_coarse_sufficient_guard_passed":all(v.get("coarse_sufficient_guard")==[True,True] for v in checks),"original_sources_unchanged":True,"work":dict(WORK),"new_lp_solves":0,"new_model_forward_calls":0,"new_model_reverse_calls":0,"new_npz_reads":0,"new_usps_reads":0,"new_endpoint_evaluations":0,"scope":"Only exact algebra and F64 word checks; no guarantee of actual endpoint acceptance"}
result["algebra_cost_before_final_serialization"]=cost((START,CPU))
outputs.append(put("RESULT.json",dump(result)))
for cert in certificates:outputs.append(put("CERTIFICATE_"+str(cert["seed"])+".json",dump(cert)))
for seed,value in compact_by_seed.items():outputs.append(put("CANDIDATES_"+str(seed)+".json",dump(value)))
execution={"schema":"hepta.interior-guard-patch.execution.v1","status":"completed","cost_through_result_and_certificate_writes":cost((START,CPU)),"cost_scope":"Each algebra_cost includes exact arithmetic and record conversion, excludes JSON encoding and disk writes; total includes source checks and seven result writes","work":dict(WORK),"outputs":outputs,"eligible_count":result["eligible_count"],"all_24_actual_guard_passed":result["all_24_actual_guard_passed"],"all_24_coarse_sufficient_guard_passed":result["all_24_coarse_sufficient_guard_passed"],"new_lp_solves":0,"new_model_forward_calls":0,"new_model_reverse_calls":0,"new_npz_reads":0,"new_usps_reads":0,"new_endpoint_evaluations":0,"original_sources_unchanged":True,"unobserved_internal_integer_peak_bits":None}
outputs.append(put("EXECUTION.json",dump(execution)))
print(json.dumps({"status":"completed","eligible_count":result["eligible_count"],"all_24_recorded":True,"all_24_actual_guard_passed":result["all_24_actual_guard_passed"],"all_24_coarse_sufficient_guard_passed":result["all_24_coarse_sufficient_guard_passed"],"cost":execution["cost_through_result_and_certificate_writes"],"work":WORK,"outputs":outputs,"new_model_calls":0,"new_lp_solves":0},sort_keys=True))
