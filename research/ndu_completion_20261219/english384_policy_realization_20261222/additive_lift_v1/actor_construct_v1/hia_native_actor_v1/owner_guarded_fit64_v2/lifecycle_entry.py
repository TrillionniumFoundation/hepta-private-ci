#!/usr/bin/env python3
"""Same accepted HIA ELF inside the original FIT64 owner; no new model or fit."""
import sys
import time
START = time.monotonic()
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import warnings
import zlib
from fractions import Fraction

ROOT = Path("/home/qian-qi/.cache/ndu-hia-guarded-owner-fit64-282018-v2")
SOURCE = ROOT / "source_v1"

def require(ok, rule):
    if not ok:
        raise ValueError(rule)

def bootstrap_read(path, cap):
    require(time.monotonic()-START < 60 and path.resolve(strict=True) == path,
            "bounded canonical bootstrap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bootstrap file cap")
        parts, size = [], 0
        while True:
            raw = os.read(fd, min(65536, cap-size+1))
            size += len(raw)
            require(size <= cap, "bootstrap full byte cap")
            if not raw: break
            parts.append(raw)
        after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
        fields = ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
        require(all(getattr(before,f) == getattr(after,f) == getattr(named,f) for f in fields),
                "bootstrap stable descriptor and name")
        return b"".join(parts)
    finally:
        os.close(fd)

def admit_parents(io, binding, raw):
    p = {n:io.decode(b) for n,b in raw.items() if n not in ("elf","parameters")}
    for phase in ("prepare","native","reference","emit"):
        result = p["hia_"+phase+"_RESULT.json"]
        manifest = p["hia_"+phase+"_OUTPUT_MANIFEST.json"]
        io.need(result["complete"] is True and result["first_error"] is None and
                result["phase"] == phase, "accepted complete parent HIA "+phase)
        files = {f["name"]:f for f in manifest["files"]}
        io.need(len(files) == len(manifest["files"]) and
                all(f["complete"] for f in files.values()), "complete parent manifest entries")
        expected = binding["parents"]["hia_"+phase+"_RESULT.json"]["pin"]
        io.need({k:files["RESULT.json"][k] for k in ("bytes","sha256")} == expected,
                "parent result and actual output manifest join")
        if phase == "prepare":
            io.need(result["emission_calls"] == result["compile_calls"] == result["target_calls"] == 0 and
                {k:files["ACTOR_PARAMETERS.bin"][k] for k in ("bytes","sha256")} == binding["parameters"],
                "accepted data successor; no new emission")
        if phase == "emit":
            io.need({k:files["ACTOR.so"][k] for k in ("bytes","sha256")} == binding["elf"],
                    "same original emission artifact")
    io.need(p["hia_native_RESULT.json"]["target_calls"] == 240 and
            p["hia_native_RESULT.json"]["native_return_code"] == 0 and
            p["hia_reference_RESULT.json"]["comparison"]["complete"] is True and
            p["hia_reference_RESULT.json"]["comparison"]["matched_rows"] == 240 and
            p["hia_reference_RESULT.json"]["original_reader_calls"] == 1920,
            "original complete native240 and 8HEAD Reader qualification")
    owner = p["owner_RESULT.json"]
    io.need(owner["complete"] and owner["first_error"] is None and owner["late_errors"] == [] and
            owner["actor_queries"] == 112 and owner["actual_task_head_calls"] == 128 and
            owner["changed_selection_nodes"] == owner["changed_selection_world_visits"] == 0,
            "accepted guarded owner full lifecycle")
    mf = p["owner_OUTPUT_MANIFEST.json"]
    io.need(mf["complete_before_final_H"] is True and
            all(mf["members"][n] == binding["parents"]["owner_"+n]["pin"]
                for n in ("RESULT.json","LIFECYCLE.json","NDU_EVALUATION.json")),
            "original owner complete result/output joins")


def same_operations(io, current, parent):
    io.need(parent["complete"] and current["complete"] and
            set(current["nodes"]) == set(parent["nodes"]) and
            current["worlds"] == parent["worlds"] and current["roots"] == parent["roots"] and
            current["primitive_work"] == parent["primitive_work"],
            "same actual worlds, roots, owner primitives and reached-node set")
    common = ("id","kind","state","events","support","transitions","terminal_assessments",
              "service","side","duration","held_p","started_state","query_public_key_sha256",
              "scores_q32","selected","reference_target","matches_reference_target")
    checked = 0
    for gid,node in current["nodes"].items():
        old = parent["nodes"][gid]
        for key in common:
            io.need((key in node) == (key in old) and
                    io.raw_json(node.get(key)) == io.raw_json(old.get(key)),
                    "same operational node field "+gid+"/"+key)
            checked += 1
    for key in ("actor_queries","actual_task_head_calls","actual_paid_P_returns",
                "saved_encoder_returns","changed_selection_nodes","changed_selection_world_visits"):
        io.need(current[key] == parent[key], "same operational count "+key)
    return {"complete":True,"nodes":len(current["nodes"]),"field_equalities":checked,
            "same_full_world_paths_costs_outputs_risks":True,
            "same_owner_transition_selector_counts":True,
            "critic_projection_field_not_a_native_output":True,
            "actual_native_calls":112,"actual_task_HEAD_calls":128,
            "actual_critic_HEAD_calls":0,"logical_critic_HEAD_equivalents":896,
            "physical_timing_or_fee_equivalence_claimed":False}


