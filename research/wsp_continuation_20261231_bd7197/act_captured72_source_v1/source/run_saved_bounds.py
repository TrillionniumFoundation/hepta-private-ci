"""One-shot source-bound saved-array analysis. Root alone admits execution."""
import argparse, hashlib, importlib.util, json, os, platform, resource, signal
import stat, struct, sys, time, types
from pathlib import Path

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def raw_read(path, cap=4194304):
    p = Path(path)
    require(p.is_absolute() and all(not x.is_symlink() for x in (p,*p.parents)), "NONREGULAR_PATH")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_size <= cap, "READ_CAP")
        chunks, n = [], s.st_size
        while n:
            b = os.read(fd, min(n,65536)); require(bool(b), "SHORT_READ")
            chunks.append(b); n -= len(b)
        require(os.read(fd,1) == b"", "INPUT_GREW")
        t = os.fstat(fd)
        require((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns) ==
                (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns), "INPUT_RACE")
        return b"".join(chunks)
    finally:
        os.close(fd)

def enc(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def runtime():
    selected = {}
    for name in ("json","struct","fractions","gzip","base64","hashlib","pathlib","resource","signal"):
        m = sys.modules.get(name)
        p = getattr(m, "__file__", None)
        if p is not None:
            r = Path(p).resolve(); b = raw_read(r, 33554432)
            selected[name] = {"path":str(r),"bytes":len(b),"sha256":digest(b)}
    p = Path(sys.executable).resolve(); b = raw_read(p,33554432)
    return {"python_version":sys.version,"python_executable":str(p),
            "python_bytes":len(b),"python_sha256":digest(b),
            "implementation":platform.python_implementation(),"selected_loaded_modules":selected,
            "full_runtime_image_claimed":False,"actual_Torch_backend_observed":False}

def resources():
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.signal(signal.SIGXCPU, lambda *_: os._exit(152))
    resource.setrlimit(resource.RLIMIT_CPU,(40,42))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    if hasattr(os,"sched_setaffinity"):
        allowed = os.sched_getaffinity(0)
        require(bool(allowed),"CPU_AFFINITY")
        os.sched_setaffinity(0,{min(allowed)})
    os.nice(15)
    signal.setitimer(signal.ITIMER_REAL,52.0)

class Evidence:
    def __init__(self, root):
        self.root = Path(root); self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.total = 0
    def save(self, name, data):
        raw = data if type(data) is bytes else enc(data)
        require(Path(name).name == name and len(raw) <= 4194304,"OUTPUT_NAME_OR_CAP")
        require(self.total + len(raw) <= 8388608,"TOTAL_OUTPUT_CAP")
        fd = os.open(self.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            v = memoryview(raw)
            while v:
                n = os.write(fd,v); require(n > 0,"SHORT_WRITE"); v=v[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        self.total += len(raw)
        d=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
        return {"path":name,"bytes":len(raw),"sha256":digest(raw)}
    def inventory(self):
        out=[]
        for p in sorted(self.root.iterdir()):
            raw=raw_read(p)
            out.append({"path":p.name,"bytes":len(raw),"sha256":digest(raw)})
        require(sum(x["bytes"] for x in out)<=8388608,"FINAL_OUTPUT_CAP")
        return out

def load_modules(root, freeze):
    modules={}
    table={d["path"]:d for d in freeze["files"]}
    for name in ("rational_words","saved_inputs","price_bounds","act_bounds"):
        require(name not in sys.modules,"MODULE_ALREADY_LOADED")
        relative="source/"+name+".py"; p=root/relative; d=table[relative]
        raw=raw_read(p); require(len(raw)==d["bytes"] and digest(raw)==d["sha256"],"MODULE_SHA")
        m=types.ModuleType(name); m.__file__=str(p); m.__package__=""
        sys.modules[name]=m
        exec(compile(raw,str(p),"exec"),m.__dict__)
        modules[name]=m
    return modules

def source_identity(root, freeze):
    result=[]
    for d in freeze["files"]:
        p=Path(d["path"])
        require(not p.is_absolute() and ".." not in p.parts,"SOURCE_RELATIVE_PATH")
        raw=raw_read(root/p)
        result.append({"path":d["path"],"bytes":len(raw),"sha256":digest(raw)})
    return result

def main():
    started=time.monotonic(); resources()
    ap=argparse.ArgumentParser()
    ap.add_argument("--config",required=True); ap.add_argument("--output",required=True)
    ap.add_argument("--metadata",action="store_true"); ap.add_argument("--admission")
    args=ap.parse_args()
    out=Evidence(args.output); c={}; status="FAILED"; before=None; mods=None
    cfg=None; freeze=None; root=Path(__file__).absolute().parent.parent
    def checkpoint():
        require(time.monotonic()-started<50.0,"WORK_DEADLINE")
    try:
        config_raw=raw_read(Path(args.config).absolute(),1048576); cfg=json.loads(config_raw)
        require(cfg["schema"]=="hepta.pocket-act-bound.run-config.v1","CONFIG_SCHEMA")
        phase=cfg["phase"]
        require(phase in ("PROFILE_ONLY","ACT_CAPTURED_CHANGE_BOUND72","ACT_ALL72_REAL_BOX"),"PHASE")
        require(cfg["execution_id"].startswith("wsp-pocket-act-bound-"),"EXECUTION_ID")
        rawfreeze=raw_read(root/"SOURCE_FREEZE.json",1048576); freeze=json.loads(rawfreeze)
        require(digest(rawfreeze)==cfg["source_freeze_sha256"],"SOURCE_FREEZE_SHA")
        expected=[{"path":x["path"],"bytes":x["bytes"],"sha256":x["sha256"]} for x in freeze["files"]]
        before_source=source_identity(root,freeze)
        out.save("SOURCE_BEFORE.json",before_source)
        require(before_source==expected,"SOURCE_BEFORE_IDENTITY")
        entry_raw=raw_read(Path(__file__).absolute())
        mods=load_modules(root,freeze); io=mods["saved_inputs"]
        reqraw=raw_read(root/"INPUT_REQUIREMENTS.json"); req=io.unique_json(reqraw)
        require(digest(reqraw)==cfg["input_requirements_sha256"],"INPUT_REQUIREMENTS_SHA")
        parameter_raw=io.pinned(root/req["public_parameters"]["path"],req["public_parameters"])
        input_raw={}; failures=[]
        selected_descriptors = [] if phase=="PROFILE_ONLY" else (
            req["act_core_files"] if phase=="ACT_CAPTURED_CHANGE_BOUND72" else req["act_required_files"])
        if selected_descriptors:
            input_raw,failures=io.preflight(cfg["payload_root"],selected_descriptors)
        out.save("INPUT_PREFLIGHT.private.json",{"phase":phase,"requirements_sha256":digest(reqraw),
                 "successful_files":len(input_raw),"failures":failures,
                 "numeric_array_decodes":0,"semantic_label_values_used":0})
        require(not failures,"MISSING_OR_CHANGED_INPUTS_BEFORE_NUMERIC_DECODE")
        before=runtime(); out.save("RUNTIME_BEFORE.json",before)
        out.save("INTENT.json",{"execution_id":cfg["execution_id"],"phase":phase,
                 "metadata_only":args.metadata,"actual_domain_admitted":False,
                 "source_freeze_sha256":digest(rawfreeze),"config_sha256":digest(config_raw)})
        if args.metadata:
            result={"status":"METADATA_COMPLETE","runtime":before,"phase":phase,
                    "numeric_calls":0,"actual_backend_qualification":False}
        else:
            require(args.admission is not None,"ROOT_ADMISSION_REQUIRED")
            adm=io.unique_json(raw_read(Path(args.admission).absolute(),1048576))
            require(adm["schema"]=="hepta.pocket-act-bound.root-admission.v1" and
                    adm["execution_id"]==cfg["execution_id"] and adm["phase"]==phase and
                    adm["source_freeze_sha256"]==digest(rawfreeze) and
                    adm["config_sha256"]==digest(config_raw) and
                    adm["scientific_execution_admitted"] is True,"ADMISSION_BINDING")
            require(before==cfg["expected_runtime"],"RUNTIME_ADMISSION")
            checkpoint()
            parameters=io.unique_json(parameter_raw)
            price=mods["price_bounds"].ranges(parameters,c)
            out.save("PRICE_RANGES.public.json",price)
            rows=[]
            if phase!="PROFILE_ONLY":
                rw,ab=mods["rational_words"],mods["act_bounds"]
                raw=io.validate_act_sources(input_raw,req,parameters,with_pooled=(phase=="ACT_ALL72_REAL_BOX"))
                w=rw.decode_f32(raw["weight0"],256*772,c)
                b0=rw.decode_f32(raw["bias0"],256,c)
                base=rw.decode_f32(raw["base"],512,c); bias=rw.decode_f32(raw["bias"],2,c)
                a=rw.decode_f32(raw["a"],64,c); b=rw.decode_f32(raw["b"],2,c)
                logits=rw.decode_f32(raw["logits"],144,c)
                coeff,cb=ab.final_difference(base,bias,a,b,c)
                diameter=ab.summary_diameter(w,coeff,c); log5=rw.log5_outer(c)
                profile=parameters["child_artifact_consumer"]["action_training_profile"]
                require(profile["profile_id"]=="dde97cdc565f3e5b976fb4c2768a7dd15ea678dd0faa8dbba1520160912f82ed","ACT_PROFILE")
                temperature=rw.parameter(profile["action_temperature_training_only"])
                require(temperature>0,"TEMPERATURE")
                for i in range(72):
                    checkpoint()
                    if phase=="ACT_ALL72_REAL_BOX":
                        h=rw.decode_f32(raw["pooled"][i],772,c)
                        row=ab.row_box(i,h,w,b0,coeff,cb,temperature,log5,logits[2*i:2*i+2],
                                       diameter,c,checkpoint)
                    else:
                        row=ab.captured_change_row(i,logits[2*i:2*i+2],temperature,log5,diameter,c)
                    out.save("ROW_%03d.private.json"%i,row); rows.append(row)
                if phase=="ACT_ALL72_REAL_BOX":
                    require(c["F32_words_completed"]==254196 and c["ACT_rows_completed"]==72 and
                            c["pooled_integer_products_completed"]==14155776,"COMPLETE_ACT_BOX_COUNTS")
                else:
                    require(c["F32_words_completed"]==198612 and
                            c["ACT_captured_rows_completed"]==72,"COMPLETE_ACT_CHANGE_COUNTS")
            result={"status":"BOUNDS_COMPLETE","phase":phase,"counts":c,
                    "ideal_box_exclusions":sum(r.get("ideal_real_outer_box_excludes_ACT",False) for r in rows),
                    "ACT_rows_completed":len(rows),
                    "positive_conditional_error_rooms":sum(r.get("below_error_room_positive",False) or r.get("above_error_room_positive",False) for r in rows),
                    "actual_ACT_exclusion":None,
                    "actual_domain_admitted":False,"original_consumer_calls":0,
                    "model_forward_calls":0,"new_parameters":0,"labels_used":0,
                    "orders":0,"fresh_holdout":False}
        checkpoint()
        after=runtime(); out.save("RUNTIME_AFTER.json",after)
        out.save("RUNTIME_DIFF.json",{"equal":before==after,"before":before,"after":after})
        after_source=source_identity(root,freeze); out.save("SOURCE_AFTER.json",after_source)
        entry_equal=raw_read(Path(__file__).absolute())==entry_raw
        freeze_equal=raw_read(root/"SOURCE_FREEZE.json")==rawfreeze
        config_equal=raw_read(Path(args.config).absolute(),1048576)==config_raw
        input_after=[]; changed=[]
        for d in selected_descriptors:
            try:
                b=io.pinned(Path(cfg["payload_root"])/d["path"],d)
                input_after.append({"path":d["path"],"bytes":len(b),"sha256":digest(b)})
            except (ValueError,OSError) as e:
                changed.append({"path":d["path"],"error":str(e)})
        parameter_equal=io.pinned(root/req["public_parameters"]["path"],req["public_parameters"])==parameter_raw
        out.save("INPUT_AFTER.private.json",{"checked":input_after,"failures":changed,
                 "public_parameters_equal":parameter_equal,"entry_equal":entry_equal,
                 "freeze_equal":freeze_equal,"config_equal":config_equal})
        require(before==after and after_source==before_source and entry_equal and
                freeze_equal and config_equal and parameter_equal and not changed,"POST_IDENTITY")
        checkpoint()
        result.update({"worker_elapsed_prefix_seconds":time.monotonic()-started,
                       "all_input_and_source_postchecks_pass":True,
                       "runtime_image_complete_claimed":False})
        out.save("RESULT.json",result); status="SUCCEEDED"
    except Exception as e:
        out.save("FAILURE.json",{"status":"FAILED","type":type(e).__name__,"message":str(e),
                 "counts_completed_or_attempted_as_named":c,
                 "elapsed_prefix_seconds":time.monotonic()-started,
                 "automatic_retry":False,"actual_domain_admitted":False})
    out.save("TERMINAL.json",{"status":status,"intended_exit_code":0 if status=="SUCCEEDED" else 1,
             "elapsed_before_final_inventory":time.monotonic()-started,
             "not_authoritative_process_exit":True,"actual_domain_admitted":False})
    inv=out.inventory()
    out.save("EVIDENCE_MANIFEST.json",{"schema":"hepta.pocket-act-bound.evidence.v1",
             "self_excluded":True,"files":inv,"successful_final_inventory_still_required":True})
    final=out.inventory()
    require(time.monotonic()-started<52.0,"FINALIZATION_TIME")
    print(json.dumps({"status":status,"files":len(final),"bytes":sum(x["bytes"] for x in final),
                      "actual_domain_admitted":False}),flush=True)
    return 0 if status=="SUCCEEDED" else 1

if __name__=="__main__":
    raise SystemExit(main())
