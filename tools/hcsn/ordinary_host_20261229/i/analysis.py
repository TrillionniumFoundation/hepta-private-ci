"""Source-anchored projections only. Never create a signature or contact a service."""
from itertools import product
from collections import Counter
from pathlib import Path
import json
import re
import modify
import replay
import postrun
from modify import A,W,DURABLE,HOST,HERE,KEYS,port,verify_h
from verify_h import sequence

def ledger_sources(roots):
    proof={}
    for line in (HERE/'ledger-proof.tsv').read_text().splitlines():
        mode,oid,path=line.split('\t')
        assert path not in proof
        proof[path]=(mode,oid)
    subtree='998dbfce8ac3e79c72ad94f86c03c53609c321b4'
    assert verify_h.tree(proof)==subtree
    assert f'040000\t{subtree}\thepta-learning-ledger' in (HERE.parent/'h/proof-1.tsv').read_text().splitlines()
    bodies={}
    for name in ('causal_v2','historical_append','production','durable','ledger','model'):
        suffix='src/'+name+'.rs'
        root=roots['current'] if name in ('ledger','model') else roots['main']
        raw=(root/'codex-rs/hepta-learning-ledger'/suffix).read_bytes()
        assert proof[suffix]==('100644',port.blob(raw))
        bodies[name]=raw.decode()
    return bodies

