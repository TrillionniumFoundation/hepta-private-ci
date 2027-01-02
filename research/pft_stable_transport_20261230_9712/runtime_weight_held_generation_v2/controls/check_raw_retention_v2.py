"""Ten additional raw-retention controls; separate from the unchanged 24 controls.

Real Sink/PipeOwner/files/artifact store; process identity and cleanup are explicit
doubles. No child, helper, ELF, geometry or model is invoked.
"""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    worker, output = Path(args.worker_root), Path(args.output)
    if not worker.is_absolute() or worker.resolve(strict=True) != worker:
        raise RuntimeError("CANONICAL_WORKER_SOURCE")
    os.umask(0o077)
    output.mkdir(mode=0o700, exist_ok=False)
    sys.path.insert(0, str(worker))
    def audit(event, args):
        if event.startswith("socket.") or event in ("subprocess.Popen", "os.system",
                "os.fork", "os.forkpty", "os.exec", "os.posix_spawn"):
            raise RuntimeError("NO_CHILD_OR_NETWORK_IN_RAW_CONTROLS")
    sys.addaudithook(audit)
    from weight_runtime import pythia_held_wire as wire
    from weight_runtime import pythia_held_io as io_module
    from weight_runtime import pythia_held_router as router_module
    from weight_runtime.artifacts import ArtifactStore
    from weight_runtime.errors import WeightError
    report = {"schema":"pft.held-raw-retention-controls.v2", "status":"entered",
        "original_24_controls_executed_here":False, "planned":10, "controls":[],
        "assertions":0, "process_launches":0, "helper_calls":0, "ELF_calls":0,
        "model_calls":0, "geometry_queries":0, "cleanup_double_calls":0,
        "wait4_observations":0, "errors":[],
        "scope":"Actual files, Sink, PipeOwner capture, abort and ArtifactStore; synthetic terminal records"}
    def check(value, label):
        report["assertions"] += 1
        if report["assertions"] > 256 or not value:
            raise AssertionError(label)

    cases = [
        ("complete_known_negative_terminal",True,True,True),
        ("stdout_overflow",False,True,False),
        ("stdout_partial_write_error",False,True,False),
        ("stdin_partial_write_error",False,True,False),
        ("stdin_fsync_error_sticky",False,True,False),
        ("cleanup_reported_error",False,True,False),
        ("cleanup_raised_error",False,True,False),
        ("output_eof_missing",False,True,False),
        ("no_handle_unknown",False,True,False),
        ("raw_inventory_refusal",False,False,True)]
    try:
        for name, expected_raw, expected_inventory, expected_streams in cases:
            row = {"name":name, "pass":False, "expected_raw_complete":expected_raw,
                   "expected_file_inventory_complete":expected_inventory,
                   "expected_stream_capture_complete":expected_streams,
                   "faults_observed":[], "synthetic_process_identity":True}
            report["controls"].append(row)
            case_root = output/name
            case_root.mkdir(mode=0o700)
            raw_root = case_root/"raw"
            raw_root.mkdir(mode=0o700)
            store = ArtifactStore(case_root/"artifacts",1<<20,4<<20)
            r = object.__new__(router_module.PersistentIndexedRouter)
            r.state,r.poisoned,r.closed,r.accepted="live",False,False,False
            r.records,r.snapshots,r.io=[],[],{}
            r.binding_id,r.generation,r.lock_fd="3"*64,"2",None
            r.root,r.store,r.process,r.pipe=raw_root,store,None,None
            r.finish_record=None
            r.process_record={"start_attempted":True,"handle_returned":True,
                "primary_terminal_received":True,"primary_exit_code":1,
                "terminal_unknown":False,"owned_tree_empty":True,
                "complete_owned_cost_available":True,"cleanup_errors":[],
                "wait4":[], "synthetic_terminal_record":True}
            extra_fds=[]
            original_cleanup=router_module.owned.cleanup
            primary=None
            def fake_cleanup(record, process, seconds=5):
                report["cleanup_double_calls"]+=1
                if name in ("cleanup_reported_error","cleanup_raised_error"):
                    record["cleanup_errors"].append({"type":"InjectedCleanupError"})
                    record["complete_owned_cost_available"]=False
                if name=="cleanup_raised_error":
                    raise OSError(errno.EIO,"injected cleanup failure")
            try:
                if name=="no_handle_unknown":
                    r.process_record.update(handle_returned=False,primary_terminal_received=False,
                        primary_exit_code=None,terminal_unknown=True,complete_owned_cost_available=False)
                else:
                    ir,iw=os.pipe()
                    or_,ow=os.pipe()
                    er,ew=os.pipe()
                    extra_fds=[ir,ow,ew]
                    process=SimpleNamespace(stdin=os.fdopen(iw,"wb",buffering=0),
                        stdout=os.fdopen(or_,"rb",buffering=0),
                        stderr=os.fdopen(er,"rb",buffering=0))
                    r.process=process
                    r.pipe=io_module.PipeOwner(process,raw_root,r.io,r.process_record)
                    pipe=r.pipe
                    stdin=pipe.sinks["stdin"]
                    if name=="stdin_partial_write_error":
                        original_write=wire.os.write
                        calls=[0]
                        def partial_write(fd, data):
                            if fd==stdin.fd:
                                calls[0]+=1
                                if calls[0]==1:
                                    return original_write(fd,data[:1])
                                raise OSError(errno.EIO,"injected stdin partial write")
                            return original_write(fd,data)
                        wire.os.write=partial_write
                        try:
                            stdin.append(b"intent")
                            raise AssertionError("MISSING_STDIN_WRITE_FAULT")
                        except OSError as exc:
                            primary=exc
                            row["faults_observed"].append({"stage":"stdin_append","errno":exc.errno})
                        finally:
                            wire.os.write=original_write
                    else:
                        stdin.append(b"intent")
                    if name=="stdin_fsync_error_sticky":
                        original_fsync=wire.os.fsync
                        def fail_sync(fd):
                            if fd==stdin.fd:
                                raise OSError(errno.EIO,"injected stdin fsync failure")
                            return original_fsync(fd)
                        wire.os.fsync=fail_sync
                        try:
                            stdin.sync()
                            raise AssertionError("MISSING_STDIN_FSYNC_FAULT")
                        except OSError as exc:
                            primary=exc
                            row["faults_observed"].append({"stage":"stdin_sync","errno":exc.errno})
                        finally:
                            wire.os.fsync=original_fsync
                    else:
                        stdin.sync()
                    if name=="stdout_overflow":
                        pipe.sinks["stdout"].cap=2
                    os.write(ow,b"ABC")
                    os.write(ew,b"err")
                    if name!="output_eof_missing":
                        os.close(ow); extra_fds.remove(ow)
                    os.close(ew); extra_fds.remove(ew)
                    original_write=wire.os.write
                    calls=[0]
                    stdout=pipe.sinks["stdout"]
                    def output_partial_write(fd,data):
                        if fd==stdout.fd:
                            calls[0]+=1
                            if calls[0]==1:
                                return original_write(fd,data[:1])
                            raise OSError(errno.EIO,"injected stdout partial write")
                        return original_write(fd,data)
                    if name=="stdout_partial_write_error":
                        wire.os.write=output_partial_write
                    try:
                        pipe.pump(time.monotonic()+1)
                        if name in ("stdout_overflow","stdout_partial_write_error"):
                            raise AssertionError("MISSING_STDOUT_FAULT")
                    except (OSError,WeightError) as exc:
                        if name not in ("stdout_overflow","stdout_partial_write_error"):
                            raise
                        primary=exc
                        row["faults_observed"].append({"stage":"stdout_pump",
                            "errno":getattr(exc,"errno",None),"code":getattr(exc,"code",None)})
                    finally:
                        wire.os.write=original_write
                    if name=="output_eof_missing":
                        original_finish=pipe.finish_capture
                        def zero_budget_finish(_deadline):
                            return original_finish(time.monotonic()-1)
                        pipe.finish_capture=zero_budget_finish
                        row["injection"]="Only this control passes an expired capture deadline; production budget unchanged"
                    if name=="raw_inventory_refusal":
                        bad=raw_root/"unexpected-mode.txt"
                        bad.write_bytes(b"literal retained counterexample")
                        bad.chmod(0o644)
                router_module.owned.cleanup=fake_cleanup
                result=r.abort("synthetic_raw_retention_control",primary)
                row["abort_result"]=result
                check(result["accepted_queries"]==0 and result["retry_allowed"] is False,
                      name+":never_accept_or_retry")
                check(r.state=="aborted" and r.poisoned and r.closed,
                      name+":terminal_abort_state")
                check(result["raw_retention_complete"] is expected_raw,name+":raw_complete")
                check(result["observed_file_inventory_complete"] is expected_inventory,
                      name+":file_inventory")
                check(result["stream_capture_complete"] is expected_streams,name+":stream_capture")
                if expected_inventory:
                    check(result["raw"]["complete"] is expected_raw and
                          result["raw"]["observed_file_inventory_complete"] is True,
                          name+":raw_record_flags")
                else:
                    check("retention_error" in result and "raw" not in result,
                          name+":retention_error_preserved")
                capture=result["capture"]
                for sink_name,sink_identity in capture["sinks"].items():
                    data=(raw_root/sink_identity["file"]).read_bytes()
                    check(len(data)==sink_identity["bytes"] and
                          hashlib.sha256(data).hexdigest()==sink_identity["sha256"],
                          name+":"+sink_name+":complete_saved_prefix_identity")
                if name=="complete_known_negative_terminal":
                    check(result["termination_confirmed"] is True and
                          r.process_record["primary_exit_code"]==1 and
                          capture["read_counts"]=={"stdout":3,"stderr":3},
                          name+":raw_complete_is_not_scientific_acceptance")
                if name=="stdout_overflow":
                    check(capture["sinks"]["stdout"]["bytes"]==2 and
                          capture["read_counts"]["stdout"]==3 and
                          bool(capture["capture_errors"]) and bool(r.io["overflows"]),
                          name+":uncaptured_tail_retained_as_failure")
                if name in ("stdout_partial_write_error","stdin_partial_write_error"):
                    side="stdout" if name.startswith("stdout") else "stdin"
                    check(capture["sinks"][side]["bytes"]==1 and
                          capture["sinks"][side]["all_observed_bytes_retained"] is False and
                          r.io["sink_append_failed"]>=1,name+":sticky_partial_write_failure")
                if name=="stdin_fsync_error_sticky":
                    check(capture["sinks"]["stdin"]["all_observed_bytes_retained"] is False and
                          r.io["sink_fsync_failed"]==1,name+":later_sync_does_not_erase_fault")
                if name.startswith("cleanup_"):
                    check(bool(capture["owned_cleanup_errors"]),name+":cleanup_errors_preserved")
                if name=="cleanup_raised_error":
                    check(bool(capture["abort_cleanup_errors"]),name+":raised_cleanup_preserved")
                if name=="output_eof_missing":
                    check("stdout" not in capture["output_eof_observed"] and
                          capture["capture_finished"] is False,name+":eof_refusal")
                if name=="no_handle_unknown":
                    check(result["terminal_unknown"] is True and
                          result["raw"]["live_process_may_append"] is True and
                          capture["pipe_owner_created"] is False,name+":unknown_stays_unknown")
                row["pass"]=True
            finally:
                router_module.owned.cleanup=original_cleanup
                if r.pipe is not None:
                    r.pipe.close()
                for fd in extra_fds:
                    os.close(fd)
        check(len(report["controls"])==10 and all(x["pass"] for x in report["controls"]),
              "EXACT_NEW_TEN_ROSTER")
        check(not any(k=="torch" or k=="transformers" or k=="hepta" or
                      k.startswith(("torch.","transformers.","hepta."))
                      for k in sys.modules),"NO_MODEL_OR_HELPER_IMPORT")
        report.update(status="raw_retention_controls_passed",passed=10)
    except BaseException as exc:
        report["status"]="raw_retention_controls_failed"
        report["errors"].append({"type":type(exc).__name__,"message":str(exc),
                                "traceback":traceback.format_exc()})
    raw=json.dumps(report,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n"
    if len(raw)>1<<20:
        raise RuntimeError("RAW_CONTROL_RESULT_CAP")
    with (output/"RAW_RETENTION_CONTROLS.json").open("xb") as stream:
        if stream.write(raw)!=len(raw):
            raise RuntimeError("RAW_CONTROL_SHORT_WRITE")
        stream.flush();os.fsync(stream.fileno())
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    return 0 if report["status"]=="raw_retention_controls_passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
