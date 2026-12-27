"""One local metadata integration: actual recovered public collect, no model calls."""
from pathlib import Path
import base64, hashlib, json, os, resource, sys, time, traceback

ROOT=Path("/workspace/scratch/29c21622cfa1")
SOURCE=ROOT/"repo_audit_n7_existing_recovery_audit_v1/consumer_source/frozen_source"
PUBLIC=ROOT/"root_n7_collect_actual_readback_v1/expanded"
OUT=ROOT/"root_n7_consumer_integration_actual_v1/actual"
EXPECTED="704e68d1be7df603cdfa763c9c7c344f735c49d4caed0ab156297ac7b4bf017d"

def typed(v):
    if isinstance(v,bytes): return {"$bytes_base64":base64.b64encode(v).decode()}
    if isinstance(v,Path): return {"$path":str(v)}
    if type(v) is tuple: return {"$tuple":[typed(x) for x in v]}
    if type(v) is list: return [typed(x) for x in v]
    if type(v) is dict: return {k:typed(x) for k,x in v.items()}
    if v is None or type(v) in (str,int,bool,float): return v
    raise TypeError(type(v).__name__)

def save(name,value):
    raw=(json.dumps(typed(value),ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    if len(raw)>2<<20: raise ValueError("Bounded metadata return")
    with (OUT/name).open("xb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def main():
    OUT.mkdir(parents=True,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(60,70))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    began=time.perf_counter()
    request={"schema":"ndu.actual-recovery-helper-integration.v1","source_manifest":EXPECTED,
             "source_root":str(SOURCE),"public_collect_root":str(PUBLIC),
             "public_archive_sha256":"cc71c3872f4587b6c8882b533086d91a38b28fd6b3e5ad048865109fcc774c85",
             "matrix":["source_admission","collected_admission"],
             "outer_transport_gate_or_G_R_T_S_execution":False,"model_encoder_native_codec_target_calls":0,
             "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save("REQUEST.json",request)
    try:
        sys.path.insert(0,str(SOURCE/"dependencies/window/source"))
        sys.path.insert(0,str(SOURCE/"source"))
        import pp_io
        files=pp_io.source(SOURCE,EXPECTED)
        import n7_recovered_windows as amendment
        policy=json.loads((SOURCE/"WINDOW_RECOVERY_ACCEPTANCE.json").read_text())
        plan=json.loads((SOURCE/policy["plan"]["name"]).read_text())
        context=amendment.source_admission(SOURCE,plan)
        source_return=save("SOURCE_ADMISSION_RETURN.json",context)
        fixed=policy["phases"]["collect"]
        binding={"original_root":fixed["root"],"receipt":{k:fixed["receipt"][k] for k in ("bytes","sha256")},
                 "archive":fixed["archive"]}
        result=json.loads((PUBLIC/"RESULT.json").read_text())
        after=json.loads((PUBLIC/"SOURCE_AFTER.json").read_text())
        public=json.loads((PUBLIC/"public/OBSERVED_MANIFEST.json").read_text())
        returned=amendment.collected_admission(context,binding,context["normals"]["collect"],
                context["receipts"]["collect"],result,after,public,local_root=PUBLIC)
        collect_return=save("COLLECTED_ADMISSION_RETURN.json",returned)
        if pp_io.source(SOURCE,EXPECTED)!=files: raise ValueError("Frozen source changed")
        if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=request["script_sha256"]:
            raise ValueError("Integration runner changed")
        summary={"passed":True,"source_member_count":len(files),"normal_sets":len(context["normals"]),
                 "recovered_receipts":len(context["receipts"]),"source_return":source_return,
                 "collected_return":collect_return,"wall_seconds":time.perf_counter()-began,
                 "source_unchanged":True,"actual_calls":2,
                 "outer_transport_or_G_R_T_S_execution":False,
                 "model_encoder_native_codec_target_calls":0}
        save("RESULT.json",summary);print(json.dumps(summary,sort_keys=True));return 0
    except BaseException as e:
        save("FAILURE.json",{"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),
                            "wall_seconds":time.perf_counter()-began})
        raise

if __name__=="__main__":
    raise SystemExit(main())

