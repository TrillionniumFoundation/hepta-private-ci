"""Durably seal one supplied-cohort entropy draw and every schedule before graphs."""
import hashlib
import json
import os
from pathlib import Path
import traceback
import upper_cohort as U
import upper_schedule as S

CAP=4<<20


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def save(path,raw,work,budget):
    work["artifact_writes_attempted"]=work.get("artifact_writes_attempted",0)+1;budget()
    if type(raw) is not bytes or len(raw)>CAP:raise ValueError("bounded complete schedule artifact")
    with Path(path).open("xb") as f:
        view=memoryview(raw)
        while view:
            count=f.write(view)
            if not count:raise OSError("short schedule artifact write")
            work["artifact_bytes_written"]=work.get("artifact_bytes_written",0)+count;view=view[count:]
        f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if Path(path).read_bytes()!=raw:raise ValueError("complete durable artifact readback")
    work["artifact_bytes_verified"]=work.get("artifact_bytes_verified",0)+len(raw)
    work["artifact_writes_completed"]=work.get("artifact_writes_completed",0)+1
    budget();return pin(raw)


def seal(root,history_raw,history_pin,cohort_sha256,schedule_fields,identity,work,budget=lambda:None):
    """A conditional byte helper; the caller authenticates all original owner evidence."""
    root=Path(root);rows=[];entropy=None;stage="INTENT";result=None;claimed=False
    if type(work) is not dict or work:raise ValueError("fresh single-attempt work ledger")
    keys={"controller_request_sha256","protocol_sha256","scientific_protocol_sha256"}
    if set(identity)!=keys:raise ValueError("exact original controller identity fields")
    for key in sorted(keys):
        if not S.hex_sha(identity[key]):raise ValueError("complete original source/controller identity")
    if not S.hex_sha(cohort_sha256):raise ValueError("complete cohort identity")
    history=U.decode(U.bound(history_raw,history_pin,work,budget,"4276 history",1<<20))
    if (type(history) is not list or len(history)!=4276 or history!=sorted(set(history))
            or any(not S.hex_sha(v) for v in history)):
        raise ValueError("complete sorted4276 history before entropy")
    try:
        intent=dict(schema="hepta-fixed-upper-draw-intent-v1",**identity,cohort_sha256=cohort_sha256,
            history=history_pin,entropy_bytes=65536,schedules=2048,automatic_retry=False)
        save(root/"DRAW_INTENT.json",U.canonical(intent)+b"\n",work,budget);claimed=True
        stage="ONE_ENTROPY_CALL";work["entropy_calls_attempted"]=1;budget()
        entropy=os.urandom(65536)
        work["entropy_calls_completed"]=1;work["entropy_bytes_returned"]=len(entropy)
        if len(entropy)!=65536:raise ValueError("complete original one-call entropy length")
        entropy_pin=save(root/"ENTROPY.bin",entropy,work,budget)
        stage="ALL_SCHEDULES"
        expansion,table=S.build_table(entropy,history_raw,history_pin,cohort_sha256,schedule_fields,rows,work,budget)
        worlds_pin=save(root/"WORLDS_FROZEN.json",table,work,budget)
        partitions=[]
        for i,part in enumerate(expansion["partitions"]):
            raw=U.canonical(rows[i*512:(i+1)*512])+b"\n"
            block=entropy[i*16384:(i+1)*16384]
            actual=save(root/("PARTITION_"+str(i)+".json"),raw,work,budget)
            seeds=save(root/("SEEDS_"+str(i)+".bin"),block,work,budget)
            if (actual!=dict(bytes=part["schedule_rows_bytes"],sha256=part["schedule_rows_sha256"])
                    or seeds!=dict(bytes=part["seed_table_bytes"],sha256=part["seed_table_sha256"])):
                raise ValueError("actual complete partition differs from expansion")
            partitions.append(dict(part))
        stage="FINAL_SEAL"
        result=dict(schema="hepta-fixed-upper-owned-draw-seal-v1",**identity,
            cohort_sha256=cohort_sha256,history_sha256=history_pin["sha256"],entropy=entropy_pin,
            worlds=worlds_pin,partitions=partitions,expansion=expansion,work_before_seal=dict(work),
            all_schedules_durably_sealed=True,entropy_draws=1,graph_builds=0,model_forwards=0,
            candidate_changes=0,automatic_retry=False,
            original_external_owner_terminal_required=True,statistical_qualification=False)
        save(root/"DRAW_SEAL.json",U.canonical(result)+b"\n",work,budget)
        work["draws_durably_sealed"]=1;budget();return result
    except BaseException:
        if not claimed:raise
        # Keep completed and partial schedules even if the draw or a later file failed.
        failure=dict(schema="hepta-fixed-upper-draw-failure-v1",stage=stage,error=traceback.format_exc(),
            rows_returned=len(rows),entropy_returned=entropy is not None,
            work=dict(work),automatic_retry=False,eligibility=False)
        try:save(root/"SCHEDULE_PREFIX.json",U.canonical(rows)+b"\n",work,lambda:None)
        except BaseException:failure["prefix_save_unknown"]=True
        try:save(root/"DRAW_FAILURE.json",U.canonical(failure)+b"\n",work,lambda:None)
        except BaseException:work["failure_record_unknown"]=1
        raise
