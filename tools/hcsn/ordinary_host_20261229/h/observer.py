"""Enumerate necessary capture conditions and receipt projections. Never mint evidence."""
from pathlib import Path
from itertools import product
import re
import json
import argparse
import runtime
import port
from port import A,W
from verify_h import sequence
HERE=Path(__file__).resolve().parent


def review(roots):
    if not __debug__:raise ValueError('assertions required')
    src=runtime.load(roots)['main']|runtime.patch(roots)
    for p,oid in json.loads((HERE/'observer_sources.json').read_bytes()).items():
        raw=(roots['latest']/p).read_bytes()
        assert raw==(roots['main']/p).read_bytes() and port.blob(raw)==oid
        src[p]=raw.decode()
    learning=src[W+'native_terminal_learning.rs']
    state=src[A+'state.rs']
    protocol=src[A+'native_terminal_capture_protocol.rs']
    wire=src[W+'native_terminal_observer_wire.rs']
    terminal=src[A+'native_terminal_capture_wire.rs']
    durable=src[W+'native_terminal_durable_learning.rs']
    capture=src[A+'native_terminal_capture.rs']
    transport=src[W+'native_terminal_observer_transport.rs']
    journal=src['codex-rs/hepta-infer-core/src/native_capture_journal.rs']
    recovery=src[A+'shared_terminal_runtime_protocol.rs']
    phase=dict(re.findall(r'NativeTerminalPhysicalStatusV1::(\w+) => crate::RunPhase::(\w+)',state))
    assert phase=={'Completed':'Succeeded','Failed':'Failed','Interrupted':'Cancelled'}
    sequence(learning,'fn capture_observation(', '!output.terminal_observed',
             'output.owner_authority != NativeOwnerAuthority::ObservedReady',
             'record.observation.as_ref() != Some(output)', 'NativeRunStatus::Indeterminate => return Err(')
    sequence(state,'fn native_terminal_capture_run(', '!receipt.terminal_observed','receipt.phase != phase',
             'receipt.generation != generation','receipt.revision <= observation.handoff_revision',
             'receipt.context_digest.as_deref()', 'receipt.compilation_receipt_digest.as_deref()')
    sequence(journal,'fn validate_native(', 'NativeReservationState::Released', 'output.terminal_observed',
             'NativeOwnerAuthority::ObservedReady','output.codex_terminal_correlation_digest.is_some()')
    sequence(transport,'NativeObserverOperationV1::Submit => Some(request.request_json.clone())',
             'NativeObserverOperationV1::Query => None', 'decoded.attempt_id != request.attempt_id',
             'decoded.request_digest != request.request_digest')
    sequence(wire,'pub output: NativeRunOutput', 'NativeRunStatus::Indeterminate => return Err(',
             'physical != observed.physical_status','boundary != observed.boundary',
             'self.output.observed_output_tokens != observed.output_tokens',
             'Digest32::of_bytes(self.output.output.as_bytes()) != observed.output_digest')
    sequence(capture,'async fn commit_native_terminal(', 'require_original_decision(', 'current != prepared.binding',
             '&signed.outcome_evidence','&signed.relation_evidence','observer.principal() != relation.principal()',
             'observer.controller_id() != relation.controller_id()', 'writer.append_outcome(', 'let post_source',
             'if !unchanged', 'Error::AdmissionChanged {', 'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(')
    sequence(protocol,'fn native_terminal_outcome_relation_payload_v1(', 'outcome.episode_id != binding.observation.run_id',
             'outcome.support_digest != Digest32::of_bytes(&capture)', 'outcome_signing_payload_v2(outcome)')
    states=re.findall(r'NativeObserverTerminalityWireV1::(\w+) => OutcomeTerminalityV1::\w+',terminal)
    assert states==['Pending','Censored','Terminal']
    sequence(recovery,'pub fn recovery(&self)','Self::AdmissionChanged { recovery } => recovery.as_deref().cloned()',
              'IndeterminateAfterLedgerCommit {','SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged')
    sequence(durable,'control.begin_native_capture(','.submit(&record.request,','control.record_native_capture_response(',
             'let signed = match signed_response(', 'CommitNativeTerminal {','let recovery = match reply {',
             'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt)','Err(error) => match error.recovery()',
             'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(_)', 'SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(_)',
             'NativeDurableCaptureV1::KnownCommit {')
    # A necessary-condition model only. All other identity/clock/signature
    # checks are deliberately outside this Cartesian product.
    flags=['driver_terminal','driver_observed_ready','matching_native_record','agentd_terminal',
           'same_generation','newer_revision','same_context','same_envelope','journal_released']
    accepted=[]
    n=0
    for status,run,values in product([*phase,'Indeterminate'],phase.values(),product([False,True],repeat=len(flags))):
        n+=1
        if phase.get(status)==run and all(values):accepted.append([status,run])
    assert n==6144 and len(accepted)==3
    # This is a projection of matching reply arms, not signed test records.
    projection=[
        ['Append','KnownCommit','LedgerAcknowledged'],
        ['AdmissionChanged after append','KnownCommit','LedgerAcknowledged'],
        ['IndeterminateAfterLedgerCommit','KnownCommit','LedgerCommittedUnacknowledged'],
    ]
    assert len(set(tuple(item[1:]) for item in projection))==2
    return dict(analysis='necessary conditions and source projections only',
                signatures_created=0,physical_executions=0,observers_contacted=0,
                boolean_axes=flags,abstract_cases=n,pass_necessary_conditions=accepted,
                terminality_wire=states,reply_projection=projection,
                projection_classes={'capture_only':1,'capture_and_recovery_variant':2,
                                    'retaining_three_original_branches':3},
                correctness_or_current_use_derived=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    out=json.dumps(review({k:getattr(a,k) for k in [*port.REVISIONS,'latest']}),indent=2,sort_keys=True)+'\n'
    if a.emit:
        with a.emit.open('x') as f:f.write(out)
    elif out!=(HERE/'observer.json').read_text():raise ValueError('changed witness')
    print('Observer condition projection OK')
