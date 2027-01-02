"""Saved-result arithmetic and byte join only. No Torch, optimizer, H or new roots."""
import hashlib
import json
import os
from pathlib import Path
from fractions import Fraction as F
import resource
import signal
import traceback

ROOT = Path("/home/agent/ndu-r399-recovery/proof/saved_reconstruction_extractor_v3")
resource.setrlimit(resource.RLIMIT_CPU, (30, 40))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
signal.alarm(45)
REPORT = {"schema":"hepta.saved-output.independent-saved-join.v1",
          "status":"STARTED", "checks":[], "first_error":None,
          "new_tensor_loads":0, "model_calls":0, "optimizer_calls":0,
          "sqrt_calls":0, "H_calls":0, "provider_calls":0}
checks = REPORT["checks"]

def check(label, truth):
    checks.append({"label":label, "passed":bool(truth)})
    if not truth:
        raise AssertionError(label)

def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def decode(v):
    if isinstance(v, dict):
        if set(v) == {"numerator_hex","denominator_hex"}:
            a,b=int(v["numerator_hex"],16),int(v["denominator_hex"],16)
            f=F(a,b)
            if b<=0 or f.numerator!=a or f.denominator!=b:
                raise ValueError("canonical exact rational")
            return f
        return {k:decode(x) for k,x in v.items()}
    if isinstance(v,list):
        return [decode(x) for x in v]
    return v

def encode(v):
    if isinstance(v,F): return {"numerator_hex":hex(v.numerator),"denominator_hex":hex(v.denominator)}
    if isinstance(v,dict): return {k:encode(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)): return [encode(x) for x in v]
    return v

