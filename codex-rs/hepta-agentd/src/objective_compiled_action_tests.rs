//! Real signed publication forwards the actual compiler's action material.
//! Other canonical owners still use the explicit existing qualification fixture.
//! No candidate support, utility, Context profile or use authority is minted.

use super::*;

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_objective::CompileDisposition;
use codex_hepta_objective::ConfirmationPolicy;
use codex_hepta_objective::ObjectiveCompileReceipt;
use codex_hepta_objective::canonical_native_objective_semantic_bytes_v1;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use pretty_assertions::assert_eq;
use serde_json::json;

#[derive(Clone, Debug, Eq, PartialEq)]
struct CompiledObservation {
    record: RunStartRecordV1,
    compiled: ObjectiveCompileReceipt,
    publication: RunStartAppendReceipt,
}

struct CompiledCaptureProvider {
    inner: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    seen: Arc<Mutex<Vec<CompiledObservation>>>,
    stop_after_observation: bool,
}

impl AgentdIntelligenceInvocationProviderV1 for CompiledCaptureProvider {
    fn build(
        &self,
        _published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the actual signed route must pass the retained compilation");
    }

    fn build_from_published_objective(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.seen
            .lock()
            .expect("capture")
            .push(CompiledObservation {
                record: objective.record().clone(),
                compiled: objective.compiled_objective().clone(),
                publication: objective.publication().clone(),
            });
        if self.stop_after_observation {
            return Err(AgentdError::Invalid(
                "independent canonical owner inputs unavailable".to_string(),
            ));
        }
        let published = objective.run_start_view(identity)?;
        let mut invocation = self.inner.build(&published)?;
        invocation.inputs.objective_envelope = objective.source().clone();
        invocation.inputs.objective_profile = objective.profile().clone();
        invocation.inputs.objective_context = objective.context().clone();
        Ok(invocation)
    }
}

fn assert_same_durable_compilation(observed: &CompiledObservation) {
    let objective = &observed.compiled.objective;
    assert_eq!(
        canonical_native_objective_semantic_bytes_v1(objective),
        observed.record.objective_semantic_bytes
    );
    assert_eq!(
        objective.semantic_digest,
        observed.record.snapshot.objective_digest
    );
    assert_eq!(
        objective.hard_constraint_digest,
        observed.record.snapshot.hard_constraint_digest
    );
    assert_eq!(observed.compiled.disposition, CompileDisposition::Compiled);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_published_compilation_reaches_the_canonical_provider() {
    let seen = Arc::new(Mutex::new(Vec::new()));
    let captured = Arc::clone(&seen);
    let test = InputFixture::start(move |inner| {
        Arc::new(CompiledCaptureProvider {
            inner,
            seen: captured,
            stop_after_observation: false,
        })
    })
    .await;
    let response = test
        .client
        .objective_start(test.request.clone())
        .await
        .expect("original signed route");
    assert!(matches!(
        response,
        ObjectiveStartOutcome::Admitted { receipt } if receipt.disposition == "canonical_ready"
    ));
    let values = seen.lock().expect("capture").clone();
    let [actual] = values.as_slice() else {
        panic!("one actual provider call");
    };
    assert_same_durable_compilation(actual);
    let observed = test
        .owner
        .get(&id(&test.request.body.run_id))
        .expect("actual owner")
        .expect("published record");
    assert_eq!(actual.record, *observed.record());
    assert_eq!(actual.publication.record_digest, observed.record_digest());
    assert_eq!(actual.publication.chain_digest, observed.chain_digest());
    assert_eq!(
        actual
            .compiled
            .objective
            .legal_actions
            .iter()
            .map(|action| { (action.id.as_str(), action.confirmation) })
            .collect::<Vec<_>>(),
        vec![
            ("abstain", ConfirmationPolicy::NotRequired),
            ("action.read", ConfirmationPolicy::NotRequired),
        ]
    );
    assert!(
        test.client
            .run_status(test.request.body.run_id.clone())
            .await
            .expect("actual run owner")
            .is_some()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_published_actions_preserve_confirmation_without_granting_a_run() {
    let seen = Arc::new(Mutex::new(Vec::new()));
    let captured = Arc::clone(&seen);
    let test = InputFixture::start(move |inner| {
        Arc::new(CompiledCaptureProvider {
            inner,
            seen: captured,
            stop_after_observation: true,
        })
    })
    .await;
    let mut request = test.request.clone();
    let mut source: serde_json::Value =
        serde_json::from_str(&request.body.source_envelope_json).expect("source");
    source["structuredIntent"]["confirmationActionClasses"] = json!(["read"]);
    let parsed =
        decode_source_envelope_json_v1(&serde_json::to_vec(&source).expect("source bytes"))
            .expect("original source decoder");
    source["intentDigest"] = json!(
        canonical_objective_intent_digest_v1(&parsed)
            .expect("original intent")
            .to_string()
    );
    request.body.source_envelope_json = serde_json::to_string(&source).expect("source");
    sign_request(&test._fixture, &mut request);
    let error = test
        .client
        .objective_start(request.clone())
        .await
        .expect_err("missing independent owner inputs stay unavailable")
        .to_string();
    assert!(
        error.contains("independent canonical owner inputs unavailable"),
        "{error}"
    );
    let values = seen.lock().expect("capture").clone();
    let [actual] = values.as_slice() else {
        panic!("one authenticated provider call");
    };
    assert_same_durable_compilation(actual);
    assert_eq!(
        actual
            .compiled
            .objective
            .legal_actions
            .iter()
            .map(|action| { (action.id.as_str(), action.confirmation) })
            .collect::<Vec<_>>(),
        vec![
            ("abstain", ConfirmationPolicy::NotRequired),
            ("action.read", ConfirmationPolicy::Required),
        ]
    );
    let observed = test
        .owner
        .get(&id(&request.body.run_id))
        .expect("actual owner")
        .expect("durable publication is retained");
    assert_eq!(actual.record, *observed.record());
    assert_eq!(actual.publication.record_digest, observed.record_digest());
    assert_eq!(observed.authority(), AuthorityPosture::DENY_ALL);
    assert!(
        test.client
            .run_status(request.body.run_id)
            .await
            .expect("actual run owner")
            .is_none()
    );
    test.stop().await;
}
