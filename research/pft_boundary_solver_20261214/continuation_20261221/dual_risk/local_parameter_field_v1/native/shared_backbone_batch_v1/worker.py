"""One model load, fixed warmed batch-size rotation, full-vocabulary comparison."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import numpy as np
from common import (array_record, atomic_json, check_files, clock, compare_logits,
                    elapsed, identity, save_array)


def main():
    parser = argparse.ArgumentParser()
    for name in ("study-dir", "model-path", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--absolute-deadline", type=float, required=True)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    args = parser.parse_args()
    own, out = Path(__file__).resolve().parent, args.output
    start = clock()
    report = {"schema":"pft.shared-backbone-batch.worker.v1","completed":False,
        "all_numerical_gates_passed":False,"all_checks_passed":False,
        "frozen_commit":args.frozen_commit,"model_loads":0,"automatic_retries":0,
        "new_unseen_inputs":0,"fitting_calls":0,"sys_setprofile_used":False,
        "model_hooks_installed":0,"warmup":[],"groups":[]}
    runtime = snapshot = partial = None
    counters = {k:0 for k in ("backbone_started","backbone_completed","head_started",
                              "head_completed","prefixes_started","prefixes_completed","tokens_started","tokens_completed")}
    report["model_counts"] = counters

    def deadline():
        if time.monotonic() >= args.absolute_deadline:
            raise TimeoutError("fixed whole-worker soft deadline reached")

    def bounded_output():
        size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
        if size > protocol["limits"]["output_bytes"]:
            raise RuntimeError("fixed output byte budget exceeded")
        return size

    def forward_batch(values):
        deadline()
        prep_start = clock()
        ids = runtime.torch.from_numpy(values.copy())
        prep = elapsed(prep_start)
        model_start = clock()
        counters["backbone_started"] += 1
        counters["prefixes_started"] += len(values)
        counters["tokens_started"] += int(values.size)
        with runtime.torch.inference_mode():
            hidden = runtime.model.gpt_neox(input_ids=ids,
                attention_mask=runtime.torch.ones_like(ids), use_cache=False,
                return_dict=True).last_hidden_state[:, -1, :]
            counters["backbone_completed"] += 1
            counters["head_started"] += 1
            logits = runtime.model.embed_out(hidden)
            counters["head_completed"] += 1
        counters["prefixes_completed"] += len(values)
        counters["tokens_completed"] += int(values.size)
        model = elapsed(model_start)
        if (hidden.dtype!=runtime.torch.float32 or logits.dtype!=runtime.torch.float32
                or tuple(hidden.shape)!=(len(values),128)
                or tuple(logits.shape)!=(len(values),50304)
                or hidden.device.type!="cpu" or logits.device.type!="cpu"):
            raise FloatingPointError("direct forward output shape/dtype/device differs")
        return hidden, logits, prep, model

    def group(values, batch_size):
        nonlocal partial
        allocation_start = clock()
        hidden_out = np.full((len(values),128),np.nan,dtype=np.float32)
        logits_out = np.full((len(values),50304),np.nan,dtype=np.float32)
        allocation = elapsed(allocation_start)
        partial = {"hidden":hidden_out,"logits":logits_out,"completed_rows":0}
        batches = []
        loop_start = clock()
        for first in range(0,len(values),batch_size):
            last = min(first+batch_size,len(values))
            hidden,logits,prep,model = forward_batch(values[first:last])
            copy_start = clock()
            hidden_out[first:last] = hidden.numpy()
            logits_out[first:last] = logits.numpy()
            copied = elapsed(copy_start)
            partial["completed_rows"] = last
            batches.append({"first_row":first,"stop_row":last,
                "input_preparation":prep,"model":model,"output_copy":copied})
            del hidden,logits
            deadline()
        loop = elapsed(loop_start)
        return hidden_out,logits_out,{"allocation":allocation,"in_memory_loop":loop,
            "batch_calls":len(batches),"batches":batches,
            "model_wall_ns":sum(x["model"]["wall_ns"] for x in batches),
            "model_cpu_ns":sum(x["model"]["cpu_ns"] for x in batches),
            "copy_wall_ns":sum(x["output_copy"]["wall_ns"] for x in batches),
            "copy_cpu_ns":sum(x["output_copy"]["cpu_ns"] for x in batches),
            "preparation_wall_ns":sum(x["input_preparation"]["wall_ns"] for x in batches),
            "preparation_cpu_ns":sum(x["input_preparation"]["cpu_ns"] for x in batches)}

    try:
        if identity(own/"SOURCE_MANIFEST.json")["sha256"] != args.expected_source_manifest_sha256:
            raise ValueError("published source manifest differs")
        source = json.loads((own/"SOURCE_MANIFEST.json").read_text())["files"]
        if any(identity(own/n)!=x for n,x in source.items()):
            raise ValueError("source bytes differ")
        protocol = json.loads((own/"PROTOCOL.json").read_text())
        report["source_manifest"] = identity(own/"SOURCE_MANIFEST.json")
        report["source_files"] = source
        report["protocol"] = protocol
        verify_start = clock()
        report["dependencies"] = check_files(args.study_dir,protocol["source_dependencies"])
        input_path = args.study_dir/protocol["input_file"]
        if identity(input_path)["sha256"] != protocol["input_sha256"]:
            raise ValueError("fixed exposed input archive differs")
        with np.load(input_path,allow_pickle=False) as archive:
            for key, expected in protocol["input_arrays"].items():
                observed = array_record(archive[key])
                if (observed["shape"]!=expected["shape"] or observed["dtype"]!=expected["dtype"]
                        or observed["sha256"]!=expected["raw_sha256"]):
                    raise ValueError("fixed input array differs: "+key)
            contexts,labels = archive["contexts"].copy(),archive["labels"].copy()
        if contexts.shape!=(64,128) or contexts.dtype!=np.int64 or np.any(contexts<0) or np.any(contexts>=50304):
            raise ValueError("all original 64 bounded prefixes required")
        report["input"] = identity(input_path)
        profile = json.loads((args.study_dir/"fresh64/RUNTIME_PROFILE.json").read_text())
        report["environment"] = {"python":platform.python_version(),
            "packages":{n:importlib.metadata.version(n) for n in protocol["packages"]},
            "thread_environment":{n:os.environ.get(n) for n in protocol["thread_environment"]}}
        if (report["environment"]["python"]!=protocol["python"]
                or report["environment"]["packages"]!=protocol["packages"]
                or report["environment"]["thread_environment"]!=protocol["thread_environment"]):
            raise ValueError("pinned execution environment differs")
        report["model_files"] = check_files(args.model_path,profile["model_files"])
        report["verification_timing"] = elapsed(verify_start)
        sys.path.insert(0,str(args.study_dir/"fresh64"))
        import runtime as frozen_runtime
        import evidence
        if (Path(frozen_runtime.__file__).resolve()!=(args.study_dir/"fresh64/runtime.py").resolve()
                or Path(evidence.__file__).resolve()!=(args.study_dir/"fresh64/evidence.py").resolve()):
            raise ValueError("frozen loader import path differs")
        deadline()
        load_start = clock()
        report["model_loads"] = 1
        runtime,snapshot,head = frozen_runtime.load_model(args.model_path,profile,args.absolute_deadline)
        report["load_timing"] = elapsed(load_start)
        report["parent_before"] = runtime.state_digest()
        del head
        report["torch_execution"] = {"threads":runtime.torch.get_num_threads(),
            "interop_threads":runtime.torch.get_num_interop_threads(),
            "deterministic":runtime.torch.are_deterministic_algorithms_enabled(),
            "attention":runtime.model.config._attn_implementation,
            "dtype":str(runtime.model.embed_out.weight.dtype),
            "device":str(runtime.model.embed_out.weight.device)}
        if report["torch_execution"]!={"threads":2,"interop_threads":1,"deterministic":True,
                "attention":"eager","dtype":"torch.float32","device":"cpu"}:
            raise ValueError("exact CPU/eager/F32 execution contract differs")
        warm_start = time.monotonic()
        for batch_size in protocol["warmup"]["order"]:
            hidden,logits,timing = group(contexts[:batch_size],batch_size)
            if not np.isfinite(hidden).all() or not np.isfinite(logits).all():
                raise FloatingPointError("warm-up non-finite output")
            report["warmup"].append({"batch_size":batch_size,"prefixes":batch_size,
                "timing":timing,"hidden":array_record(hidden),"logits":array_record(logits)})
            partial = None
            del hidden,logits
            if time.monotonic()-warm_start>protocol["warmup"]["max_seconds"]:
                raise TimeoutError("fixed one-batch-per-size warm-up budget exceeded")
        report["warmup_wall_seconds"] = time.monotonic()-warm_start
        reference = None
        for round_index,order in enumerate(protocol["round_orders"]):
            for position,batch_size in enumerate(order):
                deadline()
                name=f"round{round_index}_B{batch_size}"
                record={"round":round_index,"position":position,"batch_size":batch_size,
                        "completed":False,"prefixes":64,"input_tokens":8192}
                report["groups"].append(record)
                atomic_json(out/"PROGRESS.json",report)
                hidden,logits,timing=group(contexts,batch_size)
                if reference is None:
                    if (round_index,batch_size)!=(0,1):
                        raise RuntimeError("first measured group must supply B1 reference")
                    reference=logits
                    report["reference_group"]=name
                    report["reference_logits"]=array_record(reference)
                persist_start=clock()
                arrays={"hidden":save_array(out/(name+"_hidden.npy"),hidden),
                        "logits":save_array(out/(name+"_logits.npy"),logits)}
                persistence=elapsed(persist_start)
                validation_start=clock()
                comparison=compare_logits(reference,logits,labels,protocol["gates"])
                if hidden.dtype!=np.float32 or not np.isfinite(hidden).all():
                    raise FloatingPointError("invalid last-token hidden output")
                validation=elapsed(validation_start)
                row_comparison=comparison.pop("rows")
                atomic_json(out/(name+"_VALIDATION_ROWS.json"),row_comparison)
                atomic_json(out/(name+"_BATCH_TIMINGS.json"),timing["batches"])
                timing.pop("batches")
                record.update(completed=True,timing=timing,persistence=persistence,
                    validation_timing=validation,numerical_validation=comparison,arrays=arrays,
                    validation_rows=identity(out/(name+"_VALIDATION_ROWS.json")),
                    batch_timings=identity(out/(name+"_BATCH_TIMINGS.json")))
                record["model_prefixes_per_second"]=64/(timing["model_wall_ns"]/1e9)
                record["loop_prefixes_per_second"]=64/(timing["in_memory_loop"]["wall_ns"]/1e9)
                partial=None
                del hidden,logits
                report["retained_output_bytes_so_far"]=bounded_output()
                atomic_json(out/"PROGRESS.json",report)
        summary={}
        for batch_size in protocol["batch_sizes"]:
            groups=[g for g in report["groups"] if g["batch_size"]==batch_size]
            if len(groups)!=3:
                raise ValueError("exactly three retained rounds per batch size required")
            summary[str(batch_size)]={}
            for key in ("model_wall_ns","model_cpu_ns","copy_wall_ns","copy_cpu_ns"):
                values=[g["timing"][key] for g in groups]
                summary[str(batch_size)][key]={"rounds":values,"median":sorted(values)[1],
                                              "minimum":min(values),"maximum":max(values)}
            values=[g["timing"]["in_memory_loop"]["wall_ns"] for g in groups]
            summary[str(batch_size)]["loop_wall_ns"]={"rounds":values,"median":sorted(values)[1],
                                                     "minimum":min(values),"maximum":max(values)}
        for batch_size in protocol["batch_sizes"]:
            row=summary[str(batch_size)]
            row["model_throughput_ratio_to_B1"]=summary["1"]["model_wall_ns"]["median"]/row["model_wall_ns"]["median"]
            row["loop_throughput_ratio_to_B1"]=summary["1"]["loop_wall_ns"]["median"]/row["loop_wall_ns"]["median"]
        report["summary"]=summary
        report["all_numerical_gates_passed"]=all(g["numerical_validation"]["all_passed"] for g in report["groups"])
        report["expected_count_checks"]={
            "groups":len(report["groups"])==9,
            "warm_calls":sum(w["timing"]["batch_calls"] for w in report["warmup"])==3,
            "measured_calls":sum(g["timing"]["batch_calls"] for g in report["groups"])==222,
            "backbone":counters["backbone_started"]==counters["backbone_completed"]==225,
            "head":counters["head_started"]==counters["head_completed"]==225,
            "prefixes":counters["prefixes_started"]==counters["prefixes_completed"]==617,
            "tokens":counters["tokens_started"]==counters["tokens_completed"]==78976}
        deadline()
        report["completed"]=True
    except BaseException as error:
        raw=traceback.format_exc()
        (out/"WORKER_FAILURE.private.txt").write_text(raw)
        for old,new in ((str(args.study_dir),"<study>"),(str(args.model_path),"<model>"),
                        (str(out),"<output>"),(str(own),"<source>")):
            raw=raw.replace(old,new)
        (out/"WORKER_FAILURE.txt").write_text(raw)
        report["failure"]={"type":type(error).__name__,"message":raw.splitlines()[-1]}
    finally:
        if partial is not None:
            try:
                report["partial"]={"completed_rows":partial["completed_rows"],
                    "hidden":save_array(out/"PARTIAL_hidden.npy",partial["hidden"]),
                    "logits":save_array(out/"PARTIAL_logits.npy",partial["logits"])}
            except Exception as error:
                report["partial_save_failure"]=type(error).__name__+": "+str(error)
        if runtime is not None:
            try:
                validation_start=clock()
                report["parent_before_restore"]=runtime.state_digest()
                frozen_runtime.restore_all(runtime,snapshot,profile["parent_state_sha256"])
                report["parent_after_restore"]=runtime.state_digest()
                report["parent_preserved"]=(report["parent_before"]==
                    report["parent_before_restore"]==report["parent_after_restore"])
                report["state_verification_and_restoration"]=elapsed(validation_start)
            except Exception as error:
                report["parent_preserved"]=False
                report["restoration_failure"]=type(error).__name__+": "+str(error)
        try:
            report["post_source_files"]={n:identity(own/n) for n in source}
            report["source_unchanged"]=report["post_source_files"]==source
            report["post_dependencies"]=check_files(args.study_dir,protocol["source_dependencies"])
            report["input_unchanged"]=identity(input_path)==report["input"]
            report["post_model_files"]=check_files(args.model_path,profile["model_files"])
            report["retained_output_bytes"]=bounded_output()
        except Exception as error:
            report["post_verification_failure"]=type(error).__name__+": "+str(error)
        report["all_checks_passed"]=bool(report["completed"] and report["all_numerical_gates_passed"]
            and all(report.get("expected_count_checks",{}).values()) and report.get("parent_preserved")
            and report.get("source_unchanged") and report.get("input_unchanged")
            and "post_verification_failure" not in report)
        report["worker_timing"]=elapsed(start)
        report["maximum_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        atomic_json(out/"WORKER_RESULTS.json",report)
    print(json.dumps({k:report.get(k) for k in ("completed","all_checks_passed",
        "all_numerical_gates_passed","model_loads","model_counts","worker_timing","maximum_rss_kib")}))
    return 0 if report["all_checks_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
