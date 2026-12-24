"""Byte-only sealing after root has observed actual outer H terminal and both EOFs."""
import fcntl
import json
import os
from pathlib import Path
import sys
from control_common import (BASE,ROOT,OWN,need,identity,read_json,public_terminal,
                           source_and_auth,locks,PROFILE_SHA,START,CPU_START)
from profile_gate import verify_saved_profiles


def main():
    need(len(sys.argv)==2 and sys.argv[1] == "state_id","SEAL_STAGE")
    stage=sys.argv[1]
    auth,source_sha,config,manifest,prepared,bp,isolation,helpers=source_and_auth("build_"+stage)
    seal=read_json(BASE/("SEAL_AUTHORIZATION_"+stage+".json"))
    need(set(seal)=={"schema","parent_authorized","stage","source_manifest_sha256",
        "published_source_commits","actual_outer_h","actual_executable_and_args","build_result"},
        "PUBLIC_SEAL_AUTHORIZATION_FIELDS")
    need(seal["schema"]=="hepta.native-build-readback.seal-authorization.v1"
         and seal["parent_authorized"] is True and seal["stage"]==stage
         and seal["source_manifest_sha256"]==source_sha
         and seal["published_source_commits"],"ROOT_ACTUAL_SEAL_AUTHORIZATION")
    actual_h=seal["actual_outer_h"]
    public_terminal(actual_h)
    fixed_request=next(row["request"] for row in read_json(BASE/"REQUESTS.json")["requests"]
                       if row["phase"]=="build_state_id")
    need(actual_h["phase"]=="build_state_id"
         and actual_h["idempotency_key"]==fixed_request["idempotency_key"]
         and actual_h["result"]==seal["build_result"],"ACTUAL_BUILD_H_BINDING")
    expected=[("/usr/bin/python3"),"-B",str(BASE/"source/build.py"),stage]
    need(seal["actual_executable_and_args"]==expected,"ACTUAL_BUILD_REQUEST")
    fd=os.open(ROOT/"OWNER.lock",os.O_RDWR|os.O_CREAT,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        isolation.restrict_to(ROOT)
        guard=bp.Guard(ROOT,25)
        guard.start,guard.cpu,guard.last_scan=START,CPU_START,START
        guard.check()
        result_path=OWN/("build_"+stage)/"RESULT.json"
        need(seal["build_result"]["path"]==str(result_path),"BUILD_RESULT_PATH")
        result=read_json(result_path,seal["build_result"])
        need(result["succeeded"] is True and result["failure"] is None
             and result["controller_source_sha256"]==source_sha,"ACTUAL_BUILD_RESULT")
        verify_saved_profiles(result)
        expected_names=["git_head_before","git_status_before","cargo_build","git_head_after","git_status_after"]
        need([r["name"] for r in result["actual_commands"]]==expected_names,"ACTUAL_BUILD_COMMAND_SET")
        for command in result["actual_commands"]:
            need(command["succeeded"] is True and command["complete_double_eof"] is True
                 and command["returncode"]==0 and command["final_postcondition"]["passed"] is True
                 and command["timed_out"] is False,"ACTUAL_BUILD_COMMAND")
            for stream in command["streams"].values():
                current=identity(Path(stream["path"]))
                need(stream["eof"] and not stream["truncated"] and stream["seen"]==stream["stored"]
                     and current["bytes"]==stream["bytes"] and current["sha256"]==stream["sha256"],"BUILD_LOG_READBACK")
        evidence=result["evidence"]
        need(evidence["native_before"]==evidence["native_after"]==helpers.native_snapshot(config),"NATIVE_POST_BUILD")
        need(evidence["locks_before"]==evidence["locks_after"]==locks(config),"LOCK_POST_BUILD")
        helpers.owned_sources(ROOT,config,manifest,prepared)
        candidate=result["compile_receipt_pending_outer_h"]
        need(candidate["schema"]=="hepta.native-readback.compile-receipt.pending.v1","PENDING_RECEIPT")
        binary=Path(candidate["binary_path"])
        need(identity(binary)==evidence["binary"] and evidence["binary"]["sha256"]==candidate["binary_sha256"],"BINARY_POST_BUILD")
        need(candidate["profile_manifest_sha256"]==PROFILE_SHA
             and candidate["profile_sources_unchanged"] is True,"COMPILED_PROFILE")
        guard.scan()
        guard.check()
        receipt=dict(candidate)
        receipt.update(schema="hepta.native-readback.compile-receipt.v1",
                       actual_outer_h=actual_h,build_result=identity(result_path),
                       actual_executable_and_args=expected,seal_authorization_sha256=identity(
                           BASE/("SEAL_AUTHORIZATION_"+stage+".json"))["sha256"])
        receipt["sealing_usage"]=guard.snapshot()
        item=bp.write_json(OWN/("COMPILE_RECEIPT_"+stage+".json"),receipt)
        print(json.dumps(item,sort_keys=True),flush=True)
        guard.check()
    finally:
        os.close(fd)
    return 0


if __name__=="__main__":
    sys.exit(main())
