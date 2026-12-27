"""Pack the exact272 accepted originals and readable sources once; no scientific call."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import types
sys.dont_write_bytecode = True


def need(value, rule):
    if not value:
        raise ValueError(rule)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def read_boot(path, maximum):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical package source")
    fd = os.open(path,os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 < a.st_size < maximum,
             "bounded package regular file")
        chunks, count = [], 0
        while True:
            piece = os.read(fd,min(65536,maximum-count))
            if not piece:
                break
            count += len(piece)
            need(count < maximum, "package read cap")
            chunks.append(piece)
        b,c = os.fstat(fd),os.stat(path,follow_symlinks=False)
        fields = ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
        need(all(getattr(a,k) == getattr(b,k) == getattr(c,k) for k in fields)
             and count == a.st_size, "stable full package bytes")
        return b"".join(chunks)
    finally:
        os.close(fd)


def frozen_module(name, raw):
    need(name not in sys.modules, "fresh fixed packer helper")
    module = types.ModuleType(name)
    module.__file__ = "<frozen-build-package/"+name+".py>"
    sys.modules[name] = module
    exec(compile(raw,module.__file__,"exec"),module.__dict__)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package",required=True)
    parser.add_argument("--package-sha256",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    started = time.monotonic()
    raw = read_boot(args.package,2<<20)
    need(pin(raw)["sha256"] == args.package_sha256, "immutable build package identity")
    package = json.loads(raw)
    need(package["schema"] == "hepta.FIT64.task-cpu600-build-package.v2",
         "fixed packing package schema")
    self_raw = read_boot(Path(__file__).resolve(strict=True),128<<10)
    need(pin(self_raw) == package["packer"]["pin"]
         and self_raw == package["packer"]["content"].encode("utf-8"), "complete packer source identity")
    files = {}
    for item in package["cloud_files"]:
        name, body = item["name"],item["content"].encode("utf-8")
        need(Path(name).name == name and name not in files
             and pin(body) == item["pin"] and len(body) < 512<<10,
             "complete readable cloud source or fixed source data")
        files[name] = body
    need(len(files) <= 64 and sum(map(len,files.values())) < 2<<20,
         "source count and decoded byte caps")
    helper = {}
    for name in ("task_cpu600_frames","task_cpu600_io","task_cpu600_journal"):
        helper[name] = frozen_module(name,files[name+".py"])
    frames, Budget, Journal = (helper["task_cpu600_frames"],
        helper["task_cpu600_io"].Budget,helper["task_cpu600_journal"].Journal)
    output = Path(args.output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and not output.exists() and not output.is_symlink(), "fresh create-only package output")
    os.umask(0o077)
    output.mkdir(mode=0o700)
    io_work, codec_work = {}, {}
    budget = Budget(started,io_work)
    result = {"schema":"hepta.FIT64.task-cpu600-packing-result.v2",
              "complete":False,"failure":None,"before":{},"after":{},
              "containers":{},"outputs":{},"codec_work":codec_work,
              "original_scientific_executions":0,"new_fit_Gram_encoder_oracle_calls":0}
    current = None
    migration = None
    try:
        migration = json.loads(files["DATA_MIGRATION_INVENTORY.json"])
        inventory = json.loads(files["SAVED_INPUTS.json"])
        data_pins = {row["logical_name"]:row["pin"] for row in migration["files"]}
        need(len(data_pins) == migration["payload_count"] == 272
             and sum(p["bytes"] for p in data_pins.values()) == 10825509 < 12<<20
             and {name[8:]:p for name,p in data_pins.items() if name.startswith("raw_fit/")} ==
                 inventory["original_pins"], "exact fixed272 logical source inventory")
        current = Journal(output,data_pins,budget.tick,codec_work,"data.frames")
        budget.sync_directory(output)
        for item in migration["files"]:
            name, path = item["logical_name"],Path(item["origin_path"])
            body,row = budget.read(path,8<<20,item["pin"])
            result["before"][name] = row
            current.persist(name,body,8<<20)
        result["containers"]["data.frames"] = current.verify()
        current.close()
        current = None
        for name, expected in package["scientific_core"].items():
            need(name in files and pin(files[name]) == expected,
                 "all four sealed scientific modules unchanged")
        need("SOURCE_FREEZE.json" not in files, "source freeze constructed once")
        frozen = {"schema":"hepta.FIT64.task-cpu600-source-freeze.v2",
                  "files":{name:pin(body) for name,body in sorted(files.items())},
                  "same_scientific_four_modules":package["scientific_core"],
                  "source_only_at_authoring":True}
        files["SOURCE_FREEZE.json"] = canonical(frozen)
        source_pins = {name:pin(body) for name,body in files.items()}
        need(sum(map(len,files.values())) < 2<<20
             and sum(map(len,files.values())) + 10825509 < 14<<20,
             "source2MiB and combined14MiB logical inventory")
        current = Journal(output,source_pins,budget.tick,codec_work,"source.frames")
        budget.sync_directory(output)
        for name,body in sorted(files.items()):
            current.persist(name,body,512<<10)
        result["containers"]["source.frames"] = current.verify()
        current.close()
        current = None
        physical = {name:result["containers"][name]["physical"]
                    for name in ("data.frames","source.frames")}
        need(all(item["bytes"] <= 4<<20 for item in physical.values())
             and sum(item["bytes"] for item in physical.values()) <= 8<<20,
             "same CPU600 two-file private-input physical caps")
        binding = package["binding"]
        need(json.loads(files["CLOUD_BINDING.json"]) == binding
             and binding["schema"] == "hepta.FIT64.task-cpu600-execution-destination.v2"
             and binding["binding_mode"] == "normal-router-owned-at-execution"
             and binding["task_source_version"] == 2
             and binding["task_id"] == "ndu-colab-ndu272-cpu600-282018-v2"
             and binding["provision_key"] == "hc-6dca37c6e2a6e0e8e0d88257bfcc440dc4c94502"
             and binding["provision_key"] ==
                 "hc-"+hashlib.sha256(binding["task_id"].encode("utf-8")).hexdigest()[:40]
             and all(binding[key] is None for key in (
                 "endpoint","kernel_id","session_id","server_session_id_audit",
                 "client_session_id_audit","profile_name","profile_file","profile_fingerprint",
                 "binding_evidence_commit","actual_router_intent_sha256",
                 "actual_router_private_input_execution","actual_provision_receipt","actual_bound_receipt")),
             "explicit new task with future normal-router runtime identities unresolved")
        manifest = {"schema":"hepta-private-input-manifest-v1",
            "owning_task":binding["task_id"],"is_private":True,
            "license_name":"owner-authorized-private",
            "total_bytes":sum(item["bytes"] for item in physical.values()),
            "files":[{"name":name,"path":str(output/name),**physical[name]}
                     for name in sorted(physical)]}
        manifest_raw = canonical(manifest)
        result["outputs"]["private-input-manifest.json"] = budget.write_new(
            output/"private-input-manifest.json",manifest_raw,128<<10)
        config = {"schema":"hepta.FIT64.task-cpu600-bootstrap-config.v2",
            "binding":binding,"physical":physical,"data_pins":data_pins,
            "source_pins":source_pins,"source_freeze":pin(files["SOURCE_FREEZE.json"]),
            "private_manifest":pin(manifest_raw),
            "frames_source":source_pins["task_cpu600_frames.py"],
            "process_profile":package["process_profile"]}
        template = package["driver_template"]["content"]
        need(pin(template.encode("utf-8")) == package["driver_template"]["pin"]
             and template.count("__BOOT_JSON_STRING__") == 1
             and template.count("__FRAME_SOURCE_STRING__") == 1, "fixed complete driver template")
        code = template.replace("__BOOT_JSON_STRING__",
            json.dumps(canonical(config).decode("ascii"),ensure_ascii=True)).replace(
            "__FRAME_SOURCE_STRING__",json.dumps(files["task_cpu600_frames.py"].decode("utf-8"),
                                                ensure_ascii=True))
        code_raw = code.encode("utf-8")
        need(0 < len(code_raw) <= 262144, "original Ledger.submit source cap")
        result["source_syntax_compilations"] = 0
        for name,body in sorted(files.items()):
            if name.endswith(".py"):
                compile(body,"<frozen-cloud/"+name+">","exec")
                result["source_syntax_compilations"] += 1
        compile(code_raw,str(output/"cloud_code.py"),"exec")
        result["driver_syntax_compilations"] = 1
        result["outputs"]["cloud_code.py"] = budget.write_new(output/"cloud_code.py",code_raw,262145)
        result["outputs"]["BOOTSTRAP_CONFIG.json"] = budget.write_new(
            output/"BOOTSTRAP_CONFIG.json",canonical(config),256<<10)
        plan = {"schema":"hepta.FIT64.task-cpu600-official-plan-arguments.v2",
            "method":"Router.plan",
            "arguments":{
                "request_id":binding["task_id"],"source":str(output/"cloud_code.py"),
                "provider":"colab","account":"qiqian","accelerator":"cpu","wall_seconds":600,
                "artifacts":["science.frames","SCIENCE_INDEX.json","SCIENCE_SUMMARY.json"],
                "private_input_manifest":str(output/"private-input-manifest.json"),
                "colab_private_inputs_cpu600_v1":True,
                "colab_resource_profile":"private-ml-cpu600-as16g-art96m-v1"},
            "derived_provision_key":binding["provision_key"],
            "execution_binding_mode":binding["binding_mode"],
            "provider_adds_input_and_process_attestations":True,
            "future_intent_digest_not_embedded_in_code":True,
            "manual_provision_or_bind_requested":False,
            "normal_execute_sequence":["create","bind","submit_local","run"],
            "new_allocation_is_requested_only_by_original_Router_execute":True,
            "packer_allocation_calls":0,"new_fit_requested":False}
        result["outputs"]["OFFICIAL_PLAN_ARGUMENTS.json"] = budget.write_new(
            output/"OFFICIAL_PLAN_ARGUMENTS.json",canonical(plan),65536)
        result["source_freeze"] = config["source_freeze"]
        result["physical_inputs"] = physical
        result["source_members"] = len(source_pins)
        result["complete"] = True
    except BaseException as exc:
        result["failure"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
        result["complete"] = False
    finally:
        budget.finalizing = True
        if current is not None:
            try:
                result["failed_container_prefix"] = current.verify()
            except BaseException as exc:
                result["failed_container_observation"] = {
                    "type":type(exc).__name__,"message":str(exc)[:2000],"rows":current.rows}
            try:
                current.close()
            except BaseException as exc:
                result["close_failure"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
                result["complete"] = False
        if migration is not None:
            for item in migration["files"]:
                name = item["logical_name"]
                if name in result["before"]:
                    try:
                        _,row = budget.read(Path(item["origin_path"]),8<<20,item["pin"],False)
                        result["after"][name] = row
                        need(row == result["before"][name], "same full original after packing")
                    except BaseException as exc:
                        result.setdefault("after_failures",[]).append(
                            {"name":name,"type":type(exc).__name__,"message":str(exc)[:1000]})
                        result["complete"] = False
        try:
            need(read_boot(args.package,2<<20) == raw
                 and read_boot(Path(__file__).resolve(strict=True),128<<10) == self_raw,
                 "same full build package and packer source after work")
            need(io_work.get("opens",0) == io_work.get("closes",0)
                 and codec_work.get("opens",0) == codec_work.get("closes",0),
                 "all packing descriptors closed")
            if result["complete"]:
                need(result["before"] == result["after"] and len(result["before"]) == 272,
                     "all272 originals actually read before and after")
            result["build_package"] = pin(raw)
            result["packer"] = pin(self_raw)
            result["bootstrap_full_package_reads"] = 2
            result["bootstrap_full_packer_reads"] = 2
            result["io_before_result"] = dict(io_work)
            result["codec_work"] = dict(codec_work)
            result["actual_compression_is_transport_only"] = True
            result["elapsed_seconds"] = time.monotonic()-started
            result_row = budget.write_new(output/"PACKING_RESULT.json",canonical(result),2<<20)
            budget.sync_directory(output)
            budget.sync_directory(output.parent)
            need(io_work.get("opens",0) == io_work.get("closes",0), "all final packing descriptors closed")
        except BaseException as exc:
            result["complete"] = False
            result["late_failure"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
            result_row = None
    print(canonical({"schema":"hepta.FIT64.task-cpu600-packing-terminal.v2",
        "complete":result["complete"],"failure":result["failure"],
        "late_failure":result.get("late_failure"),
        "result_pin":None if result_row is None else result_row["intended"],
        "physical_inputs":result.get("physical_inputs"),
        "source_members":result.get("source_members"),
        "original_members_before":len(result["before"]),
        "original_members_after":len(result["after"]),
        "codec_work":codec_work,"io_final":io_work,
        "scientific_calls":0}).decode("ascii"),flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
