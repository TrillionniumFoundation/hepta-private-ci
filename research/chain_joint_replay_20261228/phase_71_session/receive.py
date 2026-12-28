"""Fresh OS process. Read-only native v2 receiver. The binary result pipe is private to caller.py."""
from pathlib import Path
import io, json, os, resource, sys, time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checks import (CODE,REBUILT,INBOX,MANIFEST,sha,enc,require,environment,source_pins,
                    base_observation,storage_observation,safe_failure)

phase="preflight"
def main():
    global phase
    start=time.perf_counter()
    environment()
    tree=source_pins()
    base=base_observation()
    inbox=storage_observation()
    phase="expectations"
    control=sys.stdin.buffer.readline(65537)
    require(1<len(control)<65537 and control.endswith(b"\n"),"expectation_frame")
    expected=json.loads(control)
    require(set(expected)=={"expected_marker_sha256","expected_binding","expected_next_event_index"}
            and control==enc(expected)+b"\n","control_fields")
    require(expected["expected_next_event_index"]==3 and expected["expected_binding"]["generation"]==8
            and expected["expected_binding"]["base_manifest_sha256"]==MANIFEST,"checkpoint_generation")
    events=sys.stdin.buffer.read(513)
    require(len(events)==512,"four_trial_events")
    phase="load_modules"
    sys.path.insert(0,str(CODE))
    from tools.hcsn.direct_stem_20261227.session_replay_v1_2 import configure
    from tools.hcsn.editing_continuation_20261228 import session_v2 as native
    import numpy as np
    configure()
    require(native.HERE==CODE/"tools"/"hcsn"/"editing_continuation_20261228" and
            native.LocalSession.__module__==native.__name__,"original_reader")
    require(not native.WORK,"no_prior_session_in_worker")
    values=np.frombuffer(events,dtype="<f4").reshape(1,4,32).copy()
    phase="native_resume"
    session=native.LocalSession.resume(REBUILT,INBOX,**expected)
    before=session.inspect()
    before_seconds=time.perf_counter()-start
    load=session.load_receipt
    require(load["artifact_all_bytes_verified"] is True and load["manifest_sha256"]==MANIFEST and
            Path(load["checkpoint"])==REBUILT and load["assigned_scalars"]==100824092 and
            load["parameter_tensors"]==208 and load["unassigned_parameters"]==0 and
            load["device"]=="cpu" and load["dtype"]=="float32" and not load["gradients_enabled"],"native_rebuilt_base")
    require(before["binding"]==expected["expected_binding"] and before["cursor"]==3 and
            before["ledger"]["forward_events"]==0 and before["ledger"]["checkpoint_loads"]==1,"restored_pre_advance")
    phase="native_advance"
    suffix=session.advance(values)
    after=session.inspect()
    finished=time.perf_counter()-start
    require(after["binding"]==before["binding"] and before["identity"]==after["identity"] and
            after["cursor"]==7 and len(suffix)==10,"post_advance")
    require(suffix["b"].tobytes()==after["b"].tobytes() and
            suffix["ready"].tobytes()==after["ready"].tobytes(),"return_ledger")
    work=dict(native.WORK)
    ledger=after["ledger"]
    require(ledger["forward_events"]==work["forward_event_attempts"]==4 and
            ledger["checkpoint_loads"]==work["checkpoint_load_attempts"]==1 and
            ledger["patch_validations"]==work["patch_validation_attempts"]==1 and
            ledger["snapshot_writes"]==work.get("snapshot_write_attempts",0)==0 and
            work["model_fingerprint_bytes"]==work["model_fingerprint_passes"]*403296368,"work_counts")
    phase="byte_return"
    out=io.BytesIO()
    np.savez(out,**suffix)
    response=out.getvalue()
    require(0<len(response)<1_000_000,"bounded_response")
    require(tree==source_pins() and base==base_observation() and inbox==storage_observation(),"post_inputs")
    report=dict(status="resumed",time_to_inspect_s=before_seconds,time_through_advance_s=finished,
        maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        cursor=[before["cursor"],after["cursor"]],generation=before["binding"]["generation"],
        one_rebuilt_checkpoint=True,all_bytes_verified=load["artifact_all_bytes_verified"],
        parameter_tensors=load["parameter_tensors"],assigned_scalars=load["assigned_scalars"],
        cpu=True,control_sha256=sha(control),control_bytes=len(control),event_bytes=len(events),
        event_sha256=sha(events),packet_sha256=inbox,base_observation_sha256=base,source_pinset_sha256=tree,
        session_identity_sha256=sha(enc(before["identity"])),
        live_state_sha256=[sha(before[k].tobytes()) for k in ("b","ready")],
        forward_events_before=before["ledger"]["forward_events"],work=work,
        arrays=len(suffix),returned_bytes=len(response),returned_sha256=sha(response),
        inputs_unchanged=True,distinct_process_from_caller=os.getpid()!=os.getppid())
    return enc(report)+b"\n"+response

if __name__=="__main__":
    try:
        frame=main()
    except Exception as e:
        safe_failure(e,phase)
        raise SystemExit(1)
    sys.stdout.buffer.write(frame)
    sys.stdout.buffer.flush()