def write_new(name, value):
    raw=(json.dumps(encode(value),sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()
    path=ROOT/name
    path.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        offset=0
        while offset<len(raw):
            n=os.write(fd,raw[offset:])
            if n<=0: raise OSError("zero write")
            offset+=n
        os.fsync(fd)
    finally:
        os.close(fd)
    d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(d)
    finally: os.close(d)
    return pin(raw)

def inner(path):
    value=json.loads((ROOT/path).read_bytes())
    return json.loads(next(x["text"] for x in value["content"] if x["type"]=="text"))

def same_read(a,b,label):
    check(label+".pin",a["observed"]==b["observed"])
    check(label+".path",a["path"]==b["path"])
    check(label+".identity",a["before"]==b["after"])

def walk_reads(v,label):
    if isinstance(v,dict):
        if {"before","after","path_after","observed","bytes_read","status"} <= set(v):
            check(label+".complete",v["status"]=="COMPLETE")
            check(label+".stable",v["before"]==v["after"]==v["path_after"])
            check(label+".full",v["bytes_read"]==v["observed"]["bytes"]==v["before"]["size"])
        for k,x in v.items(): walk_reads(x,label+"."+k)
    elif isinstance(v,list):
        for i,x in enumerate(v): walk_reads(x,label+"."+str(i))

def exact_value(vectors,point,value,beta,label):
    values=[a+(b-a+c)*point-c*point*point for a,b,c in
            zip(vectors["old_real"],vectors["new_real"],vectors["diversity"])]
    mean=sum(values,F())/128
    variance=sum(((x-mean)**2 for x in values),F())/128
    check(label+".mean",value["mean"]==mean)
    check(label+".variance",value["variance"]==variance)
    w=value["root_witness"]; target=1+variance
    check(label+".root_target",w["target"]==target)
    check(label+".root_returned",w["root_returned"] is True)
    n,scale=w["floor"],w["scale"]
    check(label+".scale",scale==1<<64)
    check(label+".scaled_numerator",w["scaled_numerator"]==target.numerator*scale*scale)
    check(label+".operand",w["operand"]==w["scaled_numerator"]//target.denominator)
    check(label+".floor_square",n*n<=w["operand"]<(n+1)*(n+1))
    exact=n*n*target.denominator==w["scaled_numerator"]
    check(label+".exact_square",w["exact_square"]==exact)
    lo,hi=F(n,scale),F(n if exact else n+1,scale)
    check(label+".root_interval",value["root_lower"]==lo and value["root_upper"]==hi and lo*lo<=target<=hi*hi)
    check(label+".objective_interval",value["lower"]==mean-beta*(hi-1) and value["upper"]==mean-beta*(lo-1))
    return values

try:
    raw=(ROOT/"actual/RESULT.original.json").read_bytes()
    raw_pin=pin(raw)
    check("RESULT.whole",raw_pin=={"bytes":1773050,"sha256":"4cc9aaba4723a7437323309581db235b88f8d498c36a9ccc50b71d3db964675e"})
    wire=json.loads(raw); r=decode(wire); w=r["work"]
    owner=json.loads((ROOT/"actual/OWNER_RESULT.json").read_bytes())
    manifest=json.loads((ROOT/"prepare_actual/SAVED_OUTPUT_INPUT.json").read_bytes())
    freeze=json.loads((ROOT/"prepare_actual/RUN_FREEZE.json").read_bytes())
    status=inner("actual/EXTRACTION_STATUS.original.json")
    read=inner("actual/EXTRACTION_READ.original.json")
    check("transport.terminal",status["exit_code"]==0 and status["state"]=="succeeded"
          and status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"])
    check("transport.streams",read["stdout"]["eof"] and read["stderr"]["eof"]
          and read["stdout"]["size"]==238 and read["stderr"]["size"]==0)
    check("owner.terminal",owner["status"]=="PASS" and owner["child_exit"]==0
          and owner["child_launch_attempts"]==1 and owner["child_terminal_confirmed"])
    check("owner.errors",owner["first_error"] is None and owner["secondary_errors"]==[])
    check("owner.before_after",owner["before"]==owner["after"])
    check("owner.result",owner["result_pin"]==raw_pin)
    for name in ("WORKER.stdout.original","WORKER.stderr.original"):
        check(name+".pin",pin((ROOT/"actual"/name).read_bytes())==owner["stdout_pin" if "stdout" in name else "stderr_pin"])
    check("worker.terminal",r["status"]=="PASS" and r["work_entered"]==r["work_returned"]==1
          and r["first_error"] is None and r["secondary_errors"]==[] and r["pending_signal"] is None)
    check("worker.resources",r["environment"]["cpu"]==[900,960] and
          r["environment"]["address_space"]==[4<<30,4<<30] and
          r["environment"]["file_size"]==[64<<20,64<<20] and r["environment"]["nice"]>=15
          and len(r["environment"]["affinity"])==1)
    check("worker.no_model",r["new_model_calls"]==r["old_science_replays"]==r["provider_calls"]==0)
    for stem in ("sources","runtime"):
        check(stem+".same_names",set(r[stem+"_before"])==set(r[stem+"_after"]))
        for name,a in r[stem+"_before"].items():
            same_read(a,r[stem+"_after"][name],stem+"."+name)
    for stem in ("input","binding","interpreter","freeze"):
        same_read(r[stem+"_before"],r[stem+"_after"],stem)
    package=json.loads((ROOT/"SOURCE_PACKAGE.complete.json").read_bytes())
    for member in package["members"]:
        if member["path"] in r["sources_before"]:
            expected={k:member[k] for k in ("bytes","sha256")}
            check("source.exact."+member["path"],r["sources_before"][member["path"]]["observed"]==expected
                  and pin((ROOT/"source_snapshot"/member["path"]).read_bytes())==expected)
    for label,current in (("runtime_admission",{"numpy":False,"torch":False}),
                          ("work.runtime_recheck",{"numpy":True,"torch":True})):
        data=r["runtime_admission"] if label=="runtime_admission" else w["runtime_recheck"]
        check(label+".complete",data["status"]=="COMPLETE" and data["secondary_errors"]==[])
        check(label+".existing",data["existing_runtime"]==current)
        check(label+".globals",data["globals"]["status"]=="COMPLETE"
              and data["globals"]["exact_identity_set"] and data["globals"]["registry_mutation_calls"]==0
              and len(data["globals"]["observed"])==2)
        check(label+".five_sources",len(data["sources_before"])==len(data["sources_after"])==5)
        for name,a in data["sources_before"].items():
            same_read(a,data["sources_after"][name],label+"."+name)
    walk_reads(r,"RESULT")
    check("work.terminal",w["status"]=="COMPLETE" and w["first_error"] is None and w["secondary_errors"]==[])
    check("work.no_model",all(w[k]==0 for k in ("model_forward_calls","model_restore_calls","H_calls",
          "provider_calls","original_training_replays","ordinary_ref_writes")))
    check("scope.flags",all(w[k] is False for k in ("physical_costs_admitted",
          "actual_mixed_machine_output_admitted","population_improvement_claimed","pristine_confirmation")))
    check("twenty.inputs",len(manifest["files"])==len(w["after_inputs"])==20)
    for name,item in manifest["files"].items():
        after=w["after_inputs"][name]
        before=(w["bindings"]["tensor_before"][name] if name.endswith(".pt") else
                w["bindings"]["documents"][name]["read"])
        same_read(before,after,"input."+name)
        check("input.manifest."+name,after["observed"]==item["pin"] and after["path"]==item["path"])
    tensor_loads=0; row_count=0; all_mse={}
    for split in ("validation","test"):
        sj=w["splits"][split]; check(split+".complete",sj["status"]=="COMPLETE" and sj["completed_modalities"]==2)
        vectors=sj["result"]; combined={k:[] for k in ("old_real","new_real","diversity","old_machine","new_machine")}
        bounds={"old_terminal_residual_bound":F(),"new_terminal_residual_bound":F()}
        all_mse[split]={}
        for kind in ("image","speech"):
            pair=sj["pairs"][kind]; ar=pair["arithmetic"]; alpha=F(1) if kind=="image" else F(1,2)
            check(split+"."+kind+".join",pair["returned"] and pair["join"]["status"]=="COMPLETE")
            for identity in pair["join"]["completed_bindings"]:
                check(split+"."+kind+".identity."+identity["field"],identity["actual"]==identity["expected"])
            for stage,loadrow in pair["loads"].items():
                codec=loadrow["codec"]; tensor_loads+=1
                check(split+"."+kind+"."+stage+".loaded",loadrow["returned"] and codec["status"]=="COMPLETE"
                      and codec["load_entered"] and codec["load_returned"] and codec["forward_calls"]==0)
                check(split+"."+kind+"."+stage+".archive",codec["archive"]["status"]=="COMPLETE"
                      and codec["archive"]["input_pin"]==loadrow["read"]["observed"])
                for field,record in codec["tensors"].items():
                    check(split+"."+kind+"."+stage+"."+field,record["status"]=="COMPLETE" and record["device"]=="cpu")
            check(split+"."+kind+".rows",ar["status"]=="COMPLETE" and ar["completed_rows"]==len(ar["rows"])==64)
            means={"old":[],"new":[]}
            for index,row in enumerate(ar["rows"]):
                row_count+=1; a=row["arithmetic"]; q=a["prepared_result"]; label=split+"."+kind+"."+str(index)
                check(label+".complete",row["returned"] and row["index"]==index and a["status"]=="COMPLETE"
                      and a["current"] is None and a["completed_elements"]==a["elements"])
                n=a["valid_count"]; sums=a["sums"]
                check(label+".parameters",a["alpha"]==alpha and 1<=n<=a["elements"] and len(sums)==3
                      and all(type(x) is int and x>=0 and x.bit_length()<=2200 for x in sums))
                mse0,mse1,div=(F(x,n*(1<<2148)) for x in sums)
                check(label+".three_sums",q["mse_old_real"]==mse0 and q["mse_new_real"]==mse1 and q["diversity"]==alpha*div)
                check(label+".payoffs",q["old_real"]==-F(1,4)-alpha*mse0 and q["new_real"]==-F(1,4)-alpha*mse1)
                for akey,bkey,reskey in (("mse_old_real","mse_old_machine","mse_old_residual"),
                      ("mse_new_real","mse_new_machine","mse_new_residual"),
                      ("old_real","old_machine","old_terminal_residual"),
                      ("new_real","new_machine","new_terminal_residual")):
                    check(label+"."+reskey,q[reskey]==q[akey]-q[bkey])
                for key in combined: check(label+".vector."+key,ar["result"][key][index]==q[key])
                means["old"].append(mse0); means["new"].append(mse1)
            all_mse[split][kind]={k:sum(xs,F())/64 for k,xs in means.items()}
            for key in combined: combined[key].extend(ar["result"][key])
            for endpoint in ("old","new"):
                key=endpoint+"_terminal_residual_bound"
                observed=max(abs(x["arithmetic"]["prepared_result"][endpoint+"_terminal_residual"]) for x in ar["rows"])
                check(split+"."+kind+"."+key,ar["result"][key]==observed)
                bounds[key]=max(bounds[key],observed)
        for key,values in combined.items(): check(split+".concatenated."+key,vectors[key]==values and len(values)==128)
        for key,value in bounds.items(): check(split+".bound."+key,vectors[key]==value)
    check("actual.loads_rows",tensor_loads==12 and row_count==256)
    selected=w["selected_result"]; beta=w["prepared_result"]["beta"]; weight=selected["weight"]
    check("beta",beta==F(3602879701896397,1<<55) and w["prepared_result"]["delta"]==1)
    check("selection.only_validation",w["validation_optimizer_entered"]==w["validation_optimizer_returned"]==1
          and w["test_point_entered"]==w["test_point_returned"]==3
          and w["prepared_result"]["test_weight_reoptimized"] is False)
    opt=w["validation_optimizer"]; check("optimizer.complete",opt["status"]=="COMPLETE" and opt["first_error"] is None
          and opt["square_root_calls"]==opt["square_root_returns"]==3 and len(opt["search"])==32)
    left,right=F(0),F(1)
    vectors=w["splits"]["validation"]["result"]
    directions=[]
    for index,d in enumerate(opt["derivatives"]):
        t=d["point"]; y=[a+(b-a+c)*t-c*t*t for a,b,c in zip(vectors["old_real"],vectors["new_real"],vectors["diversity"])]
        yp=[b-a+c-2*c*t for a,b,c in zip(vectors["old_real"],vectors["new_real"],vectors["diversity"])]
        mu=sum(y,F())/128; h=sum(yp,F())/128; v=sum(((x-mu)**2 for x in y),F())/128
        vp=2*sum(((x-mu)*z for x,z in zip(y,yp)),F())/128
        k=beta*vp/2; s=1+v
        sign=lambda x:(x>0)-(x<0)
        direction=-sign(k) if h==0 else sign(h) if k==0 or sign(h)!=sign(k) else sign(h)*sign(h*h*s-k*k)
        check("derivative."+str(index),d["status"]=="COMPLETE" and
              (d["mean_prime"],d["variance_prime"],d["risk_term"],d["root_squared"],d["direction"])==(h,vp,k,s,direction))
        directions.append(direction)
    check("derivative.endpoints",len(directions)==34 and directions[0]>0 and directions[1]<0)
    for index,row in enumerate(opt["search"]):
        middle=(left+right)/2
        check("search."+str(index),(row["step"],row["left"],row["right"],row["point"],row["derivative_sign"])==
              (index,left,right,middle,directions[index+2]))
        if row["derivative_sign"]>0:left=middle
        elif row["derivative_sign"]<0:right=middle
        else:left=right=middle
    check("selected.weight",selected["weight"]==(left+right)/2 and selected["optimizer_interval"]==[left,right])
    speed=max(abs(b-a)+c for a,b,c in zip(vectors["old_real"],vectors["new_real"],vectors["diversity"]))
    check("selected.L_gap",selected["lipschitz_upper"]==(1+beta)*speed and
          selected["discretization_error_upper"]==(1+beta)*speed*(right-left)/2)
    for split in ("validation","test"):
        vectors=w["splits"][split]["result"]
        values=selected["values"] if split=="validation" else w["test_values"]
        for name,t in (("old",F()),("new",F(1)),("mixture",weight)):
            exact_value(vectors,t,values[name],beta,split+"."+name)
        gain=values["mixture"]["lower"]-max(values["old"]["upper"],values["new"]["upper"])
        machine_gain=values["mixture"]["lower"]-max(values["old"]["upper"]+vectors["old_terminal_residual_bound"],
                              values["new"]["upper"]+vectors["new_terminal_residual_bound"])
        check(split+".gains",w["comparisons"][split]=={"exact_real_gain_lower":gain,
              "exact_mix_vs_saved_machine_endpoint_lower":machine_gain})
        for name,t in (("old",F()),("new",F(1)),("mixture",weight)):
            if split=="test":
                record=w["test_point_evaluations"][name]
                check("test."+name+".frozen",record["prepared_result"]["weight"]==t and
                      record["optimizer_calls"]==0 and record["point_evaluations_returned"]==1)
    selection_outer=json.loads((ROOT/"actual/SELECTION_READ.original.json").read_bytes())
    response=selection_outer["response"]
    selection_data=json.loads(next(x["text"] for x in response["content"] if x["type"]=="text"))["files"][0]
    selection_raw=selection_data["text"].encode()
    check("selection.full_byte_pin",pin(selection_raw)==w["selection_pin"] and selection_data["eof"])
    persisted=decode(json.loads(selection_raw))
    check("selection.persisted",persisted["weight"]==weight and persisted["selection_split"]=="validation"
          and persisted["test_reselection_allowed"] is False and persisted["optimizer_result"]==selected)
    check("selection.durable",w["selection_write"]["file_fsync_completed"] and
          w["selection_write"]["parent_fsync_completed"] and w["selection_write"]["status"]=="COMPLETE")
    REPORT.update(status="PASS_SAVED_BYTES_AND_EXACT_ARITHMETIC",whole_result=raw_pin,
          tensor_loads_observed=tensor_loads,rows_observed=row_count,
          weight=weight,beta=beta,comparison=w["comparisons"],mse_means=all_mse,
          validation_objective={k:{j:v[j] for j in ("lower","upper","mean","variance")} for k,v in selected["values"].items()},
          test_objective={k:{j:v[j] for j in ("lower","upper","mean","variance")} for k,v in w["test_values"].items()},
          source_and_metadata_exact_python_ints=True,
          scope="Saved receipts, retained row sums, direct event moments, saved root integers and bracket signs; no new Tensor read or mixed machine output.")
except BaseException as error:
    REPORT.update(status="FAILED",first_error={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
finally:
    REPORT["checks_passed"]=sum(x["passed"] for x in checks)
    REPORT["checks_total"]=len(checks)
    result_pin=write_new("SAVED_RESULT_JOIN.json",REPORT)
    print(json.dumps({"status":REPORT["status"],"checks":len(checks),"result_pin":result_pin,"first_error":REPORT["first_error"]}))
if REPORT["status"]!="PASS_SAVED_BYTES_AND_EXACT_ARITHMETIC":
    raise SystemExit(1)

