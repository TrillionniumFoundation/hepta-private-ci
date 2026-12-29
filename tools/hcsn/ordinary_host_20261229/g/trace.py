"""Static evidence index. Positions constrain source order, not runtime reachability."""
from pathlib import Path
import argparse
import json
import combined
import candidate
import port
from port import A,W

RULES=[
('install',W+'ordinary_native.rs',['driver.turn_start_authorizer.is_none()', 'AgentdOrdinaryProviderV1::bind(', 'Arc::ptr_eq(', '.paired_handle()', 'bootstrap_agentd_intelligence_v1(agentd, bootstrap)?']),
('trust',A+'intelligence_bootstrap.rs',['shared_terminal.require_identity(', 'shared_terminal.require_policy_host(', 'writer.verifier().trust_digest()', 'writer.trust_distribution_digest()', 'config.install_intelligence_bootstrap(']),
('publication',A+'objective_runtime.rs',['let payload = objective_payload(', 'let source = decode_source_envelope_json_v1(', 'compile_and_publish_objective_run_v1(', '(published, record)', 'AgentdCanonicalObjectiveMaterialV1::new(', 'agentd.start_published_intelligence(']),
('inputs',A+'objective_canonical_input.rs',['pub(crate) fn require_record(', 'of_bytes(self.payload)', 'self.published.run_start != record.snapshot','canonical_native_objective_semantic_bytes_v1(', 'pub(crate) fn require_inputs(']),
('material',combined.ORD,['material.require_record(record)?', 'RunStartAppendDisposition::Appended','self.owner.open(', 'material.require_inputs(', 'bind_actions(', 'bind_registry_text(']),
('registration',combined.REG,['binding.validate()', 'verify_token_price(selected,binding)?;', 'PromptRoleV2::UserTemplate', 'binding.digest() != selected.support_digest', 'item.content_digest != binding.payload_digest','binding.expires_unix_ms']),
('read',combined.REG,['fn read(&self)', 'dereference_realization_v2(', 'verify_delivery(&self.candidate', 'fn resolve(', 'String::from_utf8(token.read()?.payload)', 'guard.send(token)']),
('selection',A+'intelligence_product.rs',['stage.remember(original,receipt.receipt_digest)', 'decide_calibrated_v2(', 'self.selected_candidate = Some(', 'request.run_snapshot_digest != input.snapshot_digest','work.compile(id, request, input.budget_micros)','fn evaluate_candidate(']),
('compile',A+'selected_request.rs',['optimize(self.prompts.clone())', 'receipt.receipt_digest != self.portfolio','!receipt.selected.contains(candidate)','owner.resolve(selected, remaining)?','item.content_digest != Digest32::of_bytes(', 'compile(context)', 'compiled.context_digest.is_zero()']),
('evaluation',A+'intelligence_evaluation.rs',['AgentdEvaluationMaterialV1::ForSelected(', 'context_receipt_digest: input.predecessor_digest','selected_candidate_id: candidate.clone()', 'port.material_for_use(', 'AgentdEvaluationSessionV1 {']),
('policy',A+'intuition_policy_serving.rs',['.prepare_intuition_policy_v3(', 'require_outcome_parity(', 'stage.prepare(', '.commit_intuition_policy_v3(', 'require_outcome_parity(']),
('reserve',combined.ORD,['prepared.production_decision()', 'actual.selected_candidate_id != *candidate_id', 'self.text.try_recv()', 'self.guard.try_recv()', 'guard.refresh()?', 'self.output.reserve()', 'evidence(prepared, predecessor)?']),
('admit',A+'state.rs',['provider.build_published(', 'invocation.validate(', 'prepare_published(', 'authenticate_with_ordinary(', '.start_run(', '.attach_context(', 'finish_canonical_admission(', 'stage.deliver(', 'AdmissionFailedAfterPolicy {']),
('deliver',combined.ORD,['admitted.policy_receipt()', 'policy.production_record_id', 'run_receipt.idempotent', 'admitted.binding_digest()', 'pending.guard.refresh()?', 'self.output.enqueue(pending.permit,','self.tx.try_send(turn(permit))']),
('worker',W+'ordinary_native.rs',['self.turns.recv()', 'turn.into_local_turn(', 'guard.require_current(&self.config.model)?', 'expected_revision,', 'context_digest:context.to_string()', 'prompt,', 'NativeDurableTerminalLearningV1::new(', 'runtime.clone()', 'decision,', 'driver.run_intelligence_with_durable_learning(']),
('journal',W+'native_run_control.rs',['native_source_payload_digest(', 'control.reserve_native(', 'NativeReservationState::Reserved', 'self.reconcile_existing(', '.run_once(']),
('dispatch',W+'native_app_server.rs',['let turn_params = TurnStartParams {','text: prompt,','authorizer.claim(', '.run_mark_dispatched(', 'authorizer.recheck_prompt(&started.model)', 'verified_use.enter(', 'send_authorized_turn_start(']),
('observer',W+'native_terminal_durable_learning.rs',['pub async fn run_intelligence_with_durable_learning(', '.run_intelligence(', 'control.native_capture_record(', 'capture_observation(', 'PrepareNativeTerminal {','control.begin_native_capture(', '.submit(&record.request,', 'control.record_native_capture_response(', 'signed_response(&record,', 'CommitNativeTerminal {']),
('outcome',A+'native_terminal_capture.rs',['async fn commit_native_terminal(', 'Arc::ptr_eq(', 'require_original_decision(', 'bind_current_source(', 'LearningEvidenceRoleV1::Observer,', 'signed.outcome_evidence,', 'LearningEvidenceRoleV1::Observer,', 'signed.relation_evidence,', 'observer.controller_id() != relation.controller_id()', 'writer.append_outcome(', 'Error::AdmissionChanged {']),
]

def trace(roots):
    src=candidate.load(roots)['main']|combined.change(roots)
    rows=[]
    for phase,p,needles in RULES:
        text=src[p]
        lines=[]
        cursor=0
        for token in needles:
            try:pos=text.index(token,cursor)
            except ValueError:raise ValueError((phase,p,token)) from None
            cursor=pos+len(token)
            lines.append(text.count('\n',0,pos)+1)
        rows.append(dict(phase=phase,source=p,blob=port.blob(text.encode()),lines=lines))
    return json.dumps(dict(revision='G',static_only=True,rules=rows),indent=2,sort_keys=True)+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in port.REVISIONS:p.add_argument(k,type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    data=trace({k:getattr(a,k) for k in port.REVISIONS})
    if a.emit:
        with a.emit.open('x') as f:f.write(data)
    elif data!=(Path(__file__).with_name('trace.json')).read_text():
        raise ValueError('index changed')
    print('static source order checks',len(RULES),sum(len(n) for k,p,n in RULES))
