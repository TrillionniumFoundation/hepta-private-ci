#!/usr/bin/env python3
"""Fixed 240-row, three-arm arithmetic observation. No fit, encoder or owner loop."""
import sys
import time
START = time.monotonic()
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import stat
import warnings

ROOT = Path("/home/qian-qi/.cache/ndu-hia-actor-three-arm-240-282018-v2")
SOURCE = ROOT/"source_v1"
ARMS = ("original_reader", "python_fused", "hia_fused")
ORDERS = (ARMS, ("python_fused", "hia_fused", "original_reader"),
          ("hia_fused", "original_reader", "python_fused"))


def require(ok, rule):
    if not ok:
        raise ValueError(rule)


def bootstrap_read(path, cap):
    require(path.resolve(strict=True) == path and time.monotonic()-START < 30,
            "canonical bounded bootstrap")
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    try:
        first, chunks, size = os.fstat(fd), [], 0
        require(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size <= cap,
                "ordinary bounded bootstrap source")
        while True:
            part = os.read(fd, min(65536, cap-size+1))
            size += len(part)
            require(size <= cap, "whole bootstrap bytes")
            if not part:
                break
            chunks.append(part)
        after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
        fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        require(all(getattr(first,k) == getattr(after,k) == getattr(named,k) for k in fields),
                "bootstrap named/held metadata identity")
        return b"".join(chunks)
    finally:
        os.close(fd)


def stamp():
    return (time.perf_counter_ns(), time.process_time_ns())


def elapsed(first):
    wall, cpu = stamp()
    require(wall >= first[0] and cpu >= first[1], "nondecreasing actual clocks")
    return {"wall_ns":wall-first[0], "process_cpu_ns":cpu-first[1]}


def read_inputs(io, budget, binding):
    rows = {**{"data/"+n:v for n,v in binding["inputs"].items()},
            **{"parent/"+n:v for n,v in binding["parents"].items()},
            "runtime/python":binding["python"]}
    data, observed = {}, {}
    for name, value in sorted(rows.items()):
        raw, observed[name] = budget.read(Path(value["path"]), value["pin"]["bytes"])
        io.need(observed[name]["pin"] == value["pin"], "whole exact input "+name)
        data[name] = raw
    io.need(len(data) == 22, "fixed complete data/parent/runtime input closure")
    return data, observed


