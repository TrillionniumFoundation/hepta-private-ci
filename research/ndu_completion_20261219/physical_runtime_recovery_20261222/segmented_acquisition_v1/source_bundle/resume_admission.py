"""Only the fixed closed failed stage and fixed original artifact plan may be resumed."""
import json
from pathlib import Path
import resume_common as c


def admit(mode,manifest_sha,auth_sha,manifest_raw,originals,result):
    def read(path,pin,cap=2<<20):
        raw=c.read_small(path,pin,cap)
        originals.append((path,pin))
        return raw
    manifest_pin=dict(bytes=len(manifest_raw),sha256=manifest_sha)
    manifest=json.loads(read(c.SOURCE/"SOURCE_MANIFEST.json",manifest_pin,65536))
    c.need(manifest["schema"]=="hepta.e96.segmented-runtime-acquisition-source.v1"
           and len(manifest["files"])<=16 and sum(v["bytes"] for v in manifest["files"].values())<=256<<10,
           "bounded_exact_source_manifest")
    for name,pin in manifest["files"].items():
        c.need(Path(name).name==name,"source_leaf")
        read(c.SOURCE/name,pin)
    auth_path=c.ROOT/("SEGMENT_"+mode.upper()+"_AUTHORIZATION.json")
    auth_pin=dict(bytes=auth_path.lstat().st_size,sha256=auth_sha)
    auth=json.loads(read(auth_path,auth_pin,65536))
    c.need(auth["schema"]=="hepta.e96.segmented-runtime-acquisition-authorization.v1"
           and auth["mode"]==mode and auth["source_manifest_sha256"]==manifest_sha
           and auth["owned_output"]==str(c.OUTPUT) and auth["authorization_is_actual"] is True,
           "actual_new_unique_stage_authorization")
    c.exact_H(auth["failed_archive_H"],1)
    c.need(auth["failed_archive_H"]==c.FAILED_H and auth["failed_archive_files"]==c.FAILED_FILES,
           "same_preserved_failed_H")
    old={}
    for name,pin in c.FAILED_FILES.items():
        old[name]=json.loads(read(c.ROOT/"archives_v1"/name,pin))
    plan=json.loads(read(c.PARENT/"ARTIFACT_PLAN.json",c.PLAN_PIN))
    lock=json.loads(read(c.ROOT/"metadata_v1/DEPENDENCY_LOCK.json",c.METADATA_FILES["DEPENDENCY_LOCK.json"]))
    failed=old["RESULT.json"]; mf=old["MANIFEST.json"]; torch=plan["torch"]
    c.need(set(mf)=={"RESULT.json",torch["filename"]} and mf["RESULT.json"]==c.FAILED_FILES["RESULT.json"]
           and mf[torch["filename"]]==c.PARTIAL_PIN,"failed_partial_exact_inventory")
    c.need(failed["passed"] is False and failed["first_error"]["type"]=="TimeoutError"
           and failed["first_error"]["message"]=="archive_work_deadline"
           and failed["source_manifest"]==dict(bytes=954,
                sha256="7e94da104581896041e8419e909764fe5a7f21519751a0a3d8ee5c0581234f5b")
           and failed["metadata_H"]==c.METADATA_H and failed["metadata_files"]==c.METADATA_FILES,
           "preserved_original_failure_and_sources")
    events=failed["observed"]["HTTP_events"]
    c.need(len(events)==4 and failed["observed"]["HTTP_completed"]==3
           and failed["observed"]["HTTP_returned_bytes"]==28901376,"original_network_costs")
    for i in range(3):
        section=torch["ranges"][i]; event=events[i]
        c.need(event["completed"] is True and event["returned_bytes"]==section["bytes"]
               and event["sha256"]==section["sha256"]
               and event["range"]==[section["first"],section["last"]],"three_closed_original_ranges")
    c.need(events[3]["completed"] is False and events[3]["returned_bytes"]==3735552
           and events[3]["range"]==[128974848,137363455],"one_unverified_partial_range")
    c.need(lock["schema"]=="hepta.e96.runtime-fixed-wheel-lock.v1" and len(lock["wheels"])==9
           and len(plan["dependencies"])==9,"same_nine_dependencies")
    for wanted,actual in zip(plan["dependencies"],lock["wheels"]):
        c.need(all(wanted[k]==actual[k] for k in ("name","version","filename")),"same_fixed_versions")
    interpreter=plan["interpreter"]
    c.hash_file(Path(interpreter["path"]),interpreter)
    originals.append((Path(interpreter["path"]),interpreter))
    result.update(schema="hepta.e96.segmented-runtime-"+("complete" if mode=="complete" else "range")+".v1",
        passed=False,first_error=None,cleanup_errors=[],models=0,AD=0,LP=0,installs=0,
        mode=mode,source_manifest=manifest_pin,authorization=dict(path=str(auth_path),**auth_pin),
        preserved_failed_H=c.FAILED_H,preserved_failed_files=c.FAILED_FILES,partial_pin=c.PARTIAL_PIN,
        historical_HTTP_returned_bytes=failed["observed"]["HTTP_returned_bytes"],
        metadata_H=c.METADATA_H,metadata_files=c.METADATA_FILES)
    return auth,plan,lock

def prior_ranges(auth,required,plan,manifest_sha,originals):
    rows=auth["segments"]
    c.need(type(rows) is list and [v["index"] for v in rows]==required,"exact_required_range_receipts")
    result={}
    for row in rows:
        i=row["index"]; section=plan["torch"]["ranges"][i]
        c.exact_H(row["H"])
        root=c.ROOT/"archives_resume_v1/segments"/("r"+format(i,"02d"))
        c.need(set(row["files"])=={"RESULT.json","MANIFEST.json"},"two_range_metadata_pins")
        saved={}
        for name,pin in row["files"].items():
            saved[name]=json.loads(c.read_small(root/name,pin))
            originals.append((root/name,pin))
        previous=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
        filename="torch-range"+format(i,"02d")+".bin"
        expected={k:section[k] for k in ("bytes","sha256")}
        c.need(set(mf)=={"RESULT.json",filename}
               and mf["RESULT.json"]==row["files"]["RESULT.json"] and mf[filename]==expected,
               "complete_original_range_inventory")
        c.need(previous["schema"]=="hepta.e96.segmented-runtime-range.v1"
               and previous["mode"]=="r"+format(i,"02d") and previous["passed"] is True
               and previous["first_error"] is None and not previous["cleanup_errors"]
               and not previous["observed"]["cleanup_errors"]
               and previous["source_manifest"]["sha256"]==manifest_sha
               and previous["segment"]==section and previous["full_original_range_SHA_verified"] is True
               and previous["observed"]["HTTP_attempted"]==previous["observed"]["HTTP_completed"]==1,
               "actual_closed_original_range")
        result[i]=dict(path=str(root/filename),**expected,H=row["H"],files=row["files"])
    return result


def owned_usage():
    size=0; count=0
    def error(exc):
        raise exc
    for directory,dirs,files in c.os.walk(c.ROOT,followlinks=False,onerror=error):
        for name in dirs+files:
            path=Path(directory)/name; st=path.lstat()
            c.need(not c.stat.S_ISLNK(st.st_mode),"ordinary_recovery_tree")
            count+=1; c.need(count<=65536,"recovery_tree_entries")
            if c.stat.S_ISREG(st.st_mode):
                size+=st.st_size
            else:
                c.need(c.stat.S_ISDIR(st.st_mode),"regular_files_and_directories_only")
            c.need(size<=4<<30,"recovery_root_four_GiB")
            c.checkpoint()
    return dict(bytes=size,entries=count)
