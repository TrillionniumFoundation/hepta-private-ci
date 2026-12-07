"""Frozen native fit -> prepare -> predict -> exact reference -> grade research."""
import argparse
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time
import traceback
import numpy as np
import original_policy

HERE = Path(__file__).resolve().parent
TASK = Path("/Users/qianqi/hepta-native-circuit-5ff3")
BINARY = TASK / "target-neuron/debug/examples/native_sparse_memory"
BINARY_SHA = "7d2aa7f57e14c64a63501c7c97416247ba75f6e4c30496b0bb3bce88b321399c"
ORIGINAL_SHA = "bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e"
TEMPLATES = (66231,66239,66247,66311,66319,66323)
SUFFIXES = (231,239,247,311,319,323)
BASE = {("train",0):1017000,("train",1):1027000,("valid",0):1037000,("valid",1):1047000,
        ("fresh",0):1057000,("fresh",1):1067000,("qualify_train",0):1077000,("qualify_train",1):1087000,
        ("qualify_valid",0):1097000,("qualify_valid",1):1107000,("qualify_fresh",0):1117000,("qualify_fresh",1):1127000}
SIZE = {"train":256,"valid":128,"fresh":512,"qualify_train":4,"qualify_valid":4,"qualify_fresh":4}
Q = 1 << 24
NATIVE_PROFILE = b"hepta.neuron.sparse-memory-hold-q24-message-v1"
COMMANDS = []

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, value):
    with Path(path).open("x") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")

def source_identity():
    return {name:digest(HERE/name) for name in ("study.py","PROTOCOL.md","original_policy.py")}

def runtime():
    if sys.version_info[:2] != (3,9) or np.__version__ != "2.0.2":
        raise RuntimeError("frozen data runtime")
    if digest(BINARY) != BINARY_SHA or digest(HERE/"original_policy.py") != ORIGINAL_SHA:
        raise RuntimeError("frozen binary or sampler bytes changed")
    return {"python":sys.version,"numpy":np.__version__,"binary_sha256":BINARY_SHA}

def quantize(values):
    x = np.asarray(values, dtype=np.float64)*Q
    return np.copysign(np.floor(abs(x)+.5), x).astype(np.int64)

def data(template, phase, law):
    suffix = 0 if template == 66000 else SUFFIXES[TEMPLATES.index(template)]
    seed = BASE[(phase,law)] + suffix
    n = SIZE[phase]
    task = original_policy.sample(seed,n,("wide","late")[law])
    roles = np.random.default_rng(912000+suffix).permutation(7)
    observed = np.zeros((n,40,7,2),dtype=np.float32)
    observed[:,:,roles[0]] = task["x"][:,:,:2]
    observed[:,:,roles[1]] = task["x"][:,:,2:4]
    for position,source in enumerate(roles[2:]):
        other = original_policy.sample(3000000+17*seed+1000*(position+1),n,("wide","late")[law])
        begin = 2*(position%2)
        observed[:,:,source] = other["x"][:,:,begin:begin+2]
    observed = quantize(observed)
    episodes = []
    for i in range(n):
        namespace = "native-sparse-v1/{}/{}/{}/{}".format(template,phase,law,i)
        episodes.append({"episode_id":hashlib.sha256(namespace.encode()).hexdigest(),
                         "query":int(task["query"][i]),"ticks":observed[i].tolist()})
    source = {"schema":"hepta.native-sparse.source.v1","task":str(template),"law":law,"episodes":episodes}
    labels = {"target_f64":task["y"].astype(np.float64).tolist(),"target_q24":quantize(task["y"]).tolist()}
    owner = {"roles":[int(x) for x in roles],"seed":seed,"template":template,"phase":phase,"law":law}
    return source,labels,owner

def fit_input(output,template,qualification=False):
    groups = {}
    for role in ("train","valid"):
        phase = "qualify_"+role if qualification else role
        values=[]
        for law in (0,1):
            source,labels,owner = data(template,phase,law)
            values.append({"source":source,"targets_q24":labels["target_q24"]})
            write(output/("{}_{}_{}_owner.json".format(template,role,law)),owner)
        groups[role]=values
    record={"schema":"hepta.native-sparse.fit.v1","task":str(template),
            "training":groups["train"],"validation":groups["valid"]}
    path=output/("{}_fit.json".format(template))
    write(path,record)
    return path