def admit(io, binding, raw, numeric, canonical):
    parents = {n:io.decode(raw["parent/"+n]) for n in binding["parents"]
               if n not in ("elf", "parameters")}
    for phase in ("emit", "native", "reference"):
        r = parents["hia_"+phase+"_RESULT.json"]
        mf = parents["hia_"+phase+"_OUTPUT_MANIFEST.json"]
        files = {x["name"]:x for x in mf["files"]}
        io.need(r["complete"] and r["first_error"] is None and r["phase"] == phase
                and len(files) == len(mf["files"]) and all(x["complete"] for x in files.values())
                and {k:files["RESULT.json"][k] for k in ("bytes","sha256")} ==
                binding["parents"]["hia_"+phase+"_RESULT.json"]["pin"], "accepted original HIA "+phase)
        if phase == "emit":
            io.need({k:files["ACTOR.so"][k] for k in ("bytes","sha256")} == binding["elf"],
                    "same original emitted ELF member")
    io.need(parents["hia_native_RESULT.json"]["target_calls"] == 240
            and parents["hia_native_RESULT.json"]["native_return_code"] == 0
            and parents["hia_reference_RESULT.json"]["comparison"]["matched_rows"] == 240
            and parents["hia_reference_RESULT.json"]["comparison"]["complete"]
            and parents["hia_reference_RESULT.json"]["original_reader_calls"] == 1920,
            "same finite native and actual Reader qualification")
    owner = parents["owner_v2_RESULT.json"]
    owner_mf = parents["owner_v2_OUTPUT_MANIFEST.json"]
    io.need(owner["complete"] and owner["first_error"] is None and owner["late_errors"] == []
            and owner_mf["complete_before_final_H"] is True
            and owner["actual_native_calls"] == 112 and owner["actual_task_head_calls"] == 128
            and owner["phases"]["actual_NDU"] == "complete"
            and owner_mf["members"]["RESULT.json"] ==
            binding["parents"]["owner_v2_RESULT.json"]["pin"], "complete preceding real owner")
    names, sides = ("emit","left","right","abstain"), ("left","right")
    head_raws = [[raw["data/CRITIC_"+a+"_"+s+"_HEAD.json"] for s in sides] for a in names]
    head_pins = [[binding["heads"][2*a+s]["pin"] for s in range(2)] for a in range(4)]
    registered = numeric.register_parameters(raw["data/CRITIC_Q24.json"], binding["model"],
                                            head_raws, head_pins, binding["identity"])
    io.need(registered["parameter_bytes"] == raw["parent/parameters"] and
            numeric.whole_pin(raw["parent/elf"]) == binding["elf"], "same parameters and ELF")
    public = numeric.register_public240(raw["data/PUBLIC_240.json"],
                                       binding["inputs"]["PUBLIC_240.json"]["pin"], canonical)
    readout = io.decode(raw["data/READOUT_240.json"])
    io.need(readout["complete"] and readout["matches"] == 240 and readout["mismatches"] == 0
            and len(readout["rows"]) == 240, "retained actual readout")
    for row, ref in zip(public["rows"], readout["rows"]):
        io.need(row["index"] == ref["index"] and
                row["public_key_sha256"] == ref["public_key_sha256"] and
                row["expected_scores_q32"] == ref["scores_q32"] and
                row["expected_projection_q24"] == ref["projection_q24"] and
                row["target"] == ref["selected"], "public input and exact actual expectation join")
    return registered, public


