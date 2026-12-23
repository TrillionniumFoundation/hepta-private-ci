"""Compare all saved baseline/edited kernels with a separately versioned q+ profile."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

FILES = ("compare_saved.py", "kernel_math.py", "saved_io.py", "PROTOCOL_ZH.md",
         "INPUT_BINDINGS.json", "references/positive_midpoint.py")
PLAN = {
    "schema": "hepta.mnist.positive-saved-comparison.plan.v1",
    "starts": [4320, 7680, 9280], "arms": ["baseline", "edited"], "shape_per_arm": [32, 10, 10, 3],
    "grid_size": 4503599627370496, "kernel_rows": 19200, "npz_decodes": 3,
    "original_bad_nodes": 20, "original_bad_counts": [7, 10, 3],
    "checks_per_return": 12, "expected_kernel_checks": 230400, "cooperative_seconds": 110,
    "expected_work": {"compile_attempts": 19200, "compile_returns": 19200, "compile_refusals": 0,
        "kernel_checks": 230400, "failed_kernel_checks": 0, "compiler_ratio_conversions": 57600,
        "compiler_integer_divisions": 57600, "compiler_integer_boundary_count": 57600,
        "kernel_rows_written": 19200, "npz_decodes": 3, "original_bad_rows_written": 20},
    "model_forward_calls": 0, "leaf_score_calls": 0, "old_compiler_calls": 0,
    "selector_calls": 0, "rng_calls": 0, "optimizer_updates": 0,
}


def fixed_file(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("ordinary_source")
    b = path.read_bytes()
    t = path.lstat()
    if (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns) != (
            t.st_dev,t.st_ino,t.st_mode,t.st_nlink,t.st_size,t.st_mtime_ns,t.st_ctime_ns):
        raise ValueError("source_changed_during_read")
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}, b


def source_gate(root, expected):
    freeze_id, data = fixed_file(root/"SOURCE_FREEZE.json")
    if freeze_id["sha256"] != expected:
        raise ValueError("source_freeze_hash")
    freeze = json.loads(data)
    if (freeze["schema"] != "hepta.mnist.positive-saved-comparison.freeze.v1"
            or freeze["plan"] != PLAN or set(freeze["files"]) != set(FILES)):
        raise ValueError("source_freeze_schema")
    observed = {}
    for p in root.rglob("*"):
        if p.is_symlink():
            raise ValueError("source_symlink")
        if p.is_dir():
            if p != root/"references":
                raise ValueError("source_extra_directory")
        else:
            observed[str(p.relative_to(root))] = fixed_file(p)[0]
    if observed != freeze["files"] | {"SOURCE_FREEZE.json":freeze_id}:
        raise ValueError("source_closed_identity")
    return freeze, freeze_id, observed


def main():
    started = time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    request_id, raw_request = fixed_file(args.request)
    if request_id["sha256"] != args.request_sha256:
        raise ValueError("fixed_request")
    request = json.loads(raw_request)
    root = Path(__file__).resolve().parent
    freeze, freeze_id, source_before = source_gate(root, request["source_freeze_sha256"])
    if not (sys.flags.isolated == 1 and sys.flags.dont_write_bytecode == 1 and sys.flags.optimize == 0
            and __debug__ and sys.byteorder == "little" and sys.flags.no_site == 0):
        raise ValueError("fixed_interpreter_flags")
    if {"positive_midpoint","kernel_math","saved_io","numpy","torch"} & set(sys.modules):
        raise ValueError("unexpected_preimport")
    sys.path[:0] = [str(root), str(root/"references")]
    from saved_io import Ledger, identity, load_pins, need, publication_gate, upstream_gate, write_json
    from kernel_math import CHECK_NAMES, compare, pack
    ledger = Ledger(started, (time.perf_counter_ns()-started[0],time.process_time_ns()-started[1]))
    for name in PLAN["expected_work"]:
        ledger.count(name, 0)
    bindings = json.loads((root/"INPUT_BINDINGS.json").read_bytes())
    need(request["schema"] == "hepta.mnist.positive-saved-comparison.request.v1"
         and request["plan"] == PLAN and len(CHECK_NAMES) == 12, "request_plan")
    output, cache = Path(request["output"]), Path(request["cache"])
    protected = [root, args.request.resolve(), Path(request["publication_receipt"]["path"])]
    protected += [Path(pin["path"]) for pin in bindings["inputs"].values()]
    for p in (output, cache):
        need(p.is_absolute() and p.resolve(strict=False) == p and not p.exists(), "fresh_output_cache")
        need(all(p != q and p not in q.parents and q not in p.parents for q in protected), "output_input_overlap")
    need(output != cache and output not in cache.parents and cache not in output.parents
         and sys._xoptions.get("pycache_prefix") == str(cache), "cache_contract")
    output.mkdir(); cache.mkdir()
    errors, summaries, originals, issues = [], [], [], []
    first_failure = None
    before = after = runtime_before = runtime_after = pub_before = None
    source_after, stream, binary, compressed = None, None, None, None
    def deadline():
        need(time.perf_counter_ns()-started[0] < PLAN["cooperative_seconds"]*1_000_000_000, "cooperative_deadline")
    def dump(name, value):
        write_json(output/name, value, pack, ledger)
    try:
        with ledger.phase("initial_output"):
            dump("START.json", {"request":request,"request_identity":request_id,"source_identity":source_before})
        pub_before = publication_gate(request, freeze, freeze_id, ledger)
        with ledger.phase("runtime_import"):
            exe = Path(sys.executable).resolve()
            need(identity(exe,True)[0] == bindings["runtime"]["python_binary"] and list(sys.version_info[:3]) == [3,14,4],
                 "python_runtime")
            import numpy as np
            import fractions
            runtime_before = {"python":identity(exe,True)[0], "numpy_entry":identity(Path(np.__file__).resolve(),True)[0],
                              "fractions":identity(Path(fractions.__file__).resolve(),True)[0]}
            need(np.__version__ == "2.3.5" and runtime_before == bindings["runtime"]["identities"]
                 and "torch" not in sys.modules, "numpy_fraction_runtime")
        before, raw = load_pins(bindings, ledger, "input_read_before")
        with ledger.phase("input_contract_checks"):
            bad, original_summary = upstream_gate(raw, bindings["inputs"], source_before["references/positive_midpoint.py"])
        from positive_midpoint import compile_positive_midpoint
        with ledger.phase("record_open"):
            binary = (output/"KERNEL_RECORDS.jsonl.gz").open("xb")
            compressed = gzip.GzipFile(fileobj=binary,mode="wb",mtime=0)
            stream = io.TextIOWrapper(compressed,encoding="utf-8",newline="\n")
        for batch_index, start in enumerate(PLAN["starts"]):
            deadline()
            name = "BATCH_"+str(start).zfill(5)+".saved_diagnostic_arrays.npz"
            with ledger.phase("npz_decode"):
                with np.load(io.BytesIO(raw["diagnostic/"+name]),allow_pickle=False) as z:
                    keys = ("id","baseline_actor_1_probability","baseline_actor_1_cdf","edited_actor_1_probability",
                            "edited_actor_1_failure_probability","edited_actor_1_failure_cdf","derived_bad_row")
                    a = {key:z[key] for key in keys}
                    ledger.count("npz_decodes")
                    ledger.count("arrays_decoded",len(keys))
                    ledger.count("decoded_array_bytes",sum(x.nbytes for x in a.values()))
            with ledger.phase("array_contract_checks"):
                ids = a["id"]; old_bad = a["derived_bad_row"]
                need(ids.dtype == np.dtype("<i8") and np.array_equal(ids,np.arange(2000000+start,2000032+start)), "saved_ids")
                need(old_bad.dtype == np.dtype("?") and old_bad.shape == (3200,)
                     and int(old_bad.sum()) == PLAN["original_bad_counts"][batch_index], "original_bad_mask")
                ps = [a[arm+"_actor_1_probability"] for arm in PLAN["arms"]]
                need(all(x.shape == (32,10,10,3) and x.dtype == np.dtype("<f8")
                         and bool(np.isfinite(x).all()) and bool(((x >= 0)&(x <= 1)).all())
                         and bool((x[...,1] == 0).all()) for x in ps), "raw_probability_schema")
                need(a["edited_actor_1_failure_probability"].shape == (3200,3)
                     and a["edited_actor_1_failure_probability"].tobytes() == ps[1].tobytes(), "old_flattening")
                need({r for r in range(3200) if old_bad[r]} == {r for s,r in bad if s == start}, "original_bad_set")
                saved_cdf = np.stack((a["baseline_actor_1_cdf"],a["edited_actor_1_failure_cdf"].reshape(32,10,10,3)))
                need(saved_cdf.shape == (2,32,10,10,3) and saved_cdf.dtype == np.dtype("<f8"), "saved_old_cdf_shape")
                shape=(2,32,10,10,3); row_shape=shape[:-1]
                out={"id":ids,"raw_probability":np.stack(ps),"old_saved_cdf":saved_cdf,
                     "original_guard_bad":np.stack((np.zeros_like(old_bad),old_bad)).reshape(row_shape),
                     "new_counts":np.full(shape,-1,dtype=np.int64),
                     **{k:np.full(shape,np.nan,dtype=np.float64) for k in ("new_mass","new_cdf","new_width")},
                     "local_TV_display":np.full(row_shape,np.nan,dtype=np.float64),
                     "compiled":np.zeros(row_shape,dtype=np.bool_),"passed":np.zeros(row_shape,dtype=np.bool_),
                     "checks":np.zeros(row_shape+(12,),dtype=np.bool_),
                     "positive_classes":np.zeros(row_shape,dtype=np.int64)}
            for arm_index, arm in enumerate(PLAN["arms"]):
                max_tv, max_row, compiled_rows, issue_rows = None, None, 0, 0
                for flat,p_row in enumerate(ps[arm_index].reshape(3200,3)):
                    if flat % 128 == 0:
                        deadline()
                    b, rem=divmod(flat,100); i,j=divmod(rem,10)
                    old = arm == "edited" and bool(old_bad[flat])
                    probability=tuple(float(x) for x in p_row)
                    if old:
                        original=bad[(start,flat)]
                        need(original["input_id"] == int(ids[b]) and original["initial_token"] == i
                             and original["refined_token"] == j
                             and [v["hex"] for v in original["probability"]] == [x.hex() for x in probability],
                             "original_bad_node_bytes")
                    record,numeric=compare(probability,PLAN["grid_size"],old,compile_positive_midpoint,ledger)
                    record.update(batch_start=start,batch_index=start//32,arm=arm,c=0 if arm=="baseline" else -10,
                                  flat_row=flat,local_input=b,input_id=int(ids[b]),initial_token=i,
                                  first_action="T",refined_token=j,action_order=["STOP","T_illegal","I"],
                                  new_profile="hepta.positive-support-midpoint.binary64-ratio.v1",
                                  original_edited_batch_q_missing=True)
                    index=(arm_index,b,i,j)
                    out["positive_classes"][index]=record["positive_classes"]
                    if numeric is not None:
                        compiled_rows+=1;out["compiled"][index]=True
                        for field in ("counts","mass","cdf","width"):out["new_"+field][index]=numeric[field]
                        out["local_TV_display"][index]=numeric["TV_display"]
                        out["checks"][index]=numeric["checks"];out["passed"][index]=numeric["passed"]
                        if max_tv is None or record["local_TV"]>max_tv:
                            max_tv,max_row=record["local_TV"],flat
                    if record["issues"]:
                        issue_rows+=1
                        issues.append({"batch_start":start,"arm":arm,"flat_row":flat,"issues":record["issues"]})
                        if first_failure is None:
                            first_failure = {"phase":"kernel_comparison",**issues[-1]}
                    if old:
                        originals.append({"original":original,"new_comparison":record})
                        ledger.count("original_bad_rows_written")
                    with ledger.phase("record_serialize_write"):
                        try:
                            stream.write(json.dumps(pack(record),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
                        except BaseException as error:
                            ledger.io_failures.append({"phase":"record","type":type(error).__name__,"message":str(error)})
                            raise
                        ledger.count("kernel_rows_written")
                summaries.append({"batch_start":start,"arm":arm,"rows":3200,"compiled":compiled_rows,
                                  "issue_rows":issue_rows,"maximum_exact_local_TV":max_tv,"first_maximum_flat_row":max_row})
            with ledger.phase("array_write"):
                try:
                    with (output/("BATCH_"+str(start).zfill(5)+".comparison.npz")).open("xb") as f:
                        np.savez_compressed(f,**out);f.flush();os.fsync(f.fileno())
                    ledger.count("arrays_written",len(out));ledger.count("array_payload_bytes_written",sum(x.nbytes for x in out.values()))
                except BaseException as error:
                    ledger.io_failures.append({"phase":"array_write","type":type(error).__name__,"message":str(error)})
                    raise
        deadline()
        need(all(ledger.counts.get(k,0) == v for k,v in PLAN["expected_work"].items()),"complete_work_plan")
        need(not issues and len(originals)==20,"all_kernel_checks_and_original_bad_nodes")
    except BaseException as error:
        errors.append({"phase":"gates_or_comparison","type":type(error).__name__,"message":str(error),
                       "traceback":traceback.format_exc()})
        if first_failure is None:
            first_failure = errors[-1]
    finally:
        with ledger.phase("record_close"):
            for object_to_close in (stream,compressed):
                if object_to_close is not None:
                    try:object_to_close.close()
                    except BaseException as error:
                        ledger.io_failures.append({"phase":"record_close","type":type(error).__name__,"message":str(error)})
            if binary is not None:
                try:binary.flush();os.fsync(binary.fileno());binary.close()
                except BaseException as error:
                    ledger.io_failures.append({"phase":"binary_close","type":type(error).__name__,"message":str(error)})
        if first_failure is None and ledger.io_failures:
            first_failure = ledger.io_failures[0]
        try:
            after,_=load_pins(bindings,ledger,"input_read_after")
            with ledger.phase("source_runtime_after"):
                source_after=source_gate(root,request["source_freeze_sha256"])[2]
                runtime_after={"python":identity(Path(sys.executable).resolve(),True)[0],
                    "numpy_entry":identity(Path(np.__file__).resolve(),True)[0],
                    "fractions":identity(Path(fractions.__file__).resolve(),True)[0]}
                need(before==after and source_before==source_after and runtime_before==runtime_after
                     and fixed_file(args.request)[0]==request_id, "source_input_runtime_request_unchanged")
                need(not any(cache.iterdir()) and "torch" not in sys.modules,"empty_cache_no_torch")
            need(publication_gate(request,freeze,freeze_id,ledger)==pub_before,"publication_unchanged")
            deadline()
        except BaseException as error:
            errors.append({"phase":"final_identity","type":type(error).__name__,"message":str(error),
                           "traceback":traceback.format_exc()})
            if first_failure is None:
                first_failure = errors[-1]
    passed=not errors and not issues and not ledger.io_failures
    with ledger.phase("final_write_and_manifest"):
        dump("ORIGINAL_BAD_NODE_COMPARISON.json",originals)
        dump("INPUT_IDENTITIES.json",{"before":before,"after":after,"source_before":source_before,
             "source_after":source_after,"runtime_before":runtime_before,"runtime_after":runtime_after})
        if not passed:
            dump("FIRST_FAILURE.json",{"first_failure":first_failure or ledger.io_failures[0],
                 "all_errors":errors,"all_kernel_issues":issues,"io_failures":ledger.io_failures})
        dump("RESULT.json",{"schema":"hepta.mnist.positive-saved-comparison.result.v1","passed":passed,
             "plan":PLAN,"named_kernel_checks":CHECK_NAMES,"summary":summaries,"kernel_issue_rows":len(issues),
             "original_bad_nodes":len(originals),"errors":errors,"io_failures":ledger.io_failures,
             "cost_before_result_seal":ledger.snapshot(),"max_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             "scope":"New P* and q+ local laws only. Original masks, scores and c unchanged; no leaf/path score."})
        members={p.name:identity(p)[0] for p in sorted(output.iterdir()) if p.is_file()}
        dump("MANIFEST.json",{"complete":passed,"excludes":["MANIFEST.json"],"files":members})
    deadline()
    terminal={"passed":passed,"kernel_rows":ledger.counts.get("kernel_rows_written",0),
              "kernel_checks":ledger.counts.get("kernel_checks",0),"original_bad_nodes":len(originals),
              "cost_through_result_manifest":ledger.snapshot(),
              "cost_scope_excludes":"This stdout write and process teardown; actual H exit/streams remain external."}
    print(json.dumps(terminal,sort_keys=True,separators=(",",":")))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