def call(output,name,command,success=True):
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter()
    with (output/(name+".stdout")).open("xb") as so,(output/(name+".stderr")).open("xb") as se:
        process=subprocess.run([str(x) for x in command],stdout=so,stderr=se,close_fds=True,check=False)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    record={"name":name,"command":[str(x) for x in command],"returncode":process.returncode,
            "wall_seconds":time.perf_counter()-start,"user_seconds":after.ru_utime-before.ru_utime,
            "system_seconds":after.ru_stime-before.ru_stime,"maximum_rss_platform_units":after.ru_maxrss,
            "stdout_sha256":digest(output/(name+".stdout")),"stderr_sha256":digest(output/(name+".stderr")),
            "automatic_retry":False}
    COMMANDS.append(record);write(output/(name+".command.json"),record)
    if (process.returncode==0) != success:raise RuntimeError("unexpected command outcome: "+name)
    return record

def seal(output,phase):
    value={"phase":phase,"source":source_identity(),"binary_sha256":BINARY_SHA,
           "files":{str(p.relative_to(output)):digest(p) for p in sorted(output.rglob("*")) if p.is_file()}}
    write(output/"CLOSURE.json",value)
    print(json.dumps({"phase":phase,"closure_sha256":digest(output/"CLOSURE.json")}),flush=True)

def checked(folder,expected,phase,private=False):
    if digest(folder/"CLOSURE.json")!=expected:raise RuntimeError("predecessor closure changed")
    value=json.loads((folder/"CLOSURE.json").read_text())
    if value["phase"]!=phase or value["source"]!=source_identity() or value["binary_sha256"]!=BINARY_SHA:
        raise RuntimeError("phase/source/binary changed")
    for name,sha in value["files"].items():
        if private and name.startswith("private/"):continue
        if Path(name).is_absolute() or ".." in Path(name).parts or digest(folder/name)!=sha:
            raise RuntimeError("predecessor member changed: "+name)
    return value

def private_profile(output,private_root):
    profile="(version 1)\n(allow default)\n(deny network*)\n(deny file-read-data (subpath "+json.dumps(str(private_root))+"))\n"
    path=output/"PRIVATE_BOUNDARY.sb"
    with path.open("x") as f:f.write(profile)
    return path

def probe(output,name,profile,model,source,label,owner):
    code="""import sys
for p in sys.argv[1:3]:
 with open(p,'rb') as f:f.read()
for p in sys.argv[3:]:
 try:
  with open(p,'rb') as f:f.read(1)
 except PermissionError:
  continue
 raise RuntimeError('private content unexpectedly readable')
print('two allowed reads; two private reads denied')
"""
    return call(output,name,["/usr/bin/sandbox-exec","-f",profile,"/usr/bin/python3","-I","-S","-c",code,model,source,label,owner])

def prepare_files(output,templates,phase):
    (output/"sources").mkdir();(output/"private").mkdir(mode=0o700)
    records=[]
    for template in templates:
        for law in (0,1):
            source,labels,owner=data(template,phase,law)
            prefix="{}_{}".format(template,law)
            sp=Path("sources")/(prefix+".json");lp=Path("private")/(prefix+"_labels.json");op=Path("private")/(prefix+"_owner.json")
            for path,value in [(sp,source),(lp,labels),(op,owner)]:write(output/path,value)
            records.append({"task":str(template),"law":law,"source":str(sp),"labels":str(lp),"owner":str(op),
                            "source_sha256":digest(output/sp),"labels_sha256":digest(output/lp),"owner_sha256":digest(output/op)})
    write(output/"SOURCES.json",records)
    return records

def predict_one(output,name,profile,model,record,dataset):
    source=dataset/record["source"];dest=output/name
    probe(output,name+"-private-probe",profile,model,source,dataset/record["labels"],dataset/record["owner"])
    call(output,name,["/usr/bin/sandbox-exec","-f",profile,BINARY,"predict",model,digest(model),
                      source,record["source_sha256"],dest])
    return {"task":record["task"],"law":record["law"],"prediction":str(dest.relative_to(output)/"predictions.json"),
            "prediction_sha256":digest(dest/"predictions.json"),"source":record["source"],"model_sha256":digest(model)}

