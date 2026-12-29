"""Generate a deterministic, reviewable source patch. Never edit an input checkout."""
from pathlib import Path
from hashlib import sha1, sha256
from difflib import unified_diff
import argparse
import json

REVISIONS = {
    'main':'4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5',
    'robust':'f564ad396e3142fa306b6a40305c6c24b33f539d',
    'rsi':'4c70ce172c273b4acd582653c9253a76ae28609f',
}
HERE=Path(__file__).resolve().parent
A='codex-rs/hepta-agentd/src/'
W='codex-rs/hepta-infer-worker-host/src/'
SOURCE_PIN='285247d827bd9fa7af8fc4e96e4260e1e7fd02007ebaf367e9c9bf630194dc0b'


def blob(b):
    return sha1(b'blob %d\0'%len(b)+b).hexdigest()


def source(roots):
    raw=(HERE/'sources.json').read_bytes()
    if sha256(raw).hexdigest()!=SOURCE_PIN:
        raise ValueError('source list changed')
    result={}
    for branch,pins in json.loads(raw).items():
        result[branch]={}
        for p,oid in pins.items():
            b=(roots[branch]/p).read_bytes()
            if blob(b)!=oid:
                raise ValueError(f'{branch} {p}')
            result[branch][p]=b.decode()
    return result


def once(s,a,b):
    if s.count(a)!=1:
        raise ValueError(a[:100])
    return s.replace(a,b)


def objective(s):
    # Retain receipt and input equality checks from robust. The live prompt
    # owner is independent on this branch. Preserve the signed body by borrow.
    s=(s[:s.index('use std::sync::Arc;')]+
       s[s.index('use codex_hepta_intelligence::'):s.index('use codex_hepta_prompt_optimizer::')]+
       'use codex_hepta_types::AuthorityPosture;\nuse crate::AgentdError;\n\n'+
       s[s.index('/// Exact host-selected'):s.index('/// Worker-owned')]+
       """impl<'a> AgentdCanonicalObjectiveMaterialV1<'a> {
"""+s[s.index('    pub(super) fn new('):s.index('    /// Observe the same live')]+
       """    pub fn signed_payload(&self) -> &[u8] {
        self.payload
    }

"""+s[s.index('    pub(crate) fn require_record'):])
    s=s.replace("prompt: Arc<AgentdPromptPipelineOwner>,","payload: &'a [u8],")
    s=once(s,'            prompt,','            payload,')
    s=once(s,'if self.record != record','''if codex_hepta_types::Digest32::of_bytes(self.payload) != record.authentication.signed_body_digest
            || self.record != record''')
    return s


