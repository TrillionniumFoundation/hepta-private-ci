"""Fresh randomized same-host Direct_A versus qualified cached gate, without shadow work."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time
import traceback

for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "2b174c214632a8f56253b2c25c20cd09f12d9b320515f596427d20a85fd80358"
ORDER_SHA = "25ca6762a5334f8f5df8020c5173895f939c1701c383e650e9c6302276ecd1de"
GATE_SOURCE_SHA = "8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def dump(path, value):
    pending = path.with_name(path.name+".pending")
    with pending.open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True); f.write("\n")
    os.replace(pending, path)

def import_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def main(args):
    if not __debug__:
        raise RuntimeError("run without Python -O")
    entry_cpu, entry_wall = time.process_time_ns(), time.perf_counter_ns()
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output/"results.json").exists():
        raise FileExistsError("preserve previous results; use a new output directory")
    manifest = json.loads((HERE/"FROZEN_PERFORMANCE.json").read_text())
    for name, digest in manifest["files"].items():
        if sha(HERE/name) != digest:
            raise ValueError("performance source changed: "+name)
    if sha(HERE/"PROTOCOL.md") != PROTOCOL_SHA or sha(HERE/"ORDER.json") != ORDER_SHA:
        raise ValueError("performance protocol/order changed")
    if sha(args.gate/"FROZEN_QUALIFICATION.json") != GATE_SOURCE_SHA:
        raise ValueError("qualified gate source changed")
    sys.path.insert(0, str(args.gate))
    qualification = import_file("r18_gate_qualified_loader", args.gate/"qualify.py")
    (_, fast_manifest, _, expected, _, xi, labels, baseline, restoration,
     fast, direct, _) = qualification.sources(args)
    import numpy as np
    import scipy
    import norm_gate as gate
    runtime = io.StringIO()
    with contextlib.redirect_stdout(runtime):
        np.show_config()
        if hasattr(np, "show_runtime"): np.show_runtime()
    try:
        from threadpoolctl import threadpool_info
        pools = threadpool_info()
    except ImportError:
        pools = None
    for pool in pools or []:
        if pool.get("num_threads") != 1:
            raise ValueError("numerical pool is not one thread")
    order = json.loads((HERE/"ORDER.json").read_text())["runs"]
    if len(order) != 12 or len({r["identity"] for r in order}) != 12:
        raise ValueError("bad frozen order")
    old_arrays = {}
    for width in (8, 256):
        p = expected/("predictions-"+str(width)+"-q24_exact.npz")
        if sha(p) != fast_manifest["expected/"+p.name]:
            raise ValueError("historical archive changed")
        with np.load(p, allow_pickle=False) as z:
            old_arrays[width] = {n:z[n].copy() for n in ("predictions","proposals","statuses")}
    result = {"schema":"r18-gate-randomized-performance-v1","metadata":{
        "performance_manifest_sha256":sha(HERE/"FROZEN_PERFORMANCE.json"),
        "gate_source_manifest_sha256":GATE_SOURCE_SHA,
        "protocol_sha256":PROTOCOL_SHA,"order_sha256":ORDER_SHA,
        "dataset_sha256":fast_manifest["inputs/cases.npz"],"restoration":restoration,
        "python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
        "platform":platform.platform(),"machine":platform.machine(),"node":platform.node(),
        "pid":os.getpid(),"cpu_count":os.cpu_count(),"numpy_runtime":runtime.getvalue(),
        "threadpools":pools,"source_sha256":manifest["files"],
        "order":order,"seed":17022,"one_process":True,"shadow_enabled":False,
        "sparse_enabled":False,"network_required":False,
        "primary_metric":"complete_checked_replay_boundary_cpu_ns",
        "secondary_metric":"original_direct_online_cpu_ns",
        "scope":"Same-host fixed development replay; complete per-run input/validation/output costs; no float-relative claim"},
        "runs":[],"summary":{}}
    dump(args.output/"results.json",result)
    c = int(baseline["Y"].shape[1])
    for item in order:
        identity,width,arm = item["identity"],int(item["width"]),item["arm"]
        print(json.dumps({"start":identity}),flush=True)
        begin_cpu,begin_wall = time.process_time_ns(),time.perf_counter_ns()
        gate.reset_counters();fast.COUNTERS.clear()
        direct.IntegerRidgeState = fast.IntegerRidgeState if arm=="DIRECT_A" else gate.IntegerRidgeState
        rows = np.array(xi,dtype=np.int64,copy=True,order="C")
        ys = np.array(labels,dtype=np.int64,copy=True,order="C")
        events = list(baseline["stream"](width))
        if rows.ndim!=2 or ys.shape!=(len(rows),) or not np.all((rows==0)|(rows==1)):
            raise ValueError("input shape/binary validation")
        if np.any(ys<0) or np.any(ys>=c):
            raise ValueError("input label range")
        input_cpu,input_wall = time.process_time_ns(),time.perf_counter_ns()
        report,prediction,proposals,statuses = direct.direct_run(events,rows,ys,baseline)
        driver_cpu,driver_wall = time.process_time_ns(),time.perf_counter_ns()
        arrays={"predictions":prediction,"proposals":proposals,"statuses":statuses}
        differences, array_meta = {},{}
        for name,value in arrays.items():
            old=old_arrays[width][name]
            if value.shape!=old.shape or value.dtype!=old.dtype:
                raise AssertionError("array shape/dtype changed")
            differences[name]=int((value!=old).sum())
            array_meta[name]={"shape":list(value.shape),"dtype":str(value.dtype),
                              "elements":value.size,"sha256":hashlib.sha256(value.tobytes()).hexdigest()}
        path=args.output/(identity+".npz")
        with path.open("xb") as f:np.savez_compressed(f,**arrays)
        archive_hash=sha(path)
        accepted=prediction>=0
        refusal_ids=[np.flatnonzero(~accepted[p]).tolist() for p in (0,1)]
        statuses_count={str(int(k)):int(v) for k,v in zip(*np.unique(statuses,return_counts=True))}
        output_cpu,output_wall=time.process_time_ns(),time.perf_counter_ns()
        phase_cpu={"input_prepare_ns":input_cpu-begin_cpu,"driver_total_ns":driver_cpu-input_cpu,
                   "output_verify_serialize_ns":output_cpu-driver_cpu}
        phase_wall={"input_prepare_ns":input_wall-begin_wall,"driver_total_ns":driver_wall-input_wall,
                    "output_verify_serialize_ns":output_wall-driver_wall}
        if gate.COUNTERS.get("shadow_calls",0) or gate.COUNTERS.get("shadow_decisions",0):
            raise AssertionError("shadow work reached timed arm")
        if sum(report["cost_ns"].values())+report["measured_other_cpu_ns"]!=report["cpu_ns"]:
            raise AssertionError("online cost accounting")
        if sum(report["phase_cpu_ns"])!=report["cpu_ns"]:
            raise AssertionError("online phase accounting")
        if phase_cpu["driver_total_ns"]<report["cpu_ns"] or phase_wall["driver_total_ns"]<report["wall_ns"]:
            raise AssertionError("nested clock exceeds enclosing driver")
        report.update(item, boundary_cpu_ns=output_cpu-begin_cpu,boundary_wall_ns=output_wall-begin_wall,
                      boundary_cpu_phases=phase_cpu,boundary_wall_phases=phase_wall,
                      driver_outside_online_cpu_ns=phase_cpu["driver_total_ns"]-report["cpu_ns"],
                      driver_outside_online_wall_ns=phase_wall["driver_total_ns"]-report["wall_ns"],
                      arrays=array_meta,archive_sha256=archive_hash,differences=differences,
                      accepted_rows=int(accepted.sum()),refused_rows=int((~accepted).sum()),
                      refusal_ids=refusal_ids,status_counts=statuses_count,
                      gate_counts=dict(gate.COUNTERS),gate_detail_cpu_ns=dict(gate.DETAIL_CPU_NS),
                      frozen_branch_counts=dict(fast.COUNTERS),
                      clock_nesting="gate details inside original online stages inside driver inside complete boundary",
                      shadow_enabled=False,sparse_enabled=False)
        result["runs"].append(report);dump(args.output/"results.json",result)
        print(json.dumps({"done":identity,"boundary_cpu_ns":report["boundary_cpu_ns"],
                          "online_cpu_ns":report["cpu_ns"],"differences":differences}),flush=True)
        if any(differences.values()):
            raise AssertionError("changed original arrays; preserved failed run")
    for width in (8,256):
        by_repeat=[]
        for repeat in range(3):
            pair={r["arm"]:r for r in result["runs"] if r["width"]==width and r["repeat"]==repeat}
            a,b=pair["DIRECT_A"],pair["TIERED_GATE"]
            by_repeat.append({"repeat":repeat,"identities":[a["identity"],b["identity"]],
                "direct_over_gate":{metric:a[metric]/b[metric] for metric in
                                    ("boundary_cpu_ns","boundary_wall_ns","cpu_ns","wall_ns")}})
        metrics={}
        for metric in ("boundary_cpu_ns","boundary_wall_ns","cpu_ns","wall_ns"):
            samples={arm:[r[metric] for r in result["runs"] if r["width"]==width and r["arm"]==arm]
                     for arm in ("DIRECT_A","TIERED_GATE")}
            arm_stats={arm:{"samples_ns":v,"median_ns":statistics.median(v),"min_ns":min(v),"max_ns":max(v)}
                       for arm,v in samples.items()}
            ratios=[p["direct_over_gate"][metric] for p in by_repeat]
            metrics[metric]={"arms":arm_stats,
                "ratio_of_arm_medians":arm_stats["DIRECT_A"]["median_ns"]/arm_stats["TIERED_GATE"]["median_ns"],
                "median_paired_ratio":statistics.median(ratios),"paired_ratio_min":min(ratios),
                "paired_ratio_max":max(ratios),"all_three_pairs_improve":all(v>1 for v in ratios)}
        result["summary"][str(width)]={"paired_runs":by_repeat,"metrics":metrics}
    result["complete"]=True
    result["entry_cpu_ns_before_final_write"]=time.process_time_ns()-entry_cpu
    result["entry_wall_ns_before_final_write"]=time.perf_counter_ns()-entry_wall
    result["boundary_cpu_ns_sum"]=sum(r["boundary_cpu_ns"] for r in result["runs"])
    result["boundary_wall_ns_sum"]=sum(r["boundary_wall_ns"] for r in result["runs"])
    result["entry_outside_run_boundaries_cpu_ns"]=result["entry_cpu_ns_before_final_write"]-result["boundary_cpu_ns_sum"]
    result["entry_outside_run_boundaries_wall_ns"]=result["entry_wall_ns_before_final_write"]-result["boundary_wall_ns_sum"]
    dump(args.output/"results.json",result)
    print(json.dumps({"complete":True,"runs":len(result["runs"]),"shadow_enabled":False}),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--fast",type=Path,required=True)
    parser.add_argument("--direct",type=Path,required=True)
    parser.add_argument("--gate",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:main(args)
    except BaseException:
        failure=traceback.format_exc();print(failure,file=sys.stderr,flush=True)
        try:
            with (args.output/"failure.txt").open("x") as f:f.write(failure)
        except OSError:pass
        raise