def qualify(args):
    request=fit_input(args.output,66000,qualification=True)
    model_dir=args.output/"native-fit"
    call(args.output,"native-fit",[BINARY,"fit",request,digest(request),model_dir])
    model=model_dir/"model.json"
    dataset=args.output/"prepared";dataset.mkdir()
    records=prepare_files(dataset,(66000,),"qualify_fresh")
    profile=private_profile(args.output,dataset/"private")
    predictions=[predict_one(args.output,"native-predict-"+str(r["law"]),profile,model,r,dataset) for r in records]
    checks=[]
    for row in predictions:
        source=json.loads((dataset/row["source"]).read_text())
        prediction=json.loads((args.output/row["prediction"]).read_text())
        checks.append(reference_views(json.loads(model.read_text()),source,prediction))
    source=dataset/records[0]["source"]
    call(args.output,"bad-source-pin",[BINARY,"predict",model,digest(model),source,"01"*32,args.output/"bad-source-pin-output"],success=False)
    altered=json.loads(source.read_text());altered["targets_q24"]=[0]*len(altered["episodes"])
    bad=args.output/"source-with-label.json";write(bad,altered)
    call(args.output,"source-label-field",[BINARY,"predict",model,digest(model),bad,digest(bad),args.output/"source-label-output"],success=False)
    changed=json.loads(model.read_text());selected=changed["per_policy"][0]
    changed["candidates"][selected]["pair"]=[0,6]
    # Make the changed source-domain differ even if the selected pair already was0,6.
    if json.loads(model.read_text())["candidates"][selected]["pair"]==[0,6]:changed["candidates"][selected]["pair"]=[0,5]
    bad_model=args.output/"model-retyped-pair.json";write(bad_model,changed)
    call(args.output,"retyped-head-domain",[BINARY,"predict",bad_model,digest(bad_model),source,digest(source),args.output/"retyped-head-output"],success=False)
    write(args.output/"QUALIFICATION.json",{"native_fit_calls":168,"private_read_denials":4,
         "actual_native_prediction_processes":2,"negative_native_commands":3,"reference_checks":checks,
         "purpose":"boundary qualification, not quality","pouw":False})

def fit(args):
    checked(args.previous,args.previous_sha,"qualify")
    models=[]
    for template in TEMPLATES:
        request=fit_input(args.output,template)
        dest=args.output/("model-"+str(template))
        call(args.output,"fit-"+str(template),[BINARY,"fit",request,digest(request),dest])
        summary=json.loads((dest/"SUMMARY.json").read_text())
        models.append({"task":str(template),"model":str(dest.relative_to(args.output)/"model.json"),
                       "model_sha256":digest(dest/"model.json"),"summary":summary})
        print(json.dumps(summary),flush=True)
    write(args.output/"MODELS.json",models)

def prepare(args):
    checked(args.previous,args.previous_sha,"fit")
    prepare_files(args.output,TEMPLATES,"fresh")
    write(args.output/"FIT_BINDING.json",{"fit_sha256":args.previous_sha})

def predict(args):
    checked(args.previous,args.previous_sha,"fit")
    checked(args.dataset,args.dataset_sha,"prepare",private=True)
    if json.loads((args.dataset/"FIT_BINDING.json").read_text())["fit_sha256"]!=args.previous_sha:
        raise RuntimeError("fresh set belongs to another fit")
    models={x["task"]:x for x in json.loads((args.previous/"MODELS.json").read_text())}
    records=json.loads((args.dataset/"SOURCES.json").read_text())
    profile=private_profile(args.output,args.dataset/"private")
    results=[]
    for record in records:
        model=args.previous/models[record["task"]]["model"]
        if digest(model)!=models[record["task"]]["model_sha256"]:raise RuntimeError("frozen model changed")
        results.append(predict_one(args.output,"predict-{}-{}".format(record["task"],record["law"]),profile,model,record,args.dataset))
    write(args.output/"PREDICTIONS.json",results)
    write(args.output/"BINDING.json",{"fit_sha256":args.previous_sha,"dataset_sha256":args.dataset_sha,
        "label_files_opened_successfully_by_native_predictor":0,"actual_private_denials":24,"model_fit_calls":0})

