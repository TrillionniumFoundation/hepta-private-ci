"""Read-only official CPU600 observations; no routing, allocation or execution API."""
import os
from pathlib import Path
import jp_role_io as I

PROFILE="private-ml-cpu600-as16g-art96m-v1"
PROCESS_PROFILE={"name":"private-cpu-process-600-as16g-v1","wall_seconds":600,
 "cpu_soft_seconds":550,"cpu_hard_seconds":560,"address_space_bytes":16<<30,
 "file_bytes":4<<20,"nofile":64,"core_bytes":0,"nice":15,"affinity_count":1,
 "scope":"scientific-child-process","cgroup_enforced":False,"aggregate_memory_or_CPU_quota_claimed":False}


def observe(work,source_root,plan,carrier_raw,plan_raw):
    private=I.canonical(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    I.need(private.parent==work.parent and {p.name for p in private.iterdir()}==
           {"CARRIER_SOURCE.zip","ROOT_PLAN.json"},"Exactly two official private inputs")
    att_path=I.canonical(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    I.need(att_path==work/"hepta-input-attestation.json","Official attestation path")
    att_raw,att_token=I.read(att_path,65536)
    res_raw,res_token=I.read(work/"hepta-process-resources.json",65536)
    entry_path=work/"main.py"
    # Official launchers may choose a different entry filename. The bootstrap
    # passes the real file path via this private in-process environment value.
    entry_path=I.canonical(os.environ["NDU_JOINT_VERIFIED_ENTRY"])
    own_raw,own_token=I.read(entry_path,256<<10)
    I.need(own_raw==I.read(source_root/"COLAB_ENTRY.py",256<<10)[0]
           and I.same(I.pin(own_raw),plan["entry"]),"Actual official entry equals frozen bytes")
    att,res=I.parse(att_raw),I.parse(res_raw)
    expected_files=sorted([{"name":"CARRIER_SOURCE.zip",**I.pin(carrier_raw)},
                           {"name":"ROOT_PLAN.json",**I.pin(plan_raw)}],key=lambda x:x["name"])
    I.need(att["schema"]=="hepta-colab-private-input-attestation-cpu600-v1"
           and att["router_binding"]["task_id"]==I.TASK
           and att["router_binding"]["account_identity_sha256"]=="ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01"
           and att["all_file_bytes_verified_before_child"] is True
           and att["all_file_bytes_unchanged_after_child"] is None
           and I.same(sorted(att["files"],key=lambda x:x["name"]),expected_files)
           and I.same(att["total_bytes"],len(carrier_raw)+len(plan_raw))
           and att["input_root"]==str(private),"Complete official private input identity")
    I.need(res["schema"]=="hepta-colab-private-process-resource-cpu600-v1"
           and I.same(res["profile"],PROCESS_PROFILE) and res["cgroup_enforced"] is False
           and res["code_sha256"]==I.pin(own_raw)["sha256"]
           and all(I.same(att[k],res["identity"][k]) for k in
                   ("job_id","payload_sha256","endpoint","kernel_id","session_id")),
           "Actual official resource/input owner join")
    bounds={"CPU":(550,560),"AS":(16<<30,16<<30),"FSIZE":(4<<20,4<<20),"NOFILE":(64,64),"CORE":(0,0)}
    I.need(set(res["actual_rlimits"])==set(bounds),"All platform rlimits")
    for key,cap in bounds.items():
        value=res["actual_rlimits"][key]
        I.need(type(value) is list and len(value)==2 and
               all(type(x) is int and 0<=x<=y for x,y in zip(value,cap)),"Typed platform limits")
    I.need(type(res["nice"]) is int and res["nice"]>=15 and
           type(res["affinity"]) is list and len(res["affinity"])==1 and
           type(res["affinity"][0]) is int and res["affinity"][0]>=0,"One CPU platform observation")
    return {"schema":"ndu.q4.joint-platform-observation.v1","entry":{"path":str(entry_path),"pin":I.pin(own_raw),"token":own_token},
            "input_attestation":{"pin":I.pin(att_raw),"token":att_token,"original":att},
            "process_resources":{"pin":I.pin(res_raw),"token":res_token,"original":res},
            "platform_full_lifecycle_and_release_still_required":True}
