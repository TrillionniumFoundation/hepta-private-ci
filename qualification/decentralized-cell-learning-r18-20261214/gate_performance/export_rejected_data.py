"""Read rejected builder frame data without changing its source-limit guard."""
import hashlib,importlib.util,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent;path=root/"build_cloud.py"
spec=importlib.util.spec_from_file_location("rejected_builder",path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
probe=root/"never_submitted_oversize.py";sys.argv=[str(path),"--output",str(probe)]
try:m.main()
except ValueError as exc:
    if str(exc)!="source limit exceeded before any plan/execute":raise
    t=exc.__traceback__;v=None
    while t:
        if t.tb_frame.f_code.co_name=="main" and Path(t.tb_frame.f_code.co_filename)==path:v=dict(t.tb_frame.f_locals)
        t=t.tb_next
    if v is None or probe.exists():raise RuntimeError("unexpected preflight")
    out=root/"transport_inputs";out.mkdir(exist_ok=False)
    files={"original_input.pack":v["raw"],"oversize_entry.data":v["task"].encode(),"member_manifest.json":v["header_raw"]}
    ids={}
    for n,b in files.items():
        with (out/n).open("xb") as f:f.write(b)
        ids[n]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    r={"schema":"r18-gate-rejected-preflight-data-v1","files":ids,"error":str(exc),"original_builder_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"original_compressed_sha256":hashlib.sha256(v["compressed"]).hexdigest(),"compiled_only":True,"benchmark_executed":False,"submitted":False,"guard_preserved":True}
    (out/"capture.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(json.dumps(r,indent=2))
else:raise RuntimeError("expected rejection missing")