def independent_episode(row,pair,policy,fault):
    sink=[];packets=[];counts={"sent":0,"delivered":0,"lost":0,"late":0,"bytes":0}
    profile=hashlib.sha256(NATIVE_PROFILE+bytes([policy,*pair])).digest()
    for source in pair:
        active=[t for t in range(40) if row["ticks"][t][source][1]==Q]
        first=active[0] if active else None
        event=first+1 if first is not None else -1
        retry=first+2 if first is not None else -1
        sends=[t for t in range(40) if policy==0 or t%8==0 or (policy>=2 and t==event) or (policy==3 and t==retry)]
        visible=[]
        key=hashlib.sha256(b"public-native-sparse-message-key-v1/"+bytes([source])).digest()
        for sequence,t in enumerate(sends,1):
            prior=[s for s in active if s<t]
            value=row["ticks"][prior[-1]][source] if prior else [0,0]
            flags=int(t%8==0)|(int(t==event)<<1)|(int(t==retry)<<2)
            body=struct.pack("<4sBBHHH32s32sii",b"HNM1",source,7,sequence,t,flags,
                             bytes.fromhex(row["episode_id"]),profile,*value)
            raw=body+hmac.digest(key,body,"sha256")
            packets.append((t,source,list(raw)));counts["sent"]+=1;counts["bytes"]+=len(raw)
            if fault==1 and t==event:counts["lost"]+=1
            elif t+(3 if fault==2 else 0)>=40:counts["late"]+=1
            else:visible.append(t);counts["delivered"]+=1
        prior=[s for s in active if visible and s<visible[-1]]
        sink.extend(row["ticks"][prior[-1]][source] if prior else [0,0])
    return sink,counts,[raw for _,_,raw in sorted(packets)]

def reference_views(model,source,prediction):
    if prediction["binding"]["task"]!=source["task"] or prediction["binding"]["law"]!=source["law"]:
        raise ArithmeticError("prediction source binding")
    if len(prediction["views"])!=12:
        raise ArithmeticError("frozen policy/fault view count")
    rows=0;packets=0
    for view in prediction["views"]:
        if len(view["prediction_q24"])!=len(source["episodes"]) or len(view["receiver_q24"])!=len(source["episodes"]):
            raise ArithmeticError("complete prediction row cardinality")
        candidate=model["candidates"][view["candidate_index"]]
        if view["pair"]!=candidate["pair"] or view["policy"]!=candidate["policy"] or view["candidate_id"]!=candidate["id"]:
            raise ArithmeticError("prediction candidate binding")
        heads=[json.loads(bytes(x)) for x in candidate["heads"]]
        total={k:0 for k in ("sent","delivered","lost","late","bytes")}
        for i,row in enumerate(source["episodes"]):
            values,cost,raw=independent_episode(row,view["pair"],view["policy"],view["fault"])
            if values!=view["receiver_q24"][i]:raise ArithmeticError("independent receiver mismatch")
            h=heads[int(row["query"]==1)]
            raw_value=h["bias_q24"][1]*Q+sum(int(a)*int(b) for a,b in zip(h["weights_q24"][4:8],values))
            exact=abs(raw_value)//Q
            if raw_value<0:exact=-exact
            if exact!=view["prediction_q24"][i]:raise ArithmeticError("independent native Q24 mismatch")
            if i==0 and raw!=view["first_episode_packets"]:raise ArithmeticError("independent wire bytes mismatch")
            for k,v in cost.items():total[k]+=v
            rows+=1;packets+=len(raw)
        if any(total[k]!=view["wire"][k] for k in total):raise ArithmeticError("independent packet accounting")
    return {"prediction_rows":rows,"packet_count_reference":packets,"all_state_and_head_integers_exact":True,
            "all_canary_bytes_exact":True,"labels_read":False}

