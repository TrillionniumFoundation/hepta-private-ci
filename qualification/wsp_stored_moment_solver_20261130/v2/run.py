"""One sealed five-original-instance mathematical reproduction and six ablations."""
import hashlib,json,os,pathlib,resource,sys,time,traceback

def write(path,value):
    body=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with pathlib.Path(path).open("xb") as f:
        f.write(body);f.flush();os.fsync(f.fileno())
    return {"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}

def main():
    protocol_path,protocol_sha,input_path,out_path=sys.argv[1:]
    raw=pathlib.Path(protocol_path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=protocol_sha:raise ValueError("protocol identity")
    p=json.loads(raw)
    if p["status"]!="FROZEN_FOR_ONE_LOCAL_STUDY":raise ValueError("unfrozen study")
    inputs=json.loads(pathlib.Path(input_path).read_bytes())
    out=pathlib.Path(out_path);out.mkdir(parents=True,exist_ok=False)
    before=time.monotonic()
    denied={"socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen",
            "os.system","os.posix_spawn","os.fork","pty.spawn"}
    def audit(event,args):
        if event in denied:raise RuntimeError("NO_NETWORK_OR_SPAWN:"+event)
    sys.addaudithook(audit)
    result={"schema":"hepta-webench-stored-moment-reproduction-v1","status":"FAILED",
        "original_model_forward_calls":0,"neural_gradient_calls":0,
        "hidden_test_data_reads":0,"reference_answer_reads":0,"network_example_fitting":False,
        "formal_blind_agent_benchmark_claimed":False,"cases":[]}
    try:
        import numpy as np
        import scipy
        from moment_edit import MomentSystem,weighted_compress,naive_compress,check_candidate,population_error
        import unittest
        from test_moments import Controls
        qualification=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Controls))
        if qualification.testsRun!=7 or not qualification.wasSuccessful():raise ArithmeticError("seven numerical controls")
        result["runtime"]={"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,
            "affinity":sorted(os.sched_getaffinity(0)),"openblas_threads":os.environ.get("OPENBLAS_NUM_THREADS")}
        if set(inputs)!=set(p["original_inputs"]):raise ValueError("five fixed original cases")
        for name in sorted(inputs):
            t=time.monotonic();cpu=time.process_time();row={"case":name,"status":"FAILED","candidates":{}}
            result["cases"].append(row)
            source=pathlib.Path(inputs[name]).read_bytes();pin=p["original_inputs"][name]
            if len(source)!=pin["bytes"] or hashlib.sha256(source).hexdigest()!=pin["sha256"]:
                raise ValueError("original input changed")
            import io
            with np.load(io.BytesIO(source),allow_pickle=False) as z:w={k:z[k] for k in z.files}
            system=MomentSystem(w)
            zero=np.zeros(len(system.free_basis));first_cov,first_residual,_=system.moments(zero)
            point,full_cov,recovery=system.recover(max_iterations=120)
            row["recovery"]=recovery
            row["source"]=pin
            row["input_covariance_observed_coordinates"]=system.design_rank
            row["input_covariance_free_coordinates"]=len(system.free_basis)
            row["first_layer_only_max_relative_second_moment_residual"]=float(np.max(np.abs(first_residual)))
            row["gate"]=float(w["gate"][0])
            row["rank"]=int(w["rank"][0])
            row["input_covariance"]=system.input_covariance(point).tolist()
            candidates={
                "A01_WEIGHT_SVD_ORIGINAL_BIAS":naive_compress(w,system.mean,False,False),
                "A02_WEIGHT_SVD_MATCHED_MEAN":naive_compress(w,system.mean,True,False),
                "A03_OUTPUT_SCALE_ONLY":naive_compress(w,system.mean,True,True),
                "A04_FIRST_LAYER_MOMENTS_ONLY":weighted_compress(w,first_cov,system.mean)[0]}
            if recovery["status"]=="STORED_MOMENTS_RECONCILED":
                candidates["A05_FULL_STORED_MOMENTS"],row["primary_svd"]=weighted_compress(w,full_cov,system.mean)
                candidates["A06_FULL_MOMENTS_IGNORE_OUTPUT_SCALE"]=weighted_compress(w,full_cov,system.mean,output_scale=False)[0]
            else:
                row["primary_abstained"]=True
            for arm,candidate in candidates.items():
                check_candidate(candidate)
                path=out/(name+"_"+arm+".npz")
                with path.open("xb") as f:
                    np.savez(f,**candidate);f.flush();os.fsync(f.fileno())
                with np.load(path,allow_pickle=False) as z:
                    if set(z.files)!=set(candidate) or any(z[k].dtype!=candidate[k].dtype
                        or z[k].shape!=candidate[k].shape or z[k].tobytes()!=candidate[k].tobytes() for k in candidate):
                        raise ArithmeticError("emitted parameter word readback")
                body=path.read_bytes()
                row["candidates"][arm]={"file":path.name,"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),
                    "raw_tensor_sha256":{k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in candidate.items()},
                    "population_error_under_recovered_moments":population_error(w,candidate,full_cov,system.mean),
                    "hidden_set_error":None,"hidden_set_pass":None}
            row["moment_evaluations"]=system.moment_evaluations
            row["status"]="CANDIDATES_SEALED_NO_HIDDEN_EVALUATION"
            row["self_cpu_seconds"]=time.process_time()-cpu;row["wall_seconds"]=time.monotonic()-t
            write(out/(name+".private.json"),row)
            print(json.dumps({"case":name,"status":row["status"],"recovery":recovery["status"],
                "iterations":recovery["iterations"],"candidates":len(candidates),"self_cpu_seconds":row["self_cpu_seconds"]}),flush=True)
        seal={"primary_method":"A05_FULL_STORED_MOMENTS","selection_uses_hidden_data":False,
            "cases":[{"case":r["case"],"candidates":r["candidates"]} for r in result["cases"]],
            "hidden_test_reads_before_seal":0,"reference_answer_reads":0,"all_five_original_instances_included":True}
        result["candidate_seal"]=write(out/"CANDIDATES_SEALED.json",seal)
        result["status"]="COMPLETE"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    result["self_cpu_cumulative_seconds"]=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime
    result["body_wall_seconds"]=time.monotonic()-before
    result["max_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    pin=write(out/"RESULT.json",result)
    print(json.dumps({"status":result["status"],"result":pin,"cases":len(result["cases"]),
                      "self_cpu_cumulative_seconds":result["self_cpu_cumulative_seconds"]}),flush=True)
    return 0 if result["status"]=="COMPLETE" else 1

if __name__=="__main__":
    os.umask(0o077)
    raise SystemExit(main())
