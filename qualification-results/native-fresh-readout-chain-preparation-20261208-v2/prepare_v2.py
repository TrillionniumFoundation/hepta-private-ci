"""Correct a never-executed config; preserve every original task/source byte.

This is JSON/static-contract inspection only. Dynamic owner pins, receipts,
authority expiry and actual native deserialization remain the real gate's work.
"""
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile

OLD_SHA = "747cd799581f63c2ee5e8c0963335a853a162d34c3e69842bbe682eb5fcce1f2"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()+b"\n"


def strict(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def load(raw):
    return json.loads(raw, object_pairs_hook=strict, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def inspect_config(c, files, repository):
    gates = {}
    def check(name, condition):
        gates[name] = bool(condition)
        if not condition:
            raise ValueError("static contract: "+name)
    def fields(value, names):
        return type(value) is dict and set(value)==set(names.split())
    def absolute(value):
        return type(value) is str and value.startswith("/") and all(p not in (".", "..") for p in value.split("/")[1:])
    def digest(value):
        return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) and value!="0"*64
    check("config_exact_schema_fields", fields(c, "schema output namespace process program training next_program") and c["schema"]=="hepta.actual-normal-fresh-readout-artifact-next-task-experiment.v1")
    check("research_namespace_prefix_length_charset", c["namespace"].startswith("research:") and 10<=len(c["namespace"])<=80 and re.fullmatch("[A-Za-z0-9_:-]+",c["namespace"]))
    process=c["process"]
    check("feature_process_exact_fields", fields(process,"python project_root assets assets_sha256 basis basis_sha256 source_pins device maximum_elapsed_ms"))
    check("feature_paths_device_budget", all(absolute(process[x]) for x in ("python","project_root","assets","basis")) and process["device"]=="cpu" and process["maximum_elapsed_ms"]==60000)
    check("basis_assets_exact_complete_bytes", sha(files["basis.json"])==process["basis_sha256"] and sha(files["original-assets-manifest.json"])==process["assets_sha256"])
    pins=process["source_pins"]
    check("full_eleven_implementation_sources", len(pins)==11 and all(sha(files["source/"+name])==value for name,value in pins.items()))
    check("no_source_path_escape", all(not PurePosixPath(p).is_absolute() and ".." not in PurePosixPath(p).parts and p.endswith(".py") and digest(v) for p,v in pins.items()))
    basis=load(files["basis.json"])
    check("basis_has_only_frozen_features", fields(basis,"schema encoder_identity base_sha256 feature_width feature_semantics") and basis["schema"]=="hepta.frozen-software-feature-basis.v1" and basis["feature_width"]==1024 and digest(basis["base_sha256"]))
    program_fields="python project_root workload workload_sha256 directory run_id episode_id objective_sha256 maximum_actor_elapsed_ms memory"
    for name,key,subdir in (("train","program","software-task"),("next","next_program","software-next-task")):
        p=c[key];w=load(files[f"workload-{name}.json"])
        check(name+"_exact_program_fields",fields(p,program_fields))
        check(name+"_absolute_paths_budget",all(absolute(p[x]) for x in ("python","project_root","workload","directory")) and p["maximum_actor_elapsed_ms"]==30000 and p["directory"]==c["output"]+"/"+subdir)
        check(name+"_original_workload_identity",sha(files[f"workload-{name}.json"])==p["workload_sha256"] and w["schema"]=="hepta.registered-software-workload.v1" and len(w["episodes"])==1 and w["episodes"][0]["episode_id"]==p["episode_id"])
        check(name+"_same_source_epoch",p["python"]==process["python"] and p["project_root"]==process["project_root"] and all(w["source_sha256"][n]==pins["experiments/verification_cell_verify1/"+n] for n in ("software_action.py","software_tasks.py")))
        request=w["episodes"][0]["public_request"]
        check(name+"_public_request_exact_fields",fields(request,"schema request_id candidates") and request["schema"]=="hepta.software-inference-request.v1" and len(request["candidates"])==2)
        check(name+"_public_candidate_set",{v["candidate_id"] for v in request["candidates"]}=={"program.left","program.right"} and all(fields(v,"candidate_id view") and fields(v["view"],"schema context specification source") for v in request["candidates"]))
        check(name+"_bounded_public_sources",all(1<=len(v["view"][x])<=4096 for v in request["candidates"] for x in ("source","specification")))
        check(name+"_private_case_public_join",all(w["episodes"][0]["private_cases"][v["candidate_id"]]["public"]==v["view"] and w["episodes"][0]["private_cases"][v["candidate_id"]]["task_id"]==sha(canonical(v["view"])[:-1]) for v in request["candidates"]))
    check("distinct_future_task_same_objective",c["program"]["run_id"]!=c["next_program"]["run_id"] and c["program"]["episode_id"]!=c["next_program"]["episode_id"] and c["program"]["workload_sha256"]!=c["next_program"]["workload_sha256"] and c["program"]["objective_sha256"]==c["next_program"]["objective_sha256"] and digest(c["program"]["objective_sha256"]))
    check("memory_strict_profile_and_reserved_namespace_margin",c["program"]["memory"]==dict(mode="initialize",lifetime_ms=600000) and c["next_program"]["memory"]==dict(mode="existing") and 600000+300000==900000)
    t=c["training"]
    check("training_static_fields_only",fields(t,"directory snapshot_id attempt_id model_lease_id steps requested_learning_rate l2 maximum_numerical_elapsed_micros model_lease_lifetime_ms maximum_source_bytes maximum_source_elapsed_micros"))
    check("unchanged_training_bounds",t["directory"]==c["output"]+"/gradient" and (t["steps"],t["requested_learning_rate"],t["l2"],t["maximum_numerical_elapsed_micros"],t["model_lease_lifetime_ms"],t["maximum_source_bytes"],t["maximum_source_elapsed_micros"])==(4,.25,.01,5000000,60000,1048576,30000000))
    check("bounded_identifiers",all(1<=len(x.encode())<=128 and all(ord(a)>=32 for a in x) for x in [c["program"]["run_id"],c["program"]["episode_id"],c["next_program"]["run_id"],c["next_program"]["episode_id"],t["snapshot_id"],t["attempt_id"],t["model_lease_id"]]))
    source_files=("src/bin/hepta-learning-research.rs","src/research_learning_namespace.rs","src/research_readout_memory.rs","src/research_frozen_program_entry.rs","src/research_fresh_readout_entry.rs","tests/research_fresh_readout_entry.rs","src/registered_verification_plan.rs")
    return dict(gates=gates, rust_contract_files={p:sha((repository/"codex-rs/hepta-agentd"/p).read_bytes()) for p in source_files},
        checked="strict complete JSON decode and actual static Rust contract cross-check; not Rust execution or owner admission",
        dynamic_unresolved=["actual external namespace pin from CREATE", "actual authored root and reception SHA from PROGRAM", "actual readout/artifact/source/current pins from TRAIN", "actual protected owner times, expiry, grants and postchecks"],
        commands=["create","program","train_publish_fresh_readout","recover_fresh_readout","program_with_current_readout_shadow"])


def main(old_archive, output, repository):
    old_archive,output,repository=map(Path,(old_archive,output,repository))
    raw=old_archive.read_bytes()
    if sha(raw)!=OLD_SHA:
        raise ValueError("preserved v1 preparation bytes changed")
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as tar:
        files={m.name:tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}
    old_config=files["CONFIG.json"];c=load(old_config)
    c["namespace"]="research:"+c["namespace"]
    c["program"]["memory"]["lifetime_ms"]=600000
    files["CONFIG.json"]=canonical(c)
    report=inspect_config(c,files,repository)
    report.update(schema="hepta.normal-readout-complete-static-config-crosscheck.v1",old_config_sha256=sha(old_config),new_config_sha256=sha(files["CONFIG.json"]), actual_tasks=0,actual_forwards=0,actual_fits=0)
    prep=load(files["PREPARATION.json"]);prep.update(config_sha256=sha(files["CONFIG.json"]),supersedes_preparation_archive_sha256=OLD_SHA,
        pre_execution_corrections=["namespace must start research:","Memory issued later must expire before original namespace; reduce to 600000ms, reserve 300000ms setup margin"])
    files["PREPARATION.json"]=canonical(prep)
    files["STATIC-CROSSCHECK.json"]=canonical(report)
    del files["MANIFEST.json"]
    files["MANIFEST.json"]=canonical({name:dict(bytes=len(b),sha256=sha(b)) for name,b in sorted(files.items())})
    output.mkdir(mode=0o700)
    for name in ("CONFIG.json","PREPARATION.json","MANIFEST.json","STATIC-CROSSCHECK.json"):
        with (output/name).open("xb") as stream:
            stream.write(files[name])
    archive=output/"source-config.tar.gz"
    with archive.open("xb") as stream:
        with gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0) as compressed:
            with tarfile.open(fileobj=compressed,mode="w",format=tarfile.USTAR_FORMAT) as tar:
                for name,b in sorted(files.items()):
                    item=tarfile.TarInfo(name);item.size=len(b);item.mode=0o600;item.mtime=0;tar.addfile(item,io.BytesIO(b))
    print(json.dumps(dict(config_sha256=sha(files["CONFIG.json"]),archive_sha256=sha(archive.read_bytes()),archive_bytes=archive.stat().st_size,entries=len(files),static_gates=len(report["gates"]),status="PREPARED_NOT_EXECUTED"),sort_keys=True))


if __name__=="__main__":
    main(*sys.argv[1:])