def patch(inputs):
    main,robust,rsi=(inputs[k] for k in ('main','robust','rsi'))
    out={}
    def add(path, body):
        if path in main or path in out:
            raise ValueError('unexpected replaced source')
        out[path]=body
    def swap(path, a, b):
        out[path]=once(out.get(path,main[path]),a,b)

    # Use the exact atomic bootstrap and configuration slots of the RSI branch.
    out[A+'config.rs']=rsi[A+'config.rs']
    add(A+'intelligence_bootstrap.rs',rsi[A+'intelligence_bootstrap.rs'])
    add(A+'objective_canonical_input.rs',objective(robust[A+'objective_canonical_input.rs']))
    out[A+'intelligence_evaluation.rs']=robust[A+'intelligence_evaluation.rs']
    for f in ('ordinary_run.rs','selected_request.rs'):
        add(A+f,(HERE/f).read_text())
    add(W+'ordinary_native.rs',(HERE/'ordinary_native.rs').read_text())
    swap(A+'lib.rs','mod intelligence_ingress;', '''mod intelligence_ingress;
mod intelligence_bootstrap;
mod ordinary_run;
mod selected_request;
pub use intelligence_bootstrap::{AgentdIntelligenceBootstrapV1, bootstrap_agentd_intelligence_v1};
pub use intelligence_product::AgentdSelectedEvaluationPortV1;
pub use objective_runtime::AgentdCanonicalObjectiveMaterialV1;
pub use ordinary_run::{
    AgentdAdmittedTurnV1, AgentdDecisionEvidenceOwnerV1, AgentdOrdinaryInputsV1,
    AgentdOrdinaryOwnerV1, AgentdOrdinaryPortsV1, AgentdOrdinaryProviderV1,
};
pub use selected_request::AgentdSelectedTextOwnerV1;''')
    swap(W+'native_app_server.rs','mod durable_learning;', '''mod durable_learning;
#[path = "ordinary_native.rs"]
mod ordinary;
pub use ordinary::{OrdinaryNativeConfigV1, OrdinaryNativeWorkerV1};''')
    runtime=A+'shared_terminal_runtime.rs'
    swap(runtime,'pub struct SharedTerminalRuntimeBootstrapV1 {','''pub struct SharedTerminalRuntimeBootstrapV1 {
    paired_sender: mpsc::Sender<protocol::Command>,''')
    swap(runtime,'impl SharedTerminalRuntimeBootstrapV1 {','''impl SharedTerminalRuntimeBootstrapV1 {
    /// This endpoint belongs to the exact receiver consumed by into_owner.
    pub fn paired_handle(&self) -> SharedTerminalRuntimeHandleV1 {
        SharedTerminalRuntimeHandleV1 { sender:self.paired_sender.clone() }
    }
''')
    swap(runtime,'                owner: SharedTerminalRuntimeOwnerV1 {','''                paired_sender: sender.clone(),
                owner: SharedTerminalRuntimeOwnerV1 {''')

    ingress=A+'intelligence_ingress.rs'
    swap(ingress,'pub trait AgentdIntelligenceInvocationProviderV1: Send + Sync {',
         '''pub trait AgentdIntelligenceInvocationProviderV1: Send + Sync {
    fn build_published(
        &self, identity: &AgentdIdentity, record: &RunStartRecordV1,
        _material: &crate::AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<(AgentdIntelligenceInvocationV1,Option<crate::AgentdOrdinaryPortsV1>), AgentdError> {
        Ok((self.build(identity,record)?,None))
    }
''')
    submit=A+'objective_runtime.rs'
    swap(submit,'mod input;', '''mod input;
#[path = "objective_canonical_input.rs"]
mod canonical_input;
pub use canonical_input::AgentdCanonicalObjectiveMaterialV1;''')
    swap(submit,'match agentd.start_canonical_intelligence(&record).await? {',
         '''let material = AgentdCanonicalObjectiveMaterialV1::new(
                    &source, &self.profile, &context, &published, &record, &payload,
                );
                match agentd.start_published_intelligence(&record, Some(&material)).await? {''')

    product=A+'intelligence_product.rs'
    swap(product,'use evaluation::AgentdEvaluationSessionV1;', '''#[cfg(test)]
use evaluation::AgentdEvaluationSessionV1;
use evaluation::{AgentdEvaluationMaterialV1,AgentdEvaluationSourceV1};
pub use evaluation::AgentdSelectedEvaluationPortV1;''')
    swap(product,'    selected_candidate: Option<StableId>,','''    selected_candidate: Option<StableId>,
    ordinary: Option<crate::ordinary_run::SelectedWork>,''')
    swap(product,'            selected_candidate: None,','''            selected_candidate: None,
            ordinary: None,''')
    out[product]=out[product].replace('Option<AgentdEvaluationSessionV1>', 'Option<AgentdEvaluationSourceV1>')
    swap(product,'        let receipt =\n            optimize(request)', '''        let original = self.ordinary.as_ref().map(|_| request.clone());
        let receipt =
            optimize(request)''')
    swap(product,'        Self::receipt(\n            input,\n            "prompt.optimizer",', '''        if let (Some(stage),Some(original)) = (self.ordinary.as_mut(),original) {
            stage.remember(original,receipt.receipt_digest);
        }
        Self::receipt(
            input,
            "prompt.optimizer",''')
    swap(product,'        let receipt = compile(request).map_err(|_| Self::reject(input.stage, "context compile"))?;',
        '''        if let Some(work) = self.ordinary.take() {
            let id = self.selected_candidate.as_ref().ok_or_else(|| Self::reject(input.stage,"no selection"))?;
            let digest = work.compile(id, request, input.budget_micros)
                .map_err(|_| Self::reject(input.stage,"selected context"))?;
            Self::within_budget(input,started)?;
            return Self::receipt(input,"context.compiler",digest,CanonicalPortDecisionV1::Continue);
        }
        let receipt = compile(request).map_err(|_| Self::reject(input.stage, "context compile"))?;''')
    before=out[product]
    swap(product,before[before.index('        if request.objective_digest',before.index('    fn evaluate_candidate(')):
                        before.index('        Self::within_budget(input, started)?;',before.index('    fn evaluate_candidate('))],
         '''        let candidate = self.selected_candidate.as_ref()
            .ok_or_else(|| Self::reject(input.stage,"evaluation selection"))?;
        let session = Self::take(
            &mut self.evaluation_session,
            input.stage,
            "signed evaluation",
        )?;
        let started = Instant::now();
        let receipt = session.evaluate(input,candidate,request)?;
''')
    runner=A+'intelligence_product_runner.rs'
    swap(runner,'self.prepare_with_run_fence(request, inputs, generation, fence)',
         'self.prepare_with_run_fence(request, inputs, generation, fence, None)')
    swap(runner,'        self.prepare_with_run_fence(\n            request,', '''        self.prepare_published(record,request,inputs,None).await
    }

    pub(crate) async fn prepare_published(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        worker: Option<crate::ordinary_run::WorkerPorts>,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        self.prepare_with_run_fence(
            request,''')
    swap(runner,'            record.snapshot.fence_digest.to_string(),','''            record.snapshot.fence_digest.to_string(),
            worker,''')
    swap(runner,'        fence_digest: String,','''        fence_digest: String,
        worker: Option<crate::ordinary_run::WorkerPorts>,''')
    swap(runner,'''        let evaluation_session = match inputs.signed_evaluation.take() {
            None => None,
            Some(signed) => {''','''        let (material,selected) = match (inputs.signed_evaluation.take(),worker) {
            (None,None) => (None,None),
            (Some(signed),None) => (Some(AgentdEvaluationMaterialV1::Prebuilt(Box::new(signed))),None),
            (None,Some(worker)) => (Some(AgentdEvaluationMaterialV1::ForSelected(worker.evaluation)),Some(worker.selected)),
            (Some(_),Some(_)) => return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier),
        };
        let evaluation_session = match material {
            None => None,
            Some(material) => {''')
    swap(runner,'Some(AgentdEvaluationSessionV1 {','Some(AgentdEvaluationSourceV1 {')
    swap(runner,'                    signed,','                    material,')
    swap(runner,'let mut ports = AgentdOwnerPortsV1::new(inputs, evaluation_session);',
         '''let mut ports = AgentdOwnerPortsV1::new(inputs, evaluation_session);
            ports.ordinary = selected;''')
    service=A+'intuition_policy_serving.rs'
    signature=main[service][main[service].index('#[allow(clippy::too_many_arguments)]\npub(crate) fn authenticate_canonical_intuition('):
                            main[service].index('    let started = Instant::now();')]
    swap(service,signature,signature+'''    authenticate_with_ordinary(state,product,request,episode_id,run_snapshot_digest,canonical,now,None)
}

'''+signature.replace('authenticate_canonical_intuition(', 'authenticate_with_ordinary(').replace('    now: u64,','''    now: u64,
    stage: Option<&mut crate::ordinary_run::PolicyStage>,'''))
    swap(service,'        // The commit samples the owner clock after acquiring the writer.', '''        let decision_evidence = match stage {
            None => decision_evidence,
            Some(stage) if decision_evidence.is_none() => {
                stage.prepare(&policy_prepared,expected_ledger_head,canonical)?
            }
            Some(_) => return Err(AgentdError::Invalid("ambiguous decision source".into())),
        };
        // The commit samples the owner clock after acquiring the writer.''')
    swap(A+'intuition_policy_admission.rs','impl CanonicalIntuitionAdmissionV2 {','''impl CanonicalIntuitionAdmissionV2 {
    pub(crate) fn outcome(&self) -> &AgentdIntelligenceAdmittedOutcomeV1 {
        &self.outcome
    }
''')

    state=A+'state.rs'
    swap(state,'        // This check precedes every early return, including an entirely absent',
         '''        self.start_published_intelligence(record,None).await
    }

    pub(crate) async fn start_published_intelligence(
        &self,
        record: &RunStartRecordV1,
        material: Option<&crate::AgentdCanonicalObjectiveMaterialV1<'_>>,
    ) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError>
    {
        // This check precedes every early return, including an entirely absent''')
    swap(state,'        let invocation = provider.build(&self.identity, record)?;', '''        let (invocation,ordinary) = match material {
            Some(publication) => provider.build_published(&self.identity,record,publication)?,
            None => (provider.build(&self.identity,record)?,None),
        };
        let (worker,mut stage) = match ordinary {
            None => (None,None),
            Some(ports) => {
                let (work,stage) = ports.split();
                (Some(work),Some(stage))
            }
        };''')
    swap(state,'            .prepare_for_run_start(record, request, inputs)',
         '            .prepare_published(record, request, inputs, worker)')
    swap(state,'crate::intuition_policy_serving::authenticate_canonical_intuition(',
         'crate::intuition_policy_serving::authenticate_with_ordinary(')
    swap(state,'                policy_now,','''                policy_now,
                stage.as_mut(),''')
    swap(state,'''        crate::intuition_policy_service::finish_canonical_admission(
            admission,
            authenticated_intuition,
        )
        .map(Some)''','''        let admitted = crate::intuition_policy_service::finish_canonical_admission(
            admission, authenticated_intuition,
        )?;
        if let Some(stage) = stage {
            let delivery = self.require_current_run_start(record)
                .and_then(|_| stage.deliver(self.identity(),record,&admitted));
            if let Err(source) = delivery {
                if let Some(receipt) = admitted.policy_receipt() {
                    return Err(crate::AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy {
                        receipt: receipt.clone(), source: Box::new(source),
                    }.into());
                }
                return Err(source);
            }
        }
        Ok(Some(admitted))''')
    return out


