"""Revision B binds text to the Agentd-owned durable prompt registry."""
from pathlib import Path
import json
import argparse
import sys
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import port
from port import A,W,once

EXTRA='0c6fea18da1bd052f465b2bdc17683ed71fbfc3e59e66e1b041e2bf22efc429a'
def load(roots):
    data=port.source(roots)
    pins=(HERE/'additional.json').read_bytes()
    assert sha256(pins).hexdigest()==EXTRA
    for branch,group in json.loads(pins).items():
        for p,h in group.items():
            b=(roots[branch]/p).read_bytes()
            assert port.blob(b)==h
            data[branch][p]=b.decode()
    return data


def patch(data):
    out=port.patch(data)
    def edit(p,a,b):
        out[p]=once(out[p],a,b)
    prompt=A+'prompt_runtime.rs'
    out[prompt]=data['main'][prompt]+'''
#[path = "prompt_runtime_registry.rs"]
mod registry_read;
pub use registry_read::{PromptRegistryCurrentV1,AgentdPromptGuardV1};
pub(crate) use registry_read::bind_registry_text;
'''
    sub=A+'prompt_runtime_registry.rs'
    out[sub]=data['robust'][sub].split('#[cfg(test)]')[0]+(HERE/'registered.rs').read_text()
    root=A+'lib.rs'
    edit(root,'mod prompt_runtime;','''mod prompt_runtime;
pub use prompt_runtime::{PromptRegistryCurrentV1,AgentdPromptGuardV1};''')
    p=A+'objective_canonical_input.rs'
    old=data['robust'][p]
    out[p]=old[:old.index('/// Worker-owned')] + """impl<'a> AgentdCanonicalObjectiveMaterialV1<'a> {
"""+old[old.index('    pub(super) fn new('):]
    edit(p,"    record: &'a RunStartRecordV1,\n    prompt:", "    record: &'a RunStartRecordV1,\n    payload: &'a [u8],\n    prompt:")
    edit(p,"        record: &'a RunStartRecordV1,\n        prompt:", "        record: &'a RunStartRecordV1,\n        payload: &'a [u8],\n        prompt:")
    edit(p,'            record,\n            prompt,','            record,\n            payload,\n            prompt,')
    edit(p,'    pub fn objective_envelope(','''    pub fn signed_payload(&self) -> &[u8] { self.payload }
    pub(crate) fn prompt(&self) -> Arc<AgentdPromptPipelineOwner> { Arc::clone(&self.prompt) }

    pub fn objective_envelope(''')
    edit(p,'if self.record != record','''if codex_hepta_types::Digest32::of_bytes(self.payload) != record.authentication.signed_body_digest
            || self.record != record''')
    edit(A+'objective_runtime.rs','&record, &payload,','&record, &payload, agentd.prompt_pipeline_owner(),')
    p=A+'ordinary_run.rs'
    edit(p,'    pub text: Box<dyn AgentdSelectedTextOwnerV1>,','''    pub enumeration: codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1,
    pub classified_items: Vec<codex_hepta_context_compiler::ContextItem>,''')
    edit(p,'    registry: Digest32,\n}', '''    registry: Digest32,
    guard:oneshot::Receiver<crate::AgentdPromptGuardV1>,
}''')
    edit(p,'let AgentdOrdinaryInputsV1 { invocation, text, evaluation, decision }', 'let AgentdOrdinaryInputsV1 { invocation, enumeration, classified_items, evaluation, decision }')
    edit(p,'        Ok((invocation, Some(AgentdOrdinaryPortsV1 {','''        let (text,guard) = crate::prompt_runtime::bind_registry_text(
            material,&inputs.prompt_request,enumeration,classified_items,
        )?;
        Ok((invocation, Some(AgentdOrdinaryPortsV1 {
            guard,''')
    edit(p,'    pending: Option<Pending>,','''    pending: Option<Pending>,
    guard:oneshot::Receiver<crate::AgentdPromptGuardV1>,''')
    edit(p,'    permit: mpsc::OwnedPermit<AgentdAdmittedTurnV1>,','''    permit: mpsc::OwnedPermit<AgentdAdmittedTurnV1>,
    guard:crate::AgentdPromptGuardV1,''')
    edit(p,'text, output:self.output, pending:None','text, output:self.output, pending:None, guard:self.guard')
    edit(p,'        let permit = self.output.clone().try_reserve_owned()', '''        let guard = self.guard.try_recv().map_err(|_| invalid("registry guard missing"))?;
        guard.refresh()?;
        let permit = self.output.clone().try_reserve_owned()''')
    edit(p,'            bytes, permit,','            bytes, permit, guard,')
    edit(p,'        let _sender = pending.permit.send(AgentdAdmittedTurnV1 {','''        pending.guard.refresh()?;
        let _sender = pending.permit.send(AgentdAdmittedTurnV1 {
            guard:pending.guard,''')
    edit(p,'pub struct AgentdAdmittedTurnV1 {','''pub struct AgentdAdmittedTurnV1 {
    guard:crate::AgentdPromptGuardV1,''')
    edit(p,'Digest32,String,NativeTerminalDecisionV1), AgentdError>', 'Digest32,String,NativeTerminalDecisionV1,crate::AgentdPromptGuardV1), AgentdError>')
    edit(p,'self.envelope,self.bytes,self.exact))','self.envelope,self.bytes,self.exact,self.guard))')
    p=W+'native_app_server.rs'
    edit(p,'pub trait TurnStartAuthorizer: Send + Sync {','''pub trait TurnStartAuthorizer: Send + Sync {
    /// Additional freshness fence. Existing claims and FinalUse still apply.
    fn recheck_prompt(&self, _model:&str) -> Result<()> { Ok(()) }''')
    edit(p,'        let send_budget = match remaining_before(adapter_intent.deadline_ms, monotonic_deadline) {',
        '''        if let Err(error) = authorizer.recheck_prompt(&started.model) {
            control.abort_native_before_effect(
                pre_effect_abort, "registered prompt unavailable before final use".to_string(),
            )?;
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err(error);
        }
        let send_budget = match remaining_before(adapter_intent.deadline_ms, monotonic_deadline) {''')
    p=W+'ordinary_native.rs'
    edit(p,'let (expected_revision,context,envelope,prompt,decision)', 'let (expected_revision,context,envelope,prompt,decision,guard)')
    edit(p,'        let run_id = decision.decision.episode_id.to_string();','''        guard.require_current(&self.config.model)?;
        let run_id = decision.decision.episode_id.to_string();''')
    edit(p,'        self.driver.run_intelligence_with_durable_learning(','''        let actual = &self.driver.config;
        let authorizer = GuardedAuthorizer {
            inner:self.driver.turn_start_authorizer.clone().ok_or("missing native authorizer")?,
            guard, model:actual.model.clone(),
        };
        let driver=AppServerModelDriver {
            config:super::NativeWorkerConfig {
                agentd_socket:actual.agentd_socket.clone(), agent_id:actual.agent_id.clone(),
                generation:actual.generation, model:actual.model.clone(), timeout:actual.timeout,
            },
            observation_owner:self.driver.observation_owner.clone(),
            turn_start_authorizer:Some(Arc::new(authorizer)),
        };
        driver.run_intelligence_with_durable_learning(''')
    out[p]+=(HERE/'authorizer.rs').read_text()
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in port.REVISIONS:
        parser.add_argument(k,type=Path)
    parser.add_argument('--diff',type=Path)
    parser.add_argument('--after-a',type=Path)
    args=parser.parse_args()
    src=load({k:getattr(args,k) for k in port.REVISIONS})
    out=patch(src)
    for path,base in ((args.diff,src['main']),(args.after_a,src['main']|port.patch(src))):
        if path:
            touched={k:v for k,v in out.items() if v!=base.get(k)}
            delta=port.render(base,touched).encode()
            with path.open('xb') as f:f.write(delta)
            print(path.name,len(touched),len(delta),sha256(delta).hexdigest())