def one_pass(io, b, kernels, numeric, native, model, views, rows, ordinal, arm, warmup, round_no):
    name = "PASS_%02d_%s.json" % (ordinal, arm)
    record = {"schema":"hepta.hia.actor-three-arm-pass.v1", "ordinal":ordinal, "arm":arm,
              "warmup":warmup, "round":round_no, "complete":False, "rows":[],
              "attempts":0, "returns":0, "work":{}, "first_error":None}
    start = stamp()
    if arm == "hia_fused":
        native.reset_outputs()
    record["pass_preparation"] = elapsed(start)
    start = stamp()
    b.native_event({"kind":"pass_attempt","ordinal":ordinal,"arm":arm,"warmup":warmup,
                    "round":round_no,"planned_rows":240,
                    "native_completed_before":native.returns,
                    "unreported_inflight_native_upper":240 if arm == "hia_fused" else 0})
    record["attempt_journal"] = elapsed(start)
    outputs, statuses, failure = [], [], None
    start = stamp()
    try:
        for index, (feature, control, legal) in enumerate(views):
            b.tick()
            record["attempts"] += 1
            if arm == "hia_fused":
                statuses.append(native.call(index))
                record["returns"] += 1
                io.need(statuses[-1] == 0, "native nonzero status stops this pass")
            else:
                fn = kernels.original_reader if arm == "original_reader" else kernels.python_fused
                outputs.append(fn(model, feature, control, legal, record["work"]))
                record["returns"] += 1
    except BaseException as exc:
        failure = exc
        record["first_error"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
    finally:
        record["compute"] = elapsed(start)
        record["native_completed_after_compute"] = native.returns
        record["raw_status_words"] = list(map(str, statuses))
        record["partial_python_return_values"] = outputs if failure is not None else None
        record["partial_native_output_prefix"] = (native.capture_prefix(statuses)
            if failure is not None and arm == "hia_fused" else None)
    start = stamp()
    try:
        if failure is not None:
            raise failure
        io.need(record["attempts"] == record["returns"] == 240, "complete ordered pass")
        if arm == "hia_fused":
            native.read_pass(statuses, record["rows"])
        else:
            record["rows"] = [{"index":i,"projection_q24":p,"scores_q32":s,"selected":a}
                              for i,(p,s,a) in enumerate(outputs)]
        for actual, expected in zip(record["rows"], rows):
            index = expected["index"]
            io.need(actual["index"] == index and actual["scores_q32"] == expected["expected_scores_q32"]
                    and actual["selected"] == expected["target"]
                    and actual["selected"] == numeric.selector(actual["scores_q32"], expected["legal"]),
                    "all scores and exact mask selector match retained actual")
            if arm != "hia_fused":
                io.need(actual["projection_q24"] == expected["expected_projection_q24"],
                        "all eight actual projected values match retained actual")
            actual.update(public_key_sha256=expected["public_key_sha256"], matched=True)
        if arm == "original_reader":
            expected_work = {"head_attempts":1920,"head_returns":1920,
                "projection_multiplies":2949120,"attention_pairs":1920,
                "control_multiplies":30720,"control_returns":960,"critic_value_clips":0}
        elif arm == "python_fused":
            expected_work = {"side_products":737280,"side_RNE":1920,"control_products":30720,
                             "control_RNE":960,"clips":0,"rows":240}
        else:
            expected_work = {}
        io.need(record["work"] == expected_work, "fixed complete per-pass arithmetic counters")
        record.update(complete=True,matched_rows=240,
                      compute_includes_python_loop_dispatch_and_counter_overhead=True,
                      compute_excludes_input_packing_native_decode_posthoc_validation_and_persistence=True)
    except BaseException as exc:
        failure = exc
        record["first_error"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
    record["decode_and_validate"] = elapsed(start)
    start = stamp()
    output_pin = b.save(name, record)
    b.native_event({"kind":"pass_return" if failure is None else "pass_failure",
                    "ordinal":ordinal,"arm":arm,"complete":record["complete"],
                    "attempts":record["attempts"],"returns":record["returns"],
                    "native_completed_after":native.returns,"output":output_pin})
    persistence = elapsed(start)
    if failure is not None:
        raise failure
    return {k:record[k] for k in ("ordinal","arm","warmup","round","compute",
                                 "pass_preparation","attempt_journal","decode_and_validate",
                                 "attempts","returns","work")} | {
            "persistence_and_return_journal":persistence,"output":output_pin}


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    resource.setrlimit(resource.RLIMIT_CPU, (100,110))
    resource.setrlimit(resource.RLIMIT_AS, (1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,64))
    os.umask(0o077)
    require(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
            and len(sys.argv) == 2, "isolated exact frozen entry")
    freeze_raw = bootstrap_read(SOURCE/"SOURCE_FREEZE.json", 65536)
    require(hashlib.sha256(freeze_raw).hexdigest() == sys.argv[1], "whole frozen source identity")
    freeze = json.loads(freeze_raw)
    require(freeze["root"] == str(ROOT) and freeze["schema"] == "hepta.hia.actor-three-arm-freeze.v1",
            "fresh fixed benchmark source")
    for name, expected in freeze["files"].items():
        raw = bootstrap_read(SOURCE/name, 1<<20)
        require(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"],
                "all source bytes before any local import")
    sys.path.insert(0, str(SOURCE))
    import benchmark_io as io
    import benchmark_kernels as kernels
    import actor_numeric_interface as numeric
    import task_cpu600_runtime as runtime
    from english_pair_math import canonical
    b = io.Budget(START)
    native, before_inputs, raw_inputs, runtime_before = None, {}, {}, {}
    result = {"schema":"hepta.hia.actor-three-arm-result.v1","complete":False,"first_error":None,
              "late_errors":[],"passes":[],"timings":{},"source_before":{},"source_after":{},
              "input_before":{},"input_after":{},"runtime_before":{},"runtime_after":{},
              "new_encoder_forwards":0,"fits":0,"owner_calls":0,"flows":0,"re_emissions":0,
              "old_181_proof_applies":False,"universal_backend_refinement_proved":False,
              "physical_fee_clock_or_whole_model_speed_claimed":False}
    try:
        io.need(not (ROOT/"run_v1").exists() and not (ROOT/"run_v1").is_symlink(), "fresh output root")
        b.make_root(ROOT/"run_v1")
        binding = io.decode(bootstrap_read(SOURCE/"BENCHMARK_BINDING.json",65536))
        io.need(binding["schema"] == "hepta.hia.actor-three-arm-binding.v1"
                and binding["root"] == str(ROOT) and binding["plan"]["passes"] == 12
                and binding["plan"]["fixed_rows"] == 240 and
                binding["plan"]["warmup_order"] == list(ARMS)
                and binding["plan"]["measured_orders"] == [list(x) for x in ORDERS],
                "frozen fixed schedule")
        selectors = {k:os.environ.get(k) for k in binding["selectors"]}
        io.need(len(selectors) == 43 and selectors == binding["selectors"]
                and all(v is None for v in selectors.values()), "all actual selectors unchanged/unset")
        result["selectors_before"] = selectors
        source_before = io.pinned_files(b, SOURCE, freeze)
        b.save("SOURCE_BEFORE.json", source_before)
        result["source_before"] = source_before
        start = stamp()
        raw_inputs, before_inputs = read_inputs(io,b,binding)
        result["timings"]["input_whole_read"] = elapsed(start)
        b.save("INPUT_BEFORE.json", before_inputs)
        result["input_before"] = before_inputs
        start = stamp()
        registered, public = admit(io,binding,raw_inputs,numeric,canonical)
        views = [([r["x_q24"][:384],r["x_q24"][384:768]],r["x_q24"][768:],r["legal"])
                 for r in public["rows"]]
        result["timings"]["registration_and_public_pack"] = elapsed(start)
        b.save("REGISTRATION.json", {"parameters":registered["registration"],
                                    "public":public["registration"]})
        native = kernels.NativeBatch(b,SOURCE,source_before,registered["parameter_bytes"],
                                     binding["parameters"],binding["elf"])
        start = stamp()
        native.load()
        result["timings"]["ELF_inspect_and_load"] = elapsed(start)
        start = stamp()
        result["native_allocations"] = native.prepare(public["packed_rows"])
        result["timings"]["native_buffer_preparation"] = elapsed(start)
        result["clocks"] = {n:vars(time.get_clock_info(n)) for n in ("perf_counter","process_time")}
        start = stamp()
        runtime.snapshot(b,SOURCE,Path(__file__),runtime_before)
        result["timings"]["runtime_before"] = elapsed(start)
        b.save("RUNTIME_BEFORE.json",runtime_before)
        result["runtime_before"] = runtime_before
        schedule = [(True,-1,a) for a in ARMS]+[(False,r,a) for r,order in enumerate(ORDERS) for a in order]
        for ordinal,(warmup,round_no,arm) in enumerate(schedule):
            result["passes"].append(one_pass(io,b,kernels,numeric,native,registered["model"],views,
                                             public["rows"],ordinal,arm,warmup,round_no))
        result["native"] = native.finish()
        runtime_after = {}
        start = stamp()
        runtime.snapshot(b,SOURCE,Path(__file__),runtime_after)
        runtime.same(runtime_before,runtime_after)
        result["timings"]["runtime_after"] = elapsed(start)
        b.save("RUNTIME_AFTER.json",runtime_after)
        result["runtime_after"] = runtime_after
        start = stamp()
        _,after_inputs = read_inputs(io,b,binding)
        io.need(after_inputs == before_inputs, "all original full inputs unchanged")
        result["timings"]["input_after_whole_read"] = elapsed(start)
        b.save("INPUT_AFTER.json",after_inputs)
        result["input_after"] = after_inputs
        after_source = io.pinned_files(b,SOURCE,freeze)
        freeze_after, _ = b.read(SOURCE/"SOURCE_FREEZE.json",65536)
        io.need(after_source == source_before and freeze_after == freeze_raw,
                "all source and freeze unchanged")
        b.save("SOURCE_AFTER.json",after_source)
        result["source_after"] = after_source
        selectors_after = {k:os.environ.get(k) for k in binding["selectors"]}
        io.need(selectors_after == selectors, "actual selector identity after")
        result["selectors_after"] = selectors_after
        io.need(len(result["passes"]) == 12 and native.returns == 960, "all scheduled work complete")
        result["actual_counts"] = {"rows_per_arm_including_warmup":960,"rows_all_arms":2880,
            "original_critic_HEAD_calls":7680,"original_reader_projection_products":11796480,
            "python_fused_side_products":2949120,"python_fused_control_products":122880,
            "native_calls":960,"native_loads":1,"original_reader_control_products":122880,
            "native_source_implied_control_products":122880,"native_machine_instructions_measured":False,
            "actual_task_HEAD_calls":0,"actual_stateful_owner_selectors":0,
            "source_implied_python_mask_selector_evaluations":5040}
        result["paired_compute_ratios"] = [
            {"round":r,"clock":clock,"numerator_arm":a,"denominator_arm":c,
             "numerator_ns":next(x["compute"][clock] for x in result["passes"] if not x["warmup"] and x["round"]==r and x["arm"]==a),
             "denominator_ns":next(x["compute"][clock] for x in result["passes"] if not x["warmup"] and x["round"]==r and x["arm"]==c)}
            for r in range(3) for clock in ("wall_ns","process_cpu_ns")
            for a,c in (("original_reader","python_fused"),("python_fused","hia_fused"))]
        for ratio in result["paired_compute_ratios"]:
            ratio["defined"] = ratio["denominator_ns"] > 0
        result["interpretation"] = "Descriptive fixed-batch API timings only; Reader retains its validation/counting, Python retains exact-integer overhead, HIA includes ctypes dispatch. Rotation is not a significance or cross-host guarantee; preparation/decode/log remain real costs."
        b.native_event({"kind":"complete","passes":12,"native_calls":960,"rows_all_arms":2880})
        result["complete"] = True
    except BaseException as exc:
        result["first_error"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
        try:
            b.native_event({"kind":"failure","error":result["first_error"],
                            "completed_passes":len(result["passes"]),
                            "native_attempts":None if native is None else native.attempts,
                            "native_returns":None if native is None else native.returns})
        except BaseException as late:
            result["late_errors"].append({"stage":"failure_journal","type":type(late).__name__,"message":str(late)[:1000]})
    finally:
        b.final = True
        for stage,fn in (("native_fd",lambda:None if native is None else native.close()),
                         ("journal",b.close_native_journal)):
            try:
                fn()
            except BaseException as exc:
                result["late_errors"].append({"stage":stage,"type":type(exc).__name__,"message":str(exc)[:1000]})
        result["complete"] = result["complete"] and result["first_error"] is None and not result["late_errors"]
        result["io_before_result"] = dict(b.work)
        result["journal"] = dict(b.native_journal)
        result["elapsed_seconds_before_result"] = time.monotonic()-START
        try:
            b.save("RESULT.json",result)
            b.save("OUTPUT_MANIFEST.json",{"schema":"hepta.hia.actor-three-arm-manifest.v1",
                "complete_before_final_H":result["complete"],"actual_H":"must be joined externally",
                "members":{n:v["pin"] for n,v in b.created.items() if v["complete"]},
                "partial_output_members":{n:v for n,v in b.created.items() if not v["complete"]},
                "manifest_excludes_itself":True})
            for directory in (ROOT/"run_v1",ROOT):
                fd = b.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
                try:
                    b.sync(fd)
                finally:
                    b.close(fd)
        except BaseException as exc:
            result["complete"] = False
            result["late_errors"].append({"stage":"final_outputs","type":type(exc).__name__,"message":str(exc)[:1000]})
    print(io.raw_json({"complete":result["complete"],"first_error":result["first_error"],
          "late_errors":result["late_errors"],"completed_passes":len(result["passes"]),
          "output_members":len(b.created),"output_directory":str(ROOT/"run_v1")}).decode("ascii"),flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
