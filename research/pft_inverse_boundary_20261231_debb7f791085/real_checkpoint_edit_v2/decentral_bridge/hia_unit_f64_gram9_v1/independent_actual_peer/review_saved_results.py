"""Independent read-only checks of saved results, transport and timing samples."""
import base64, hashlib, json, pathlib, statistics, time
ROOT=pathlib.Path("/tmp/pft-hia-unit9-source-20261231/gates")
OUT=pathlib.Path("/tmp/pft-unit9-peer")
PROTOCOL="6c508369bce379e29cb500d67df665c0c8e79ec7e532d2e988b67a94f7412279"
def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(v,msg):
    if not v: raise ValueError(msg)
def main():
    start=time.monotonic(); cpu=time.process_time(); phases=[]; results={}
    for phase,counts in [("prepare",0),("build",0),("qualify",66),("actual",10)]:
        p=ROOT/phase
        evidence=json.loads((p/"INPUT.private.json").read_bytes())
        status=evidence["status"]; logs=evidence["logs"]
        need(status["exit_code"]==0 and status["output_complete"] is True
             and status["output_durable"] is True and not status["cancelled"],"external terminal")
        need(status["job_id"]==logs["job_id"],"same external job")
        for key in ("result","terminal"):
            raw=base64.b64decode(evidence[key]["data_base64"],validate=True)
            need(sha(raw)==evidence[key]["chunk_sha256"],"transport SHA")
            need(raw==(p/(key+".private.json")).read_bytes(),"transport equals saved bytes")
        raw=(p/"result.private.json").read_bytes(); result=json.loads(raw)
        terminal=json.loads((p/"terminal.private.json").read_bytes())
        need(terminal["result_identity"]=={"bytes":len(raw),"sha256":sha(raw)},"terminal result pin")
        need(terminal["phase"]==result["phase"]==phase
             and terminal["protocol_sha256"]==result["protocol_sha256"]==PROTOCOL,"phase/protocol")
        need(terminal["terminal_confirmed"] is True and terminal["exit_code"]==0
             and terminal["unique_reap_returncode"]==0 and not terminal["timed_out"]
             and not terminal.get("supervisor_error") and not terminal.get("cleanup_error")
             and terminal["remaining_live_owned_members"]==[],"owned terminal")
        need(result["native_invocations"]==counts,"phase invocation count")
        process=result["process"]; spec=evidence["protocol"]["phases"][phase]
        need(process["limits"]=={k:spec[k] for k in ("CPU","AS","FSIZE","NOFILE","CORE")},"actual limits")
        need(len(process["affinity"])==1 and process["nice"]==15,"actual affinity/nice")
        outer=json.loads(bytes.fromhex(logs["stdout"]["bytes_hex"]))
        need(outer["phase"]==phase and outer["exit_code"]==0
             and outer["supervisor_terminal_confirmed"] is True
             and outer["children_cpu_seconds"]["complete_supervisor_cost"] is True,"outer recursive cost")
        phases.append({"phase":phase,"result_sha256":sha(raw),"external_job_id":status["job_id"],
                       "native":counts,"whole_worker_cpu_seconds":result["cpu_seconds"],
                       "recursive_children_cpu_seconds":outer["children_cpu_seconds"]["total_delta"],
                       "outer_wall_seconds":outer["wall_seconds"]})
        results[phase]=result
    q=results["qualify"]
    need(len(q["cases"])==66 and all(x["pass"] is True for x in q["cases"]),"66 declared observations")
    need(len(q["host_refusals"])==20 and all(x["rejected"] is True for x in q["host_refusals"]),"20 host refusals")
    previous=json.loads((OUT/"trigram_previous_result.json").read_bytes())
    old={p["parent"]:p for p in previous["parents"]}; parents=[]
    for p in results["actual"]["parents"]:
        need(len(p["warmups"])==3 and len(p["samples"])==12,"recorded sample counts")
        need(all(s["output_sha256"]==p["output_sha256"] for s in p["samples"]+p["warmups"]),"same output")
        for field in ("input_sha256","output_sha256","output_bytes"):
            need(p[field]==old[p["parent"]][field],"same previous exact wide output")
        medians={}
        for name in ("native_unit9","python_rowwise","python_columnsum"):
            samples=[s for s in p["samples"] if s["algorithm"]==name]
            need(len(samples)==4 and {s["repetition"] for s in samples}=={0,1,2,3},"four repetitions")
            for field,value in p["medians"][name].items():
                need(statistics.median(s[field] for s in samples)==value,"stored median")
            medians[name]=statistics.median(s["including_serialization_wall_ns"] for s in samples)
        best=min(("python_rowwise","python_columnsum"),key=medians.get)
        ratio=medians["native_unit9"]/medians[best]
        need(best==p["best_predeclared_python_baseline"]
             and ratio==p["native_over_best_python_including_serialization"],"predeclared best comparison")
        parents.append({"parent":p["parent"],"wall_medians_ns":medians,
                        "native_over_best_python":ratio,"output_sha256":p["output_sha256"],
                        "matches_previous_trigram_output":True})
    result={"schema":"pft.unit9.saved-result-independent-review.v1",
            "status":"SAVED_TRANSPORT_TERMINAL_AND_COST_CHECKS_PASSED",
            "scope":"Saved transport/result/terminal/resources/cost samples; raw allocation/oracle review separate",
            "protocol_sha256":PROTOCOL,"phases":phases,"parents":parents,
            "total_native_invocations_in_original_experiment":sum(p["native"] for p in phases),
            "original_recursive_children_cpu_seconds":sum(p["recursive_children_cpu_seconds"] for p in phases),
            "new_native_calls":0,"new_Gram_evaluations":0,"new_model_calls":0,
            "review_cpu_seconds":time.process_time()-cpu,"review_wall_seconds":time.monotonic()-start}
    raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    (OUT/"RESULT_AND_COST_REVIEW.json").write_bytes(raw)
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__": main()

