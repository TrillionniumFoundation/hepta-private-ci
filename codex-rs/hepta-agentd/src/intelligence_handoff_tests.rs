//! Real signed ObjectiveStart control ingress, the seven existing owner
//! algorithms, actual policy commit and ContextAttached handoff. Credentials
//! are qualification fixtures; physical App Server execution is not claimed.

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::RunStartRecordV1;
use tokio_util::sync::CancellationToken;

use super::*;
use crate::AgentdCanonicalHandoffOwnerV1;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdRetainingIntelligenceComposerV1;
use crate::authbus_dispatch::tests::Fixture as AuthFixture;
use crate::authbus_dispatch::tests::objective_input_tests as objective_fixture;
use crate::intuition_policy_serving::ServingProfile;

#[path = "intelligence_handoff_test_support.rs"]
mod support;

struct InvocationOwner {
    invocation: Mutex<Option<AgentdIntelligenceInvocationV1>>,
}

enum Composition {
    Retaining,
    MissingConsumer,
    RejectPublication,
}

struct RejectPublication(AgentdRetainingIntelligenceComposerV1);

impl AgentdIntelligenceInvocationProviderV1 for RejectPublication {
    fn build(
        &self,
        identity: &crate::AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, crate::AgentdError> {
        self.0.build(identity, record)
    }

    fn retain_original_decision(
        &self,
        original: Arc<crate::AgentdOriginalDecisionHandoffV1>,
    ) -> Result<(), crate::AgentdError> {
        self.0.retain_original_decision(original)
    }

    fn publish_canonical_handoff(
        &self,
        _ready: Arc<crate::AgentdCanonicalReadyHandoffV1>,
    ) -> Result<(), crate::AgentdError> {
        Err(crate::AgentdError::Io(std::io::Error::other(
            "qualification consumer disconnected after real admission",
        )))
    }
}

impl AgentdIntelligenceInvocationProviderV1 for InvocationOwner {
    fn build(
        &self,
        identity: &crate::AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, crate::AgentdError> {
        let invocation =
            self.invocation.lock().unwrap().take().ok_or_else(|| {
                crate::AgentdError::Invalid("qualification input consumed".into())
            })?;
        invocation.validate(identity, record)?;
        Ok(invocation)
    }
}

struct HandoffFixture {
    auth: AuthFixture,
    request: crate::AuthBusObjectiveIngress,
    client: crate::AgentdClient,
    handoffs: Arc<AgentdCanonicalHandoffOwnerV1>,
    expected: crate::NativeTerminalDecisionV1,
    alternate: Arc<crate::AgentdOriginalDecisionHandoffV1>,
    learning: Arc<crate::IntuitionPolicyLearningSink>,
    stop: CancellationToken,
    control: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
}

impl HandoffFixture {
    async fn new(writable_witness: bool, composition: Composition) -> Self {
        let auth = AuthFixture::with_profile(ServingProfile::Production).await;
        let identity = auth.state.identity();
        let mut request = objective_fixture::request(&auth, /*sequence*/ 1, &["read"]);
        let profile_json = objective_fixture::profile_json();
        let profile = codex_hepta_objective::decode_admission_profile_json_v1(&profile_json)
            .expect("original host profile");
        let envelope = codex_hepta_objective::decode_source_envelope_json_v1(
            request.body.source_envelope_json.as_bytes(),
        )
        .expect("original signed source");
        let now = crate::authbus_ingress::now_ms().expect("owner clock");
        let context = ObjectiveAdmissionContextV1 {
            revision: revision(request.body.objective_revision),
            now_unix_micros: now * 1_000,
            selected_profile_digest: profile.digest().expect("profile digest"),
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: id(&request.issuer_id),
                source_digest: envelope.structured_intent.provenance.source_digest,
            },
        };
        let mut owners = owner_bindings();
        let evaluator = owners
            .iter_mut()
            .find(|owner| owner.owner_id.as_str() == "learning.eval")
            .unwrap();
        evaluator.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
        evaluator.key_epoch = 1;
        let mut value = fixture_with_objective(owners, profile, envelope, context);
        value.request.run_id = id(&request.body.run_id);
        value.inputs.intuition_request.decision_id = value.request.run_id.clone();
        let snapshot = &value.request.snapshot;
        value.request.snapshot =
            CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
                objective_digest: snapshot.objective_digest(),
                authority_epoch: snapshot.authority_epoch(),
                body_generation: generation(auth.state.current_generation().unwrap()),
                configuration_digest: snapshot.configuration_digest(),
                revocation_frontier_digest: snapshot.revocation_frontier_digest(),
                owner_bindings: value.owners.clone(),
            })
            .expect("current canonical snapshot");
        value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
        request.body.authority_epoch = value.request.snapshot.authority_epoch();
        request.body.runtime_body_digest = value.inputs.neural_tick.body_digest.to_string();
        objective_fixture::sign_request(&auth, &mut request);
        let binding = AgentdEvaluationBindingV1 {
            run_id: value.request.run_id.clone(),
            objective_digest: value.request.snapshot.objective_digest(),
            snapshot_digest: value.request.snapshot.digest(),
            context_receipt_digest: compile(value.inputs.context_request.clone())
                .expect("actual context compiler")
                .context_digest,
            candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
                value.request.legal_candidates.clone(),
            )
            .expect("actual legal candidates")
            .candidate_set_digest,
            selected_candidate_id: value.inputs.evaluation_request.candidate_id.clone(),
        };
        let (evaluation_trust, evaluation) =
            super::super::evaluation_tests::evidence_fixture(&binding, now);
        value.inputs.signed_evaluation = Some(evaluation);
        let policy = support::signed_policy(
            identity,
            &value.inputs.intuition_request,
            value.request.snapshot.digest(),
            &identity.home_root.join("handoff-learning"),
            now,
            writable_witness,
        );
        let handoffs = Arc::new(
            AgentdCanonicalHandoffOwnerV1::new(
                identity.agent_id.clone(),
                identity.spawn_generation,
                /*maximum_runs*/ 1,
            )
            .unwrap(),
        );
        let authority = identity.home_root.join("handoff-authority.json");
        write_authority_file(
            &authority,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
            .unwrap()
            .with_evaluation_trust(evaluation_trust)
            .unwrap();
        let provider = Arc::new(InvocationOwner {
            invocation: Mutex::new(Some(AgentdIntelligenceInvocationV1 {
                request: value.request,
                inputs: value.inputs,
                intuition_product: Some(policy.product),
            })),
        });
        assert!(auth.state.intuition_policy.set(policy.host).is_ok());
        assert!(
            auth.state
                .intelligence_product
                .set(Arc::new(runner))
                .is_ok()
        );
        let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> = match composition {
            Composition::MissingConsumer => provider,
            Composition::Retaining => Arc::new(AgentdRetainingIntelligenceComposerV1::new(
                provider,
                Arc::clone(&handoffs),
            )),
            Composition::RejectPublication => Arc::new(RejectPublication(
                AgentdRetainingIntelligenceComposerV1::new(provider, Arc::clone(&handoffs)),
            )),
        };
        assert!(auth.state.intelligence_invocation.set(provider).is_ok());
        let input_owner = Arc::new(
            crate::AgentdObjectiveInputOwnerV1::new(
                identity.agent_id.clone(),
                identity.spawn_generation,
                crate::ObjectiveInputCapacityV1 {
                    maximum_records: 2,
                    maximum_objective_bytes: 1_048_576,
                },
            )
            .unwrap(),
        );
        let (client, stop, control) =
            objective_fixture::attach_with_profile(&auth, input_owner, profile_json).await;
        Self {
            auth,
            request,
            client,
            handoffs,
            expected: policy.expected,
            alternate: policy.alternate,
            learning: policy.learning,
            stop,
            control,
        }
    }

    fn records(&self) -> Vec<LedgerRecord> {
        self.learning
            .with_writer(|writer| writer.records())
            .unwrap()
            .unwrap()
    }

    async fn shutdown(self) {
        self.stop.cancel();
        self.control.await.unwrap().unwrap();
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn signed_objective_retains_exact_decision_and_claims_one_consumer() {
    let fixture = HandoffFixture::new(/*writable_witness*/ true, Composition::Retaining).await;
    let result = fixture
        .client
        .objective_start(fixture.request.clone())
        .await
        .unwrap();
    let crate::ObjectiveStartOutcome::Admitted { receipt } = result else {
        panic!("the real canonical request was not admitted");
    };
    assert_eq!(receipt.disposition, "canonical_ready");
    let run_id = id(&fixture.request.body.run_id);
    let original = fixture.handoffs.original(&run_id).unwrap().unwrap();
    assert_eq!(original.original(), &fixture.expected);
    assert_eq!(fixture.records().len(), 1);
    let ready = fixture.handoffs.ready(&run_id).unwrap().unwrap();
    assert_eq!(ready.original(), original.as_ref());
    assert_eq!(ready.run_receipt().phase, crate::RunPhase::ContextAttached);
    assert_eq!(
        ready
            .policy_receipt()
            .learning
            .as_ref()
            .unwrap()
            .event_digest,
        fixture.records()[0].event_digest
    );
    let debug = format!("{original:?} {ready:?}");
    assert!(!debug.contains(fixture.expected.evidence.evidence_id.as_str()));
    assert!(!debug.contains(&format!("{:?}", fixture.expected.evidence.signature)));
    let barrier = Arc::new(std::sync::Barrier::new(2));
    let claims = std::thread::scope(|scope| {
        let workers = ["worker.one", "worker.two"].map(|request_id| {
            let owner = Arc::clone(&fixture.handoffs);
            let barrier = Arc::clone(&barrier);
            let run_id = run_id.clone();
            scope.spawn(move || {
                barrier.wait();
                owner.claim(&run_id, id(request_id))
            })
        });
        workers.map(|worker| worker.join().unwrap())
    });
    assert_eq!(claims.iter().filter(|result| result.is_ok()).count(), 1);
    let claim = claims.into_iter().find_map(Result::ok).unwrap();
    let same = fixture
        .handoffs
        .claim(&run_id, claim.request_id().clone())
        .unwrap();
    assert!(Arc::ptr_eq(&claim, &same));
    drop(claim);
    drop(same);
    assert_eq!(
        fixture
            .handoffs
            .original(&run_id)
            .unwrap()
            .unwrap()
            .original(),
        &fixture.expected
    );
    fixture.shutdown().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_witness_failure_retains_original_without_publishing_dispatch_material() {
    let fixture = HandoffFixture::new(/*writable_witness*/ false, Composition::Retaining).await;
    assert!(
        fixture
            .client
            .objective_start(fixture.request.clone())
            .await
            .is_err()
    );
    assert_eq!(
        fixture.records().len(),
        1,
        "the durable commit really happened"
    );
    let run_id = id(&fixture.request.body.run_id);
    assert_eq!(
        fixture
            .handoffs
            .original(&run_id)
            .unwrap()
            .unwrap()
            .original(),
        &fixture.expected
    );
    assert!(fixture.handoffs.ready(&run_id).unwrap().is_none());
    assert!(
        fixture
            .handoffs
            .claim(&run_id, id("worker.unknown"))
            .is_err()
    );
    fixture.shutdown().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_consumer_failure_preserves_the_committed_original() {
    let fixture = HandoffFixture::new(
        /*writable_witness*/ true,
        Composition::RejectPublication,
    )
    .await;
    assert!(
        fixture
            .client
            .objective_start(fixture.request.clone())
            .await
            .is_err()
    );
    assert_eq!(fixture.records().len(), 1);
    let run_id = id(&fixture.request.body.run_id);
    assert_eq!(
        fixture
            .handoffs
            .original(&run_id)
            .unwrap()
            .unwrap()
            .original(),
        &fixture.expected
    );
    assert!(fixture.handoffs.ready(&run_id).unwrap().is_none());
    fixture.auth.trust(/*revoked*/ true);
    assert!(
        fixture
            .handoffs
            .claim(&run_id, id("worker.after-revoke"))
            .is_err()
    );
    assert_eq!(fixture.records().len(), 1);
    fixture.shutdown().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn missing_composer_refuses_selected_intent_before_ledger_mutation() {
    let fixture =
        HandoffFixture::new(/*writable_witness*/ true, Composition::MissingConsumer).await;
    assert!(
        fixture
            .client
            .objective_start(fixture.request.clone())
            .await
            .is_err()
    );
    assert!(fixture.records().is_empty());
    assert!(
        fixture
            .handoffs
            .original(&id(&fixture.request.body.run_id))
            .unwrap()
            .is_none()
    );
    fixture.shutdown().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn full_handoff_owner_preserves_unknown_intent_and_refuses_without_writes() {
    let fixture = HandoffFixture::new(/*writable_witness*/ false, Composition::Retaining).await;
    assert!(
        fixture
            .client
            .objective_start(fixture.request.clone())
            .await
            .is_err()
    );
    let before = fixture.records();
    assert_eq!(before.len(), 1);
    let retained = fixture
        .handoffs
        .original(&id(&fixture.request.body.run_id))
        .unwrap()
        .unwrap();
    let error = fixture
        .auth
        .state
        .intelligence_invocation
        .get()
        .unwrap()
        .retain_original_decision(Arc::clone(&fixture.alternate))
        .unwrap_err();
    assert!(error.to_string().contains("capacity_refused_before_commit"));
    assert!(
        fixture
            .handoffs
            .original(fixture.alternate.run_id())
            .unwrap()
            .is_none()
    );
    assert!(Arc::ptr_eq(
        &retained,
        &fixture
            .handoffs
            .original(retained.run_id())
            .unwrap()
            .unwrap()
    ));
    assert_eq!(fixture.records(), before);
    fixture.shutdown().await;
}
