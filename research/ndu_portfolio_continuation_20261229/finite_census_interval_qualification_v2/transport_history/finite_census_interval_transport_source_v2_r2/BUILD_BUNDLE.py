"""Pure-stdlib source assembly. Never import or evaluate the scientific candidate."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import zlib


def identity(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("regular original file")
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def exact(item):
    got = identity(item["path"])
    if (got["bytes"], got["sha256"]) != (item["bytes"], item["sha256"]):
        raise ValueError("pinned original changed: " + item["path"])
    return Path(item["path"]).read_bytes()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise ValueError("materialization readback")
    return identity(path)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",required=True)
    parser.add_argument("--config-sha256",required=True)
    parser.add_argument("--transport-freeze",required=True)
    parser.add_argument("--transport-freeze-sha256",required=True)
    args=parser.parse_args()
    config_raw=Path(args.config).read_bytes()
    freeze_raw=Path(args.transport_freeze).read_bytes()
    if hashlib.sha256(config_raw).hexdigest()!=args.config_sha256:
        raise ValueError("builder config identity")
    if hashlib.sha256(freeze_raw).hexdigest()!=args.transport_freeze_sha256:
        raise ValueError("transport source freeze identity")
    config,tf=json.loads(config_raw),json.loads(freeze_raw)
    transport=Path(args.transport_freeze).parent
    originals=[identity(args.config),identity(args.transport_freeze)]
    for row in tf["files"]:
        item={"path":str(transport/row["name"]),"bytes":row["bytes"],"sha256":row["sha256"]}
        data=exact(item)
        if row["name"].endswith(".py"):ast.parse(data)
        originals.append(item)
    for item in config["installed_contract_sources"]:
        exact(item);originals.append(item)
    science_bytes=exact(config["science_freeze"])
    original=json.loads(science_bytes)
    if (original["schema"]!="hepta.finite-census-interval-source-freeze.v1"
            or original["source_version"]!="V2" or len(original["files"])!=13):
        raise ValueError("exact original V2 source set")
    science_root=Path(config["science_freeze"]["path"]).parent
    entries=[]
    active=[]
    for row in original["files"]:
        rel=Path(row["relative_path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("relative source path")
        item={"path":str(science_root/rel),"bytes":row["bytes"],"sha256":row["sha256"]}
        data=exact(item)
        if len(data)>131072:raise ValueError("original per-source cap")
        if rel.suffix==".py":ast.parse(data)
        entries.append(("source_root/"+rel.as_posix(),data,item));originals.append(item)
        active.append({k:row[k] for k in ("relative_path","bytes","sha256")})
    entries.append(("source_root/SOURCE_FREEZE_V2.json",science_bytes,config["science_freeze"]))
    originals.append(config["science_freeze"])
    history_raw=exact(config["parent_science_freeze"])
    history=json.loads(history_raw)
    history_root=Path(config["parent_science_freeze"]["path"]).parent
    for row in history["files"]:
        item={"path":str(history_root/row["relative_path"]),"bytes":row["bytes"],"sha256":row["sha256"]}
        entries.append(("source_history/v1/"+row["relative_path"],exact(item),item));originals.append(item)
    entries.append(("source_history/v1/SOURCE_FREEZE_V1.json",history_raw,config["parent_science_freeze"]))
    originals.append(config["parent_science_freeze"])
    for item in config["metadata_originals"]:
        entries.append(("metadata/"+item["name"],exact(item),item))
        originals.append({k:item[k] for k in ("path","bytes","sha256")})
    for name in ("BUILD_BUNDLE.py","PUBLIC_ENTRY_TEMPLATE.py","BUILD_CONFIG_V1.json",
                 "TRANSPORT_PROTOCOL_V1_ZH.md","PROFILE_COMPATIBILITY_V1.json",
                 "CAPACITY_PROOF_V1.json","SOURCE_BASIS_V1.json","TRANSPORT_DERIVATION_V1.patch",
                 "TRANSPORT_REVISION_V2.patch","TRANSPORT_REVISION_V2.json"):
        item=identity(transport/name)
        entries.append(("metadata/transport/"+name,exact(item),item))
    entries.append(("metadata/transport/TRANSPORT_SOURCE_FREEZE_V1.json",freeze_raw,
                    identity(args.transport_freeze)))
    if len({x[0] for x in entries})!=len(entries) or len(entries)>128:
        raise ValueError("bounded unique packet members")
    rows=[{"relative_path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
          for name,data,_ in entries]
    executed=[]
    for name in ("TRANSPORT_DRIVER.py","transport_io.py","SCIENCE_CHILD.py","baseline_setup_supervisor_v1.py"):
        q=identity(transport/name);executed.append({"name":name,"bytes":q["bytes"],"sha256":q["sha256"]})
    run={
        "schema":"hepta.finite-census-interval-public-run.v1",
        "status":"SOURCE_ONLY_PENDING_ROOT_FINAL_EXECUTION_GATE",
        "science_freeze":config["science_freeze"],"parent_science_freeze":config["parent_science_freeze"],
        "original_science_freeze_bytes_unchanged":True,"science_active_files":active,
        "packet_files":rows,"executed_transport_files":executed,
        "scientific_internal_deadline_seconds":120,"scientific_deadline_seconds":180,
        "driver_deadline_seconds":240,"provider_task_wall_seconds":300,
        "provider_profile_max_wall_seconds":600,"scientific_address_space_bytes":536870912,
        "cpu_affinity_count":1,"scientific_file_limit_bytes":2097152,
        "driver_work_file_limit_bytes":2097152,"aggregate_memory_claim":False,
        "fixed_counts":{"records":48,"positive":38,"rejections":10,"decimal110_references":7},
        "original_work_limits":{"elementary":{"inverse_calls":72,"inverse_point_calls":142,
            "inverse_iterations":18176,"h_evaluations":18256,"cosh_series_terms":1461040,
            "log_series_terms":2337664},"integer_square_root_calls":109596},
        "profile_parameters":"Exact original recorded binary64 dyadic values, not V1 ideal rationals.",
        "authority":"DENY_ALL","model_calls":0,"native_calls":0,"training_updates":0,"dataset_reads":0,
        "private_inputs":0,"artifacts":config["artifacts"],"direct_result_files_are_not_repacked":True,
        "formal_resource_profile":"public-ml-600s-work1g-art32m-v1",
        "provider_per_artifact_limit_bytes":33554432,"provider_output_limit_each_bytes":8388608,
        "provider_caps_unchanged":True,"uploaded_source_limit_bytes":262144,
        "scientific_originals_limit_bytes":4194304,"transport_originals_limit_bytes":1572864,
        "transport_archive_limit_bytes":2097152,"delivery_manifest_limit_bytes":131072,
        "returned_user_artifacts_limit_bytes":6422528,"retained_inclusive_limit_bytes":8388608,
        "provider_outer_streams_reserved_combined_bytes":131072,
        "outer_streams_measured_after_collect_not_inferred_from_profile":True,
        "formal_collect_limit_bytes":8388608,
        "all_artifact_io_requires_kernel_ECHILD":True,"no_scientific_retry":True,
        "missing_results_not_synthesized_on_pre_import_failure":True,
        "historical_metric_request":"UNKNOWN_submit1_unchanged",
        "installed_contract_sources":config["installed_contract_sources"],
        "source_origins":[{"relative_path":name,**item} for name,_,item in entries]}
    run_raw=encoded(run)
    packet={"schema":"hepta.finite-census-interval-public-packet.v1",
        "run_b64":base64.b64encode(run_raw).decode(),"run_sha256":hashlib.sha256(run_raw).hexdigest(),
        "files":[{"relative_path":name,"data_b64":base64.b64encode(data).decode()} for name,data,_ in entries]}
    packet_raw=encoded(packet)
    if len(packet_raw)>1048576:raise ValueError("1MiB packet cap")
    payloads={}
    for name,data in [("PACKET.json",packet_raw)]+[(q["name"],(transport/q["name"]).read_bytes()) for q in executed]:
        payloads[name]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                       "zlib_b64":base64.b64encode(zlib.compress(data,9)).decode()}
    template=(transport/"PUBLIC_ENTRY_TEMPLATE.py").read_text()
    if template.count("__PAYLOADS__")!=1:raise ValueError("one source-template slot")
    source=template.replace("__PAYLOADS__",repr(payloads)).encode()
    ast.parse(source)
    if len(source)>262144:raise ValueError("inclusive-retention uploaded source reserve")
    raw_base=sum(q["bytes"] for q in rows)+len(run_raw)+len(packet_raw)+sum(q["bytes"] for q in executed)
    observation_allowance=2*8192+32768+7*65536
    if raw_base+observation_allowance>1572864:
        raise ValueError("static raw transport capacity with name-specific bounded observations")
    archive_overhead_bound=256*(76+2*512)+22
    if 1572864+archive_overhead_bound>2097152:
        raise ValueError("stored ZIP overhead proof")
    target=Path(config["bundle_directory"]);target.mkdir(mode=0o700,exist_ok=False)
    pins=[put(target/"source.py",source),put(target/"PACKET.json",packet_raw),
          put(target/"RUN_FREEZE_V1.json",run_raw)]
    for name,data,_ in entries:pins.append(put(target/name,data))
    for q in executed:pins.append(put(target/"transport"/q["name"],(transport/q["name"]).read_bytes()))
    after=[identity(q["path"]) for q in originals]
    if after!=originals:raise ValueError("source-only assembly changed original")
    receipt={"schema":"hepta.finite-census-interval-public-build.v1","passed":True,
        "source_only":True,"science_imports":0,"numeric_evaluations":0,"provider_calls":0,
        "source_files":13,"history_files":len(history["files"]),"packet_members":len(entries),
        "originals_before":originals,"originals_after":after,"files":pins,
        "rendered_entry_matches_template":True,
        "static_raw_transport_base_bytes":raw_base,
        "bounded_observations_including_archive_failure_allowance_bytes":observation_allowance,
        "static_raw_transport_bound_bytes":raw_base+observation_allowance,
        "transport_raw_limit_bytes":1572864,"zip_overhead_bound_bytes":archive_overhead_bound,
        "retained_algebra_bytes":4194304+1572864+2097152+131072+262144+131072,
        "retained_limit_bytes":8388608}
    rp=put(target/"BUILD_RECEIPT_V1.json",encoded(receipt))
    print(json.dumps({"passed":True,"source":pins[0],"packet":pins[1],"run":pins[2],
                      "receipt":rp,"packet_members":len(entries),"static_raw_transport_bound_bytes":raw_base+observation_allowance}))
if __name__=="__main__":
    main()