def render(main,changes):
    return ''.join(''.join(unified_diff(main.get(p,'').splitlines(True),changes[p].splitlines(True),
                                          fromfile='a/'+p if p in main else '/dev/null',
                                          tofile='b/'+p)) for p in sorted(changes))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in REVISIONS:
        parser.add_argument(k,type=Path)
    parser.add_argument('--diff',type=Path)
    parser.add_argument('--emit',action='store_true')
    args=parser.parse_args()
    inputs=source({k:getattr(args,k) for k in REVISIONS})
    out=patch(inputs)
    data=render(inputs['main'],out).encode()
    path=HERE/'result.json'
    summary={'commits':REVISIONS,'inputs':SOURCE_PIN,'diff_sha256':sha256(data).hexdigest(),
             'git_blobs':{p:blob(s.encode()) for p,s in sorted(out.items())},
             'upstream_inputs':{k:len(v) for k,v in inputs.items()},
             'whole_workspace_compiled':False,'ordinary_live_run':False}
    encoded=(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode()
    if args.emit:
        path.write_bytes(encoded)
    elif path.read_bytes()!=encoded:
        raise ValueError('generated source differs')
    if args.diff:
        with args.diff.open('xb') as f:
            f.write(data)
    print('INT02 patch',len(out),len(data),sha256(data).hexdigest())
