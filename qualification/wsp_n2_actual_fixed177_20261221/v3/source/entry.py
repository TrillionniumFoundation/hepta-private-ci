"""Pinned entry; runtime denial and numerical gate precede any model/world parsing."""
import json,os,sys,time,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from value_io import need,checked_file,canonical
from contract import KEY,validate_protocol
from durability import sync_directory
from runtime_guard import limits,runtime_denials_and_inventory,profile,rounding_check,exact_f32_lift_bytes

def main():
    start=time.process_time();wall=time.monotonic();worker_invoked=False;p=None;pin=None
    try:
        if sys.flags.optimize!=0:raise ValueError("assertions must remain enabled")
        path=Path(sys.argv[1]).resolve();pin={"path":str(path),"bytes":int(sys.argv[2]),"sha256":sys.argv[3]}
        p=json.loads(checked_file(pin));validate_protocol(p)
        need(sys.executable==p["Python_binary"]["path"],"original exact executable path")
        checked_file(p["Python_binary"])
        for item in p["source_pins"].values():checked_file(item)
        for item in p["all_input_pins"]:checked_file(item)
        for item in p["numeric_dependency_pins"]:checked_file(item)
        bound_limits=limits();guard,denied=runtime_denials_and_inventory()
        import numpy as np
        from worker_once import run
        binding=json.loads(checked_file(p["binding_pin"]))
        worker_invoked=True
        result=run(np,p,pin,binding,p["binding_pin"],profile,rounding_check,exact_f32_lift_bytes,
                   {"limits":bound_limits,"denials":guard},denied)
        ok=result["scientific_completed"] is True
        terminal={"status":"WORKER_RETURNED","worker_invoked":True,"scientific_completed":ok,
            "worker_counts":result["counts"],"entry_process_cpu_total_seconds":time.process_time(),
            "entry_cpu_increment_seconds":time.process_time()-start,"entry_wall_seconds":time.monotonic()-wall}
    except BaseException as e:
        ok=False;terminal={"status":"ENTRY_FAILURE","worker_invoked":worker_invoked,"error":repr(e),
            "traceback":traceback.format_exc(),"scientific_completed":False,
            "scientific_calls_known_zero":not worker_invoked,"entry_process_cpu_total_seconds":time.process_time(),
            "entry_wall_seconds":time.monotonic()-wall}
    terminal.update(schema="wsp.n2-fixed177.worker-entry.v1",scientific_key=KEY,protocol=pin)
    if type(p) is dict:
        target=Path(p["execution_root"])/"ENTRY_RESULT.json"
        with target.open("xb") as f:f.write(canonical(terminal)+b"\n");f.flush();os.fsync(f.fileno())
        sync_directory(target.parent)
    print(json.dumps({"status":terminal["status"],"scientific_completed":ok,"worker_invoked":worker_invoked}),flush=True)
    return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())
