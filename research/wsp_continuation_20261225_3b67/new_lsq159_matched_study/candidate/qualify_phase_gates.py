"""Bounded stdlib metadata fixtures for the actual prior-receipt boundary."""
from pathlib import Path
import ast,hashlib,importlib.util,json,resource,signal,sys,time,traceback

def need(ok,code):
    if not ok:
        raise ValueError(code)

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def wire(value):
    return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()

def get(path,pin):
    raw=Path(path).read_bytes()
    need(ident(raw)==pin,"FROZEN_METADATA_INPUT")
    return raw

def main():
    need(len(sys.argv)==3,"PROTOCOL_AND_NEW_OUTPUT")
    package=Path(__file__).resolve().parents[1]
    protocol_path,out=Path(sys.argv[1]),Path(sys.argv[2])
    protocol_raw=protocol_path.read_bytes()
    p=json.loads(protocol_raw)
    need(p["schema"]=="hepta.lsq159.phase-gates.qualification.v1","SCOPE")
    inputs={n:get(package/n,pin) for n,pin in p["inputs"].items()}
    need(Path(__file__).read_bytes()==inputs["candidate/qualify_phase_gates.py"],"ACTUAL_SELF_SOURCE")
    out.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(5,10))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    def timeout(signum,frame):
        raise TimeoutError("metadata fixture deadline")
    signal.signal(signal.SIGXCPU,timeout);signal.signal(signal.SIGALRM,timeout);signal.alarm(15)
    started=time.monotonic(),time.process_time()
    result={"completed":False,"schema":"hepta.lsq159.phase-gates.qualification-result.v1",
            "protocol":ident(protocol_raw),"real_worlds":0,"real_models":0,
            "synthetic_numeric_fits":0,"entropy_acquisitions":0,"real_phase_executions":0}
    try:
        spec=importlib.util.spec_from_file_location("frozen_entry_metadata_only",package/"candidate/entry.py")
        entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
        expected={"train":set(),"fit_direct":{"train"},"fit_adam":{"train"},
                  "selection":{"train","fit_direct","fit_adam"},"test":{"train","selection"}}
        cases=[]
        def setup(name,phase):
            root=out/"fixtures"/name;root.mkdir(parents=True)
            receipts={}
            for previous in ("train","fit_direct","fit_adam","selection"):
                receipt={"schema":"hepta.learned-lsq159.entry-receipt.v1","phase":previous,
                    "exit_code_before_receipt":0,"source_request_postcheck_completed":True,
                    "failure":None,"source_manifest":p["source_manifest"],"protocol":p["study_protocol"],
                    "fixture_only_not_a_real_execution_receipt":True}
                path=root/previous/"ENTRY_RECEIPT.json";path.parent.mkdir()
                path.write_bytes(wire(receipt));receipts[previous]=ident(path.read_bytes())
            request={"source_manifest":p["source_manifest"],"protocol":p["study_protocol"],
                     "prior_complete_entry_receipts":{k:receipts[k] for k in expected[phase]}}
            return root,request
        for phase in expected:
            root,request=setup("valid_"+phase,phase)
            first=entry.verified_prior_receipts(root,phase,request)
            need(first==entry.verified_prior_receipts(root,phase,request)
                 and set(first)==expected[phase],"VALID_EXACT_PHASE_SET")
            cases.append({"name":"valid_"+phase,"accepted":True})
        negatives=[
            ("missing_key",None,None,"EXACT_REQUIRED_PRIOR_PHASES"),
            ("unexpected_key",None,None,"EXACT_REQUIRED_PRIOR_PHASES"),
            ("wrong_pin",None,None,"ENTRY_INPUT_PIN"),
            ("wrong_phase","phase","selection","SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("failed_exit","exit_code_before_receipt",1,"SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("boolean_exit","exit_code_before_receipt",False,"SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("postcheck_incomplete","source_request_postcheck_completed",False,"SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("failure_present","failure",{"type":"fixture"},"SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("source_mismatch","source_manifest",{"bytes":1,"sha256":"1"*64},"SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("protocol_mismatch","protocol",{"bytes":1,"sha256":"2"*64},"SUCCESSFUL_BOUND_PRIOR_PHASE"),
            ("changed_after_first_read",None,None,"ENTRY_INPUT_PIN"),
        ]
        for name,field,value,fragment in negatives:
            root,request=setup(name,"fit_direct")
            path=root/"train/ENTRY_RECEIPT.json"
            if name=="missing_key":
                request["prior_complete_entry_receipts"]={}
            elif name=="unexpected_key":
                request["prior_complete_entry_receipts"]["selection"]=ident((root/"selection/ENTRY_RECEIPT.json").read_bytes())
            elif name=="wrong_pin":
                request["prior_complete_entry_receipts"]["train"]={"bytes":1,"sha256":"0"*64}
            elif name=="changed_after_first_read":
                entry.verified_prior_receipts(root,"fit_direct",request)
                path.write_bytes(path.read_bytes()+b" ")
            else:
                receipt=json.loads(path.read_bytes());receipt[field]=value
                path.write_bytes(wire(receipt))
                request["prior_complete_entry_receipts"]["train"]=ident(path.read_bytes())
            try:
                entry.verified_prior_receipts(root,"fit_direct",request)
            except ValueError as exc:
                need(fragment in str(exc),"EXPECTED_NEGATIVE_CLASS")
                cases.append({"name":name,"accepted":False,"error":str(exc)})
            else:
                raise AssertionError("metadata guard accepted "+name)
        need(len(cases)==16,"SIXTEEN_METADATA_CASES")
        tree=ast.parse(inputs["candidate/orchestrate.py"])
        defs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
        calls=lambda fn,name:[n for n in ast.walk(fn) if isinstance(n,ast.Call)
                             and isinstance(n.func,ast.Name) and n.func.id==name]
        initial=sorted(calls(defs["run"],"phase_input_check"),key=lambda n:n.lineno)[0]
        need(any(k.arg=="evaluation" and isinstance(k.value,ast.Constant) and k.value.value is False
                 for k in initial.keywords),"INITIAL_EVALUATION_BYTES_NOT_READ")
        test_gate=sorted(calls(defs["test"],"phase_input_check"),key=lambda n:n.lineno)[0]
        parameter_loop=next(n for n in defs["test"].body if isinstance(n,ast.For))
        need(test_gate.lineno>parameter_loop.end_lineno,"TRUTH_READ_AFTER_PARAMETER_LOOP_SOURCE_ORDER")
        run_text=ast.get_source_segment(inputs["candidate/orchestrate.py"].decode(),defs["run"])
        need('ASSETS_MANIFEST_UNCHANGED_AFTER' in run_text and 'assets_raw=read(' in run_text,
             "ASSETS_AFTER_GATE_PRESENT")
        for name,pin in p["inputs"].items():
            need(get(package/name,pin)==inputs[name],"METADATA_SOURCE_UNCHANGED_AFTER")
        need(protocol_path.read_bytes()==protocol_raw and "numpy" not in sys.modules
             and "torch" not in sys.modules,"NO_NUMERIC_MODEL_IMPORT")
        result.update(completed=True,cases=cases,metadata_cases=16,
            static_order_witness={"initial_read_evaluation":False,
                "test_evaluation_read_line":test_gate.lineno,"parameter_loop_end_line":parameter_loop.end_lineno,
                "ASSETS_after_gate_present":True,"not_a_real_TEST_execution":True},
            inputs_rechecked=len(inputs))
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        signal.alarm(0)
        result["CPU_seconds"]=time.process_time()-started[1]
        result["wall_seconds"]=time.monotonic()-started[0]
        result["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        (out/"RESULT.json").write_bytes(wire(result))
    print(json.dumps({"completed":result["completed"],"metadata_cases":result.get("metadata_cases"),
                      "error":result.get("error"),"real_worlds":0}))
    return 0 if result["completed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