def launch():
    require(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
            "isolated original stdlib profile")
    require(len(sys.argv) == 2 and Path(__file__).resolve() == SOURCE/"lifecycle_entry.py",
            "fixed one-shot entry and freeze")
    raw = bootstrap_read(SOURCE/"SOURCE_FREEZE.json",65536)
    require(hashlib.sha256(raw).hexdigest() == sys.argv[1], "Root pinned whole source freeze")
    freeze = json.loads(raw)
    require(freeze["schema"] == "hepta.hia-owner-lifecycle.fit64.source-freeze.v1" and
            freeze["root"] == str(ROOT), "fixed source namespace")
    for name, expected in freeze["files"].items():
        require(Path(name).name == name and name not in ("",".",".."), "flat frozen source")
        body = bootstrap_read(SOURCE/name,1<<20)
        require({"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()} == expected,
                "complete source pin "+name)
    require({p.name for p in SOURCE.iterdir()} == set(freeze["files"]) | {"SOURCE_FREEZE.json"},
            "exact source inventory")
    sys.path.insert(0,str(SOURCE))
    import lifecycle_io as io
    import lifecycle_core as core
    import lifecycle_values as values
    import task_cpu600_runtime as runtime
    import actor_numeric_interface as numeric
    from native_actor import NativeActor
    from task_cpu600_frames import IndexedArchive
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CPU,(100,110))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    budget = io.Budget(START)
    state = {"schema":"hepta.hia-owner-lifecycle.fit64.execution.v1","complete":False,
        "first_error":None,"late_errors":[],"phases":{},"new_encoder_forwards":0,
        "new_parameter_updates":0,"natural_multimodal_execution_claimed":False,
        "production_adoption":False,"Rust_Cell_adoption":False,
        "new_physical_cost_or_latency_admission":False,"re_emissions":0}
    lifecycle, evaluation, runtime_before, runtime_after = {},{},{},{}
    source_before, input_before, input_records = {},{},{}
    source_after, input_after, native, native_registration = {},{},None,{}
    binding, parents, actor_raw = {},{},{}
    original, model, exports, labels, retained = {},None,{},None,None
    created, status = False, 1
    def read_input(name, spec):
        body, observed = budget.read(Path(spec["path"]),spec["pin"]["bytes"])
        io.need(observed["pin"] == spec["pin"],"whole original input pin "+name)
        input_before[name], input_records[name] = observed, spec
        return body
    try:
        source_before = io.pinned_files(budget,SOURCE,freeze)
        _, freeze_before = budget.read(SOURCE/"SOURCE_FREEZE.json",65536)
        io.need(freeze_before["pin"] == io.pin(raw),"same frozen entry")
        free = os.statvfs(ROOT)
        io.need(free.f_bavail*free.f_frsize >= 64<<20,"bounded output headroom")
        budget.make_root(ROOT/"run_v1")
        created = True
        spec = io.decode(budget.read(SOURCE/"INPUTS.json",65536)[0])
        io.need(spec["schema"] == "hepta.updated-actor-lifecycle.fit64.inputs.v1","input contract")
        state["phases"]["input_admission"] = "running"
        binding = io.decode(budget.read(SOURCE/"HIA_BINDING.json",65536)[0])
        io.need(binding["schema"] == "hepta.hia-owner-native-binding.fit64.v1" and
                binding["root"] == str(ROOT), "same native-owner binding")
        expected_selectors = binding["selectors"]
        io.need(len(expected_selectors) == 43 and all(v is None for v in expected_selectors.values()),
                "all original selector absence contracts retained")
        state["selectors_before"] = {k:os.environ.get(k) for k in expected_selectors}
        io.need(state["selectors_before"] == expected_selectors, "actual original selectors; no overrides")
        python_raw = read_input("runtime/python",binding["python"])
        io.need(Path(sys.executable).resolve(strict=True) == Path(binding["python"]["path"]),
                "same admitted actual Python executable")
        del python_raw
        parents = {name:read_input("parent/"+name,item) for name,item in binding["parents"].items()}
        admit_parents(io,binding,parents)
        physical = {name:read_input("physical/"+name,item) for name,item in spec["physical"].items()}
        archive = IndexedArchive(physical["science.frames"],spec["logical_inventory"],
                                 16<<20,32<<20,budget.tick,budget.work)
        for name in spec["selected_logical"]:
            original[name] = io.decode(archive.read(name))
        manifest = original["OUTPUT_MANIFEST.json"]
        io.need(manifest["application_passed_before_final_readback"] is True and
            manifest["incomplete_names"] == [] and
            all(manifest["members"][n] == archive.reads[n] for n in spec["selected_logical"]
                if n != "OUTPUT_MANIFEST.json"),"original complete logical manifest joins")
        captured = io.decode(read_input("updated_actor_capture",spec["updated_actor_capture"]))
        io.need(captured["schema"] == "hepta.FIT240.native-margin-complete-logical-capture.v1"
                and captured["complete"] and captured["files_count"] == 46
                and len(captured["files"]) == 46,"complete actual updated actor capture")
        actor = {}
        for item in captured["files"]:
            name = item["name"]
            body = item["content"].encode("utf-8")
            io.need(name not in actor and io.pin(body) ==
                    {"bytes":item["bytes"],"sha256":item["sha256"]},"full unique updated actor member")
            actor[name] = io.decode(body)
            actor_raw[name] = body
        science = actor["SCIENCE_STATE.json"]
        io.need(science["complete"] and science["status"] == "complete_one_update"
                and science["updates_completed"] == science["gradient_evaluations"] == 1
                and science["errors"] == [] and not science["production_adopted"]
                and science["policy_guard_verified"] and science["same_selected_full_table"],
                "retained actual one-step result without adoption")
        model, retained = actor["CRITIC_Q24.json"], actor["READOUT_240.json"]
        exports = {n:v for n,v in actor.items() if n.endswith("_HEAD.json")}
        outcomes = read_input("outcomes",spec["outcomes"])
        labels = {}
        for line in outcomes.splitlines():
            row = io.decode(line)
            io.need(row["schema"] == "hepta.english-pair.outcome.v1" and
                row["episode_id"] not in labels and len(row["terminal"]) == 2 and
                all(type(v) is int and v in (0,1) for v in row["terminal"]),
                "original complete binary outcome")
            labels[row["episode_id"]] = row["terminal"]
        io.need(len(labels) == 64,"original FIT64 outcome law")
        identity = {k:original["TASK_HEAD_left.json"][k] for k in numeric.IDENTITIES}
        head_raws = [[actor_raw["CRITIC_"+a+"_"+side+"_HEAD.json"] for side in numeric.SIDES]
                     for a in numeric.ACTIONS]
        head_pins = [[next(row["pin"] for row in binding["heads"]
                          if row["action"] == a and row["side"] == side) for side in range(2)]
                     for a in range(4)]
        registered = numeric.register_parameters(actor_raw["CRITIC_Q24.json"],binding["model"],
                                                 head_raws,head_pins,identity)
        io.need(registered["model"] == model and identity == binding["identity"] and
                registered["parameter_bytes"] == parents["parameters"] and
                registered["registration"]["parameters"] == binding["parameters"],
                "same accepted current parameter bytes and original typed HEAD specialization")
        native_registration = registered["registration"]
        budget.save("SOURCE_BEFORE.json",source_before)
        budget.save("INPUT_BEFORE.json",input_before)
        budget.save("NATIVE_REGISTRATION.json",native_registration)
        state["phases"]["input_admission"] = "complete"
        native = NativeActor(budget,SOURCE,source_before,registered["parameter_bytes"],
                             binding["parameters"],binding["elf"])
        state["phases"]["native_load"] = "running"
        native.load()
        state["phases"]["native_load"] = "complete"
        state["phases"]["runtime_before"] = "running"
        runtime.snapshot(budget,SOURCE,SOURCE/"lifecycle_entry.py",runtime_before)
        budget.save("RUNTIME_BEFORE.json",runtime_before)
        state["phases"]["runtime_before"] = "complete"
        state["phases"]["actual_lifecycle"] = "running"
        core.run(model,exports,original,labels,retained,budget.tick,lifecycle,native)
        native.finish()
        state["operational_comparison"] = same_operations(
            io,lifecycle,io.decode(parents["owner_LIFECYCLE.json"]))
        io.need(lifecycle["changed_selection_nodes"] == 0 and
                lifecycle["changed_selection_world_visits"] == 0,
                "guarded candidate preserves every actual owner choice")
        state["phases"]["actual_lifecycle"] = "complete"
        state["phases"]["actual_NDU"] = "running"
        values.evaluate(lifecycle,original["COMMON_CLOCK_SELECTED_POLICY.json"],budget.tick,evaluation)
        io.need(evaluation["episode"] == original["COMMON_CLOCK_SELECTED_POLICY.json"]["episode"]["queried"]
                and all(row["retained_comparison"]["equal"] for row in evaluation["nodes"].values()),
                "independently evaluated guarded NDU equals all retained reached values")
        io.need(evaluation == io.decode(parents["owner_NDU_EVALUATION.json"]),
                "full same-law reached-node and prefix NDU evaluation unchanged")
        state["phases"]["actual_NDU"] = "complete"
        state["phases"]["runtime_after"] = "running"
        runtime.snapshot(budget,SOURCE,SOURCE/"lifecycle_entry.py",runtime_after)
        runtime.same(runtime_before,runtime_after)
        state["phases"]["runtime_after"] = "complete"
        for name,item in input_records.items():
            _,input_after[name] = budget.read(Path(item["path"]),item["pin"]["bytes"],keep=False)
        io.need(input_after == input_before,"all original input content and metadata unchanged")
        source_after = io.pinned_files(budget,SOURCE,freeze)
        io.need(source_after == source_before,"all frozen sources unchanged")
        state["selectors_after"] = {k:os.environ.get(k) for k in binding["selectors"]}
        io.need(state["selectors_after"] == state["selectors_before"], "same actual selector state")
        io.need(budget.read(SOURCE/"SOURCE_FREEZE.json",65536)[1] == freeze_before,
                "same source freeze at completion")
        state.update(complete=True,worlds=64,reached_nodes=lifecycle["reached_nodes"],
            actor_queries=lifecycle["actor_queries"],actual_task_head_calls=lifecycle["actual_task_head_calls"],
            actual_native_calls=native.record["native_returns"],actual_critic_HEAD_calls=0,
            logical_registered_actor_budget=lifecycle["logical_registered_actor_budget"],
            changed_selection_nodes=lifecycle["changed_selection_nodes"],
            changed_selection_world_visits=lifecycle["changed_selection_world_visits"],
            comparison=evaluation["comparison"],
            saved_encoder_returns=lifecycle["saved_encoder_returns"],episode=evaluation["episode"],
            original_inputs_unchanged=True,frozen_sources_unchanged=True,
            same_runtime_before_after=True,logical_reads=archive.reads)
        status = 0
    except BaseException as exc:
        state["first_error"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
    finally:
        budget.final = True
        if created:
            try:
                if native is not None:
                    if state["first_error"] is not None:
                        budget.native_event({"kind":"failure","first_error":state["first_error"],
                            "native_attempts":native.record["native_attempts"],
                            "native_returns":native.record["native_returns"]})
                    native.close()
                budget.close_native_journal()
                budget.save("LIFECYCLE.json",lifecycle)
                budget.save("NDU_EVALUATION.json",evaluation)
                for name,value in (("RUNTIME_BEFORE.json",runtime_before),
                    ("RUNTIME_AFTER.json",runtime_after),("NATIVE_REGISTRATION.json",native_registration),
                    ("INPUT_BEFORE.json",input_before),("SOURCE_BEFORE.json",source_before),
                    ("INPUT_AFTER.json",input_after),("SOURCE_AFTER.json",source_after),
                    ("NATIVE_RESULT.json",native.record if native is not None else {})):
                    if name not in budget.created:
                        budget.save(name,value)
                state["native_journal"] = dict(budget.native_journal)
                io.need(budget.work.get("opens",0) == budget.work.get("closes",0),
                        "all descriptors closed before result")
                state["io_before_result"] = dict(budget.work)
                state["elapsed_seconds_before_result"] = time.monotonic()-START
                budget.save("RESULT.json",state)
                members = {n:entry["pin"] for n,entry in budget.created.items() if entry["complete"]}
                budget.save("OUTPUT_MANIFEST.json",{"schema":"hepta.hia-owner-lifecycle.fit64.manifest.v1",
                    "complete_before_final_H":status == 0,"members":members,
                    "manifest_excludes_itself":True,"actual_H":"must be joined externally"})
            except BaseException as exc:
                status = 1
                state["late_errors"].append({"type":type(exc).__name__,"message":str(exc)[:2000]})
        print(json.dumps({"complete":status == 0 and state["complete"],"first_error":state["first_error"],
            "late_errors":state["late_errors"],"output_directory":str(ROOT/"run_v1"),
            "output_members":len(budget.created),"encoder_forwards":0,"parameter_updates":0},
            sort_keys=True,separators=(",",":")),flush=True)
    return status

if __name__ == "__main__":
    raise SystemExit(launch())
