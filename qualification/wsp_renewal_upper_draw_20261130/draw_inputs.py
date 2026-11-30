"""Complete owner and current-controller bindings before any entropy call."""
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

CAP=32<<20


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read(path,item,work,budget):
    work["input_reads_attempted"]=work.get("input_reads_attempted",0)+1;budget()
    if Path(path).is_symlink():raise ValueError("owned regular complete input")
    with Path(path).open("rb") as f:raw=f.read(CAP+1)
    if len(raw)>CAP or pin(raw)!=item:raise ValueError("complete preentropy input identity")
    work["input_bytes_verified"]=work.get("input_bytes_verified",0)+len(raw);budget();return raw


def prior(name,config,p,locations,modules,profile,work,budget):
    spec=p["priors"][name];paths=config["priors"][name];U=modules["upper_cohort"]
    blobs={key:read(paths[key],value,work,budget) for key,value in spec["artifacts"].items()}
    protocol=U.decode(read(locations["_"+name+"_protocol"][0],spec["protocol"],work,budget))
    previous=dict(receipt_bytes=blobs["receipt"],receipt_sha256=spec["artifacts"]["receipt"]["sha256"],
        ledger_bytes=blobs["ledger"],ledger_sha256=spec["artifacts"]["ledger"]["sha256"])
    expected=modules["cell_owned_prior"].expected_launch(protocol,spec["protocol"]["sha256"],
        profile,spec["request_sha256"])
    bound=modules["cell_owned_prior"].bind_owned(blobs["launch"],spec["artifacts"]["launch"]["sha256"],
        blobs["status"],spec["artifacts"]["status"]["sha256"],blobs["archive"],blobs["summary"],expected,previous)
    receipt=U.decode(blobs["receipt"])
    if (bound["scientific_cpu_seconds"]>120 or bound["scientific_wall_seconds"]>150
            or receipt["completion"]!="NORMAL_COMPLETION" or receipt["error"] is not None
            or receipt["protocol_sha256"]!=spec["protocol"]["sha256"]):
        raise ValueError("original narrow preentropy prerequisite was not qualified")
    members={}
    with zipfile.ZipFile(io.BytesIO(blobs["archive"])) as z:
        for key,item in spec["members"].items():
            with z.open(key) as f:raw=f.read(CAP+1)
            if pin(raw)!=item:raise ValueError("complete original prerequisite member")
            members[key]=raw;work["prerequisite_member_bytes"]=work.get("prerequisite_member_bytes",0)+len(raw)
            budget()
    return bound,receipt,members,protocol


def controller(config,p,protocol_sha,profile,driver_path,work,budget):
    # These paths are in the original request. No request hash is embedded in itself.
    if any(Path(config[k]).is_symlink() for k in ("current_request","current_launch")):
        raise ValueError("regular original controller records")
    with Path(config["current_request"]).open("rb") as f:raw=f.read(65537)
    with Path(config["current_launch"]).open("rb") as f:launch_raw=f.read(65537)
    if len(raw)>65536 or len(launch_raw)>65536:raise ValueError("bounded current original owner records")
    work["current_owner_bytes_read"]=len(raw)+len(launch_raw);budget()
    from upper_cohort import decode
    request,launch=decode(raw),decode(launch_raw);ep=p["execution_profile"]
    owned=Path(config["artifacts"]).resolve().parent;stat=owned.stat()
    fields=dict(request_sha256=pin(raw)["sha256"],study_protocol_sha256=protocol_sha,
        profile_sha256=ep["profile_sha256"],launcher_source_sha256=ep["launcher_source_sha256"],
        entry_source_sha256=ep["entry_source_sha256"],job_index=1)
    if (launch.get("schema")!="hepta-fixed-b-owned-launch-v1"
            or any(launch.get(k)!=v for k,v in fields.items())
            or launch.get("limits")!=ep["limits"] or launch.get("parent_pid")!=os.getppid()
            or launch.get("owned_directory_identity")!=[stat.st_dev,stat.st_ino]
            or hashlib.sha256(launch["boot_id"].encode()).hexdigest()!=profile["boot_id_sha256"]
            or request.get("schema")!="hepta-fixed-b-owned-request-v1" or request.get("mode")!="scientific"
            or request.get("job_index")!=1 or request.get("study_protocol_sha256")!=protocol_sha
            or Path(request["owned_root"]).resolve()!=owned
            or Path(request["driver"]["path"]).resolve()!=Path(driver_path).resolve()
            or request["driver"]["sha256"]!=p["local_sources"]["_entry"]["sha256"]
            or request["entry"]["sha256"]!=ep["entry_source_sha256"]
            or request["launcher"]["sha256"]!=ep["launcher_source_sha256"]
            or request["profile"]["sha256"]!=ep["profile_sha256"]
            or any(config.get(k)!=v for k,v in request["config"].items())):
        raise ValueError("current actual controller request/owned-parent identity differs")
    return dict(**fields,current_launch=pin(launch_raw),
        local_consistency_only=True,original_external_terminal_still_required=True),raw,launch_raw


def capacity_gate(receipt,members,capacity_protocol,cohort_bound,p,cloud):
    from upper_cohort import decode
    result=decode(members["CAPACITY.json"])
    if (receipt["schema"]!="hepta-seen-world-capacity-job-v1" or receipt["result"]!=result
            or result["schema"]!="hepta-seen-world-retention-capacity-v1" or result["completed"] is not True
            or result["states"]!=437 or result["actual_cached_hidden_bit_parity"] is not True
            or result["three_fixed_heads_evaluated"] is not True or result["actual_new_worlds"]!=0
            or result["entropy_draws"]!=0 or result["new_candidates"]!=0
            or result["current_bytes"]>32<<20 or result["full_group_bytes"]>64<<20
            or receipt["sources"]["original_cohort_owner"]["original_final_sha256"]
                !=cohort_bound["original_final_sha256"]
            or capacity_protocol["fixed_case"]!=p["fixed_capacity_case"]):
        raise ValueError("actual original fixed-world capacity prerequisite differs")
    for key,value in p["capacity_original_work"].items():
        if result["original_work_delta"][key]!=value:raise ValueError("original capacity call ledger")
    for name in ("paired_world","paired_retention","world_journal","frame_groups"):
        if capacity_protocol["research_dependencies"][name]["sha256"]!=cloud["files"][name+".py"]["sha256"]:
            raise ValueError("physical writer/numeric evaluator changed after capacity observation")
    return result
