"""Bounded final retention; unknown threads never acquire shared state locks."""
from pathlib import Path
import time
import traceback

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from .live_accounting import readout_prefixes, worker_prefixes
from .live_views import publication_counts
from ..io_bound import MAX_BINARY, MAX_CONTROL, publish_json, read_bounded, write_new
from ..records import decoded, digest


def finish(control):
    if control.unresolved_threads:
        result = dict(case=control.case["id"], completion_unknown=True,
            unresolved_threads=control.unresolved_threads, counters=None,
            actual_readout_accounting=None, actual_host_accounting=None,
            owner_observation=None, global_work_snapshot=None,
            patches_retained_until_process_exit=True, shared_journals_sealed=False,
            no_retries_authorized=True, unknown_tail=None,
            wall_ns=time.monotonic_ns()-control.began,
            own_cpu_ns=time.process_time_ns()-control.cpu)
        publish_json(control.root/"COST_AND_FINAL_UNKNOWN.json", result)
        return result
    errors = []
    def saved(phase, operation):
        try:
            return operation()
        except BaseException as error:
            errors.append(dict(phase=phase, type=type(error).__name__,
                error=str(error), traceback="".join(traceback.format_exception(error))[:16384]))
            return None
    for index, patch in enumerate(reversed(control._patches)):
        saved("restore_patch_"+str(index), patch.stop)
    view = None if control.owner is None else saved("final_owner", lambda: control.capture("final"))
    owner_binding = None
    if view is not None:
        raw = saved("owner_original_file", lambda: read_bounded(control.root/"final.owner.json", MAX_CONTROL))
        if raw is not None:
            owner_binding = dict(path=str(control.root/"final.owner.json"),
                bytes=len(raw), sha256=digest(raw), poisoned=view["poisoned"],
                local_transition=None if view["context"] is None else view["context"]["local_transition"],
                publications=publication_counts(view), consumed_origins=len(view["consumed_readouts"]),
                attempted_readout_labels=len(view["readout_attempts"]))
    owner_seal = None if control.owner is None else saved(
        "owner_journal_seal", control.owner.seal_journal)
    authorities = {}
    for name, registry in (("MODEL", control.registry),
            ("INPUT", None if control.inputs is None else control.inputs.registry)):
        if registry is None:
            continue
        events = saved(name+"_events", registry.events)
        if events is not None:
            saved(name+"_original_records", lambda name=name, events=events:
                write_new(control.root/(name+".jsonl"),
                          b"".join(raw+b"\n" for raw in events), MAX_BINARY))
        status = saved(name+"_status", registry.status)
        if status is not None:
            saved(name+"_status_file", lambda name=name, status=status:
                publish_json(control.root/(name+"_FINAL.json"), dict(status=status)))
        authorities[name] = dict(events=None if events is None else len(events), status=status)
    risk_events = None if control.risk is None else saved("actual_risk_events", control.risk.events)
    risk_status = None if control.risk is None else saved("actual_risk_status", control.risk.status)
    risk_returns = None
    if risk_events is not None:
        saved("risk_original_records", lambda: write_new(control.root/"RISK.jsonl",
            b"".join(raw+b"\n" for raw in risk_events), MAX_BINARY))
        parsed_risk = saved("risk_prefix_parse", lambda: tuple(decoded(raw) for raw in risk_events))
        if parsed_risk is not None:
            risk_returns = sum(item.get("actual_ledger_snapshot_returned") is True
                               for item in parsed_risk)
    if risk_status is not None:
        saved("risk_status_file", lambda: publish_json(control.root/"RISK_FINAL.json", risk_status))
    port_summary = None
    if control.port is not None:
        status = saved("port_status", control.port.status)
        if status is not None:
            observed = dict(status, attempts=tuple(dict(bytes=len(raw), sha256=digest(raw))
                                                   for raw in status["attempts"]))
            saved("port_status_file", lambda: publish_json(control.root/"PORT_FINAL.json", observed))
        port_summary = saved("original_readout_prefixes", lambda:
            readout_prefixes(control.port, control.port._owner_token, control.root/"readout-observations"))
    host_summary = saved("original_host_prefixes", lambda:
        worker_prefixes(tuple(control.workers), control.root/"host-observations"))
    with control._count_lock:
        counters = dict(control.counts)
    if not control.journal_failed:
        saved("final_control_observation", lambda: control.event("case_final_observation",
            dict(counters=counters, retention_errors=errors)))
    control_seal = saved("control_journal_seal", control.journal.seal)
    risk_path = control.risk_record["path"]
    risk_after = saved("existing_risk_file_after", lambda:
        read_bounded(Path(risk_path), MAX_BINARY))
    result = dict(case=control.case["id"], completion_unknown=False, counters=counters,
        actual_readout_accounting=port_summary, actual_host_accounting=host_summary,
        owner_observation=owner_binding, owner_event_prefix=owner_seal,
        authority=authorities, risk_observations=None if risk_events is None else len(risk_events),
        actual_risk_snapshot_returns=risk_returns,
        risk_return_tail_unknown=(risk_events is None or risk_returns != len(risk_events)),
        risk_status=risk_status, existing_risk_file_after=None if risk_after is None else
            dict(path=risk_path, bytes=len(risk_after), sha256=digest(risk_after)),
        control_event_prefix=control_seal, retention_errors=errors,
        cache_before=control.cache_before, cache_after=router.exp_bounds.cache_info()._asdict(),
        wall_ns=time.monotonic_ns()-control.began, own_cpu_ns=time.process_time_ns()-control.cpu,
        cost_scope="through final observations; outer runner includes complete process and writes",
        hia_calls=0, ordinary_execute_calls=0, statistical_reservations=0,
        new_ledger_creates=0, original_trajectory_replays=0)
    publish_json(control.root/"COST_AND_FINAL.json", result)
    return result