def inspect(roots):
    if not __debug__:raise ValueError('assertions required')
    pin,src,h,ich,ch,*_=replay.compute(roots)
    assert pin==json.loads((HERE/'J.json').read_bytes())
    allsrc=src|h|ich|ch
    ledger=ledger_sources(roots)
    causal,prod,core=ledger['causal_v2'],ledger['production'],ledger['ledger']
    old=src[DURABLE]
    live=allsrc[DURABLE]
    owner=allsrc[A+'shared_terminal_runtime.rs']
    host=allsrc[HOST]
    capture=allsrc[A+'native_terminal_capture.rs']
    seq=sequence
    # Three collision checks in the generic helper, four in the actual writer and replay.
    fields=('principal','controller','credential_chain','signing_key')
    general=causal[causal.index('pub fn verify_independent_roles('):causal.index('pub enum OutcomeTerminalityV1')]
    assert re.findall(r'if generator\.(\w+) == observer\.\1',general)==['principal_id','credential_chain_digest','signing_key_digest']
    seq(prod,'pub fn append_outcome(', 'self.trust.verifier().verify(', 'verified.principal() != &outcome.observer',
        'decision.objective_digest != self.trust.verifier().objective_digest()', 'ensure_independent_from_decision(decision, &verified)?;',
        'observer_controller_id: verified.controller_id().clone()', 'self.commit(expected_predecessor, event)')
    seq(prod,'fn ensure_independent_from_decision(', 'decision.generator_id == principal.principal_id',
        'decision.generator_controller_id == *observer.controller_id()',
        'decision.generator_credential_chain_digest == principal.credential_chain_digest',
        'decision.generator_signing_key_digest == principal.signing_key_digest','"generator/observer independence"')
    seq(core,'fn validate_authenticated_outcome(', 'decision.policy_id == outcome.observer_id',
        'decision.controller_id.as_ref() == Some(&outcome.observer_controller_id)',
        'decision.credential_chain_digest == Some(outcome.observer_credential_chain_digest)',
        'decision.signing_key_digest == Some(outcome.observer_signing_key_digest)',
        'LedgerError::PolicySelfLabelsOutcome','validate_authenticated_outcome_state(outcome)?',
        'LedgerError::OutcomeLineageRootExists','LedgerError::OutcomePredecessorEpisodeMismatch',
        'LedgerError::OutcomeRevoked','LedgerError::OutcomePredecessorNotHead')
    seq(core,'fn validate_authenticated_outcome_state(', 'AuthenticatedOutcomeTerminality::Pending',
        'outcome.value.is_some()', 'outcome.correction_predecessor.is_some()',
        'AuthenticatedOutcomeTerminality::Censored', 'outcome.value.is_some()', 'outcome.censoring_reason.is_none()',
        'AuthenticatedOutcomeTerminality::Terminal', '(Some(observed_at), Some(_), Some(finalized_at))',
        'outcome.censoring_reason.is_some()', 'observed_at > outcome.latest_observable_at','finalized_at < observed_at')
    seq(capture,'async fn commit_native_terminal(', 'require_original_decision(', 'current != prepared.binding',
        '&signed.outcome_evidence','&signed.relation_evidence','observer.principal() != relation.principal()',
        'observer.controller_id() != relation.controller_id()', 'writer.append_outcome(', 'let post_source',
        'if !unchanged', 'Error::AdmissionChanged {', 'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(')
    seq(owner,'self.execute(command.request, &state, &cancellation).await',
        'if matches!(state.automation_admission_ready(), Ok(true))','&& !cancellation.is_cancelled()',
        'SharedTerminalRuntimeReplyV1::Append(receipt)', 'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged',
        'SharedTerminalRuntimeErrorV1::AdmissionChanged', 'command.response.send(result)',
        'Request::CommitNativeTerminal { prepared, signed } => Reply::Append','self.commit_native_terminal(')
    seq(ledger['model'],'pub enum AppendDisposition {','Appended,','IdempotentReplay,','pub struct AppendReceipt {','pub disposition: AppendDisposition')
    seq(core,'fn prepare(', 'normalize_event(&mut event)?', 'existing_digest','LedgerError::IdentityConflict',
        'disposition: AppendDisposition::IdempotentReplay','self.validate_event(&event)?','disposition: AppendDisposition::Appended')
    seq(ledger['durable'],'fn append(', 'prepared.record.predecessor_chain_digest != expected_predecessor',
        'prepared.disposition == AppendDisposition::IdempotentReplay', '.apply(prepared)', 'let frame = encode_frame(')
    seq(prod,'fn commit(', 'if lag == 1', 'replay.disposition != AppendDisposition::IdempotentReplay',
        'self.backend.append(expected_predecessor, event)?','receipt.sequence.get() <= before_witness.anchor.sequence',
        'return Ok(receipt)', 'self.witness.advance(', 'IndeterminateAfterLedgerCommit')
    seq(ledger['historical_append'],'pub fn historical_outcome_receipt(', 'self.historical_record(&outcome.record_id)',
        'evidence.principal_id != original.observer_id','evidence.payload_digest != Digest32::of_bytes(&outcome_signing_payload_v2(outcome))',
        'authentication_digest: signed_evidence_digest(evidence)','self.historical_receipt(')
    seq(live,'pub async fn run_intelligence_with_durable_learning(', 'self.run_intelligence_with_durable_learning_detailed(',
        'pub async fn run_intelligence_with_durable_learning_detailed(', 'NativeAppendTraceV1::unavailable()', 'self.run_durable_traced(',
        'async fn run_durable_traced(','.run_intelligence(', 'control.native_capture_record(&request_id)',
        '.reconcile_capture(', 'return Ok(NativeDurableLearningRunOutputV1 { output, capture });',
        'PrepareNativeTerminal', 'capture_prepared(', 'async fn capture_prepared(', 'control.begin_native_capture(',
        '.submit(&record.request,','trace.stage = NativeAppendStageV1::LiveObserverPending',
        'trace.stage = NativeAppendStageV1::LiveObserverRefused','control.record_native_capture_response(',
        'let signed = match signed_response(', 'let candidate = Box::new(NativeObserverAttributionV1',
        'correction_predecessor: signed.outcome.watermark.correction_predecessor.clone()',
        'terminality: signed.outcome.watermark.terminality','CommitNativeTerminal {',
        'let (path, recovery) = match reply','CommitPath::Normal','SharedTerminalRuntimeErrorV1::AdmissionChanged',
        'CommitPath::PostcheckFailed', 'error.recovery()', 'let (witnessed, disposition) = match &recovery',
        '(true, receipt.disposition)', '(false, receipt.disposition)', 'let stage = append_stage(path, witnessed)',
        'observation: fresh_observation(stage, disposition, candidate)', 'NativeDurableCaptureV1::KnownCommit {')
    seq(live,'fn fresh_observation<T>(', 'NativeAppendDispositionV1::Appended => after_checks(stage, evidence)',
        'NativeAppendDispositionV1::IdempotentReplay => None', 'fn after_checks<T>(',
        '(stage == NativeAppendStageV1::AcknowledgedAfterChecks).then_some(evidence)')
    # Legacy durable value, callbacks and journal transport stay intact.
    enum='pub enum NativeDurableCaptureV1 {'
    assert live[live.index(enum):].split('\n}',1)[0]==old[old.index(enum):].split('\n}',1)[0]
    assert live[:live.index(enum)]==old[:old.index(enum)]
    for token in ('.run_intelligence(', '.submit(&record.request,', '::CommitNativeTerminal {', '.query(&record.request,', '::HistoricalOutcome {'):
        assert old.count(token)==live.count(token)==1
    seq(host,'pub async fn run_next(', 'self.run_next_detailed(', 'pub async fn run_next_detailed(',
        'self.execute_turn(', 'async fn execute_turn(', 'driver.run_intelligence_with_durable_learning_detailed(',
        'pub async fn serve<R>(', 'self.serve_detailed(', 'move |old, _| report(old)', 'pub async fn serve_detailed<R>(',
        'self.execute_turn(', 'Err(error) => (Err(error), NativeAppendTraceV1::unavailable())',
        'report(OrdinaryNativeReportV1 { run_id, result }, trace)?')
    actual=[p for p in (ich|ch) if (ich|ch)[p]!=(src|h)[p]]
    assert len(actual)==4
    # All assignments are boolean predicates over effects, no evidence fixtures.
    groups=Counter()
    discrepant=[]
    for values in product((False,True),repeat=4):
        principal,controller,credential,key=values
        generic=not (principal or credential or key)
        writer=not any(values)
        groups[(generic,writer)]+=1
        if generic!=writer:discrepant.append([k for k,v in zip(fields,values) if v])
    assert groups=={(True,True):1,(True,False):1,(False,False):14} and discrepant==[['controller']]
    # Abstract gate truth table. Includes counterfactual path combinations.
    marks=('Pending','Censored','Terminal')
    rows=Counter()
    for route,witnessed,kind,terminality in product(('normal','postcheck_failed','other_recovery'),(True,False),
                                                   ('Appended','IdempotentReplay'),marks):
        if not witnessed:stage='CommittedWitnessUnconfirmed'
        else:stage={'normal':'AcknowledgedAfterChecks','postcheck_failed':'AcknowledgedPostcheckFailed',
                    'other_recovery':'OtherRecoveredAcknowledgement'}[route]
        i=stage=='AcknowledgedAfterChecks'
        j=i and kind=='Appended'
        assert j==(route=='normal' and witnessed and kind=='Appended')
        rows['abstract']+=1
        rows['I_live_ack']+=int(i)
        rows['J_new_record']+=int(j)
        rows['J_replay_new_record']+=int(j and kind=='IdempotentReplay')
        rows['J_nonterminal_new_record']+=int(j and terminality!='Terminal')
    assert rows==dict(abstract=36,I_live_ack=6,J_new_record=3,J_replay_new_record=0,J_nonterminal_new_record=2)
    # Read errors have their own state, so they cannot acquire fabricated field values.
    state=allsrc[A+'state.rs']
    seq(state,'fn native_terminal_capture_run(', 'receipt.revision <= observation.handoff_revision',
        'terminal_revision: receipt.revision', 'generation: receipt.generation',
        'authority_epoch: receipt.authority_epoch', 'fence_digest: receipt.fence_digest.parse()',
        'deadline_ms: receipt.deadline_ms')
    seq(state,'fn automation_admission_ready(', 'self.refresh_generation()?', 'runtime.admission_open', '!runtime.fenced')
    seq(owner,'fn require_admission(', 'state.automation_admission_ready()? && !cancellation.is_cancelled()')
    seq(capture, 'let post_source =', 'prepared.binding.run.clone()', 'current == prepared.binding')
    kraw=postrun.addition(capture)
    assert 'prepared.binding.run.clone()' not in kraw
    seq(kraw, 'fn current_post_run(', 'actual.ok().filter(|current| current == expected)')
    seq(allsrc[A+'native_terminal_capture_protocol.rs'], 'pub struct NativeTerminalRunBindingV1 {',
         'pub terminal_revision:', 'pub generation:', 'pub authority_epoch:', 'pub fence_digest:', 'pub deadline_ms:')
    post=Counter()
    for source,gate,run,outer in product(('same','different','missing'),(True,False),[None,*range(32)],(True,False)):
        ok=source=='same' and outer
        k=ok and gate and run==0
        post['assignments']+=1
        post['J_predicate']+=int(ok)
        post['K_predicate']+=int(k)
        post['J_only_with_readable_drift_and_inner_gate']+=int(ok and gate and run not in (None,0))
    assert post==dict(assignments=396,J_predicate=66,K_predicate=1,J_only_with_readable_drift_and_inner_gate=31)
    return dict(analysis='necessary predicates only, no claimed authorized transactions',
                ledger_package='998dbfce8ac3e79c72ad94f86c03c53609c321b4',
                identity=dict(axes=list(fields),cases=16,generic_compatible=2,writer_compatible=1,disagreement=discrepant),
                receipt=dict(rows),postcheck=dict(post),new_model_calls=0,observer_calls=0,ledger_writes=0,
                establishes_correctness=False,qualified=False)

if __name__=='__main__':
    p=modify.roots_parser()
    a=p.parse_args()
    print(json.dumps(inspect({k:getattr(a,k) for k in KEYS}),sort_keys=True,indent=2))