def reference(args):
    checked(args.previous,args.previous_sha,"predict")
    checked(args.dataset,args.dataset_sha,"prepare",private=True)
    checked(args.fit,args.fit_sha,"fit")
    models={x["task"]:x for x in json.loads((args.fit/"MODELS.json").read_text())}
    rows=[]
    for record in json.loads((args.previous/"PREDICTIONS.json").read_text()):
        model=json.loads((args.fit/models[record["task"]]["model"]).read_text())
        source=json.loads((args.dataset/record["source"]).read_text())
        pred=json.loads((args.previous/record["prediction"]).read_text())
        rows.append({"task":record["task"],"law":record["law"],**reference_views(model,source,pred)})
    write(args.output/"REFERENCE.json",rows)
    write(args.output/"BINDING.json",{"prediction_sha256":args.previous_sha,"dataset_sha256":args.dataset_sha,"fit_sha256":args.fit_sha})

def grade(args):
    checked(args.previous,args.previous_sha,"predict")
    checked(args.dataset,args.dataset_sha,"prepare")
    checked(args.reference,args.reference_sha,"reference")
    check=json.loads((args.reference/"BINDING.json").read_text())
    if check["prediction_sha256"]!=args.previous_sha or check["dataset_sha256"]!=args.dataset_sha:
        raise RuntimeError("independent reference binding")
    sources={(r["task"],r["law"]):r for r in json.loads((args.dataset/"SOURCES.json").read_text())}
    results=[]
    for record in json.loads((args.previous/"PREDICTIONS.json").read_text()):
        original=sources[(record["task"],record["law"])]
        target=json.loads((args.dataset/original["labels"]).read_text())["target_f64"]
        roles=json.loads((args.dataset/original["owner"]).read_text())["roles"][:2]
        pred=json.loads((args.previous/record["prediction"]).read_text())
        for view in pred["views"]:
            errors=[int(x)/Q-y for x,y in zip(view["prediction_q24"],target)]
            mse=sum(x*x for x in errors)/len(errors)
            results.append({"task":record["task"],"law":record["law"],"candidate":view["candidate_id"],
                "roles":view["roles"],"pair":view["pair"],"correct_pair":set(view["pair"])==set(roles),
                "policy":view["policy"],"fault":view["fault"],"mse":mse,"pass_mse_005":mse<=.05,
                "mean_encoded_bytes":view["wire"]["bytes"]/len(target),"wire":view["wire"]})
    main=[r for r in results if "main" in r["roles"] and r["fault"]<2]
    stress=[r for r in results if "main" in r["roles"] and r["fault"]==2]
    write(args.output/"RESULTS.json",results)
    write(args.output/"SUMMARY.json",{"primary_groups":len(main),"primary_passed":sum(r["pass_mse_005"] for r in main),
      "primary_worst_mse":max(r["mse"] for r in main),"primary_correct_pairs":sum(r["correct_pair"] for r in main),
      "stress_groups":len(stress),"stress_passed":sum(r["pass_mse_005"] for r in stress),
      "fresh_unique_episodes":6144,"prediction_rows_reusing_episodes":73728,"pouw":False,
      "all_goal_blockers_closed":False,"full_cost_completeness":False})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=("qualify","fit","prepare","predict","reference","grade"))
    parser.add_argument("--output",type=Path,required=True)
    for name in ("previous","dataset","fit","reference"):
        parser.add_argument("--"+name,type=Path);parser.add_argument("--"+name+"-sha")
    args=parser.parse_args();args.output.mkdir()
    start=time.perf_counter();status="started";failure=None
    try:
        environment=runtime()
        globals()[args.phase](args);status="complete"
    except Exception as e:
        failure={"type":type(e).__name__,"message":str(e)};traceback.print_exc();status="failed"
        environment={"binary_sha256":digest(BINARY),"source":source_identity()}
    record={"phase":args.phase,"status":status,"failure":failure,"source":source_identity(),"runtime":environment,
      "wall_seconds":time.perf_counter()-start,"native_commands":COMMANDS,
      "finished_utc":datetime.now(timezone.utc).isoformat(),"automatic_retry":False}
    write(args.output/"EXECUTION.json",record)
    if status=="complete":seal(args.output,args.phase)
    raise SystemExit(0 if status=="complete" else 1)

if __name__=="__main__":
    main()
