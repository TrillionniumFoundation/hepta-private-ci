//! Real ObjectiveStart publication reaches the evaluator factory only after
//! material, invocation and current AuthBus/Fleet checks. These unprepared
//! fixtures deliberately stop before owner execution and grant no readiness.

use std::path::PathBuf;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::OwnerBindingV1;

use crate::AgentdEvaluationBindingV1;
use crate::AgentdSelectedEvaluationPortV1;
use crate::AgentdSignedEvaluationV1;

use super::*;

const OPEN_UNAVAILABLE: &str = "selected evaluator owner is not deployed";

#[derive(Clone, Copy)]
enum Case {
    OpenUnavailable,
    MissingLearningTrust,
    ChangedObjective,
    ChangedInvocation,
    RevokedDuringBuild,
}

struct UnavailableEvaluation {
    calls: Arc<AtomicUsize>,
}

impl AgentdSelectedEvaluationPortV1 for UnavailableEvaluation {
    fn material_for_use(
        &mut self,
        _binding: &AgentdEvaluationBindingV1,
        _remaining_micros: u64,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Err(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: digest("unavailable evaluator fixture"),
        })
    }
}

struct HooksProvider {
    case: Case,
    revocation: Option<(PathBuf, Vec<u8>)>,
    built: Mutex<Vec<RunStartRecordV1>>,
    opened: Mutex<Vec<RunStartRecordV1>>,
    evaluation_calls: Arc<AtomicUsize>,
}

impl AgentdIntelligenceInvocationProviderV1 for HooksProvider {
    fn build_published(
        &self,
        _identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.built.lock().unwrap().push(record.clone());
        let mut value = crate::intelligence_product::unprepared_invocation_fixture();
        value.inputs.objective_envelope = objective.objective_envelope().clone();
        value.inputs.objective_profile = objective.objective_profile().clone();
        value.inputs.objective_context = objective.objective_context().clone();
        value.request.run_id = record.snapshot.run_id.clone();
        value.request.legal_candidates.state_digest = record.snapshot.objective_digest;
        // Bind only the invocation identity. No authority file, evaluation
        // trust or seven-owner readiness is manufactured by this test.
        let generation = Generation::new(record.snapshot.generation).unwrap();
        let owners = [
            "objective.compiler",
            "utility.ndu",
            "neuron.runtime",
            "prompt.optimizer",
            "intuition.policy",
            "context.compiler",
            "learning.eval",
        ]
        .into_iter()
        .map(|owner| OwnerBindingV1 {
            owner_id: id(owner),
            generation,
            implementation_digest: digest(owner),
            key_digest: digest(owner),
            key_epoch: 1,
        })
        .collect();
        value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(
            CanonicalSnapshotRequestV1 {
                objective_digest: record.snapshot.objective_digest,
                authority_epoch: record.snapshot.authority_epoch,
                body_generation: generation,
                configuration_digest: digest("unprepared hook configuration"),
                revocation_frontier_digest: digest("unprepared hook frontier"),
                owner_bindings: owners,
            },
        )
        .unwrap();
        match self.case {
            Case::ChangedObjective => {
                value.inputs.objective_envelope.locale = "substituted".to_string();
            }
            Case::ChangedInvocation => {
                value.request.run_id = id("another-run");
            }
            Case::RevokedDuringBuild => {
                let (path, bytes) = self.revocation.as_ref().unwrap();
                std::fs::write(path, bytes).unwrap();
            }
            Case::OpenUnavailable | Case::MissingLearningTrust => {}
        }
        Ok(value)
    }

    fn selected_evaluation(
        &self,
        _identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn AgentdSelectedEvaluationPortV1>>, AgentdError> {
        self.opened.lock().unwrap().push(record.clone());
        match self.case {
            Case::MissingLearningTrust => Ok(Some(Box::new(UnavailableEvaluation {
                calls: Arc::clone(&self.evaluation_calls),
            }))),
            Case::OpenUnavailable
            | Case::ChangedObjective
            | Case::ChangedInvocation
            | Case::RevokedDuringBuild => Err(AgentdError::Protocol(OPEN_UNAVAILABLE.to_string())),
        }
    }
}

#[tokio::test]
async fn signed_objective_opens_evaluation_only_for_exact_current_invocation_and_forwards_port() {
    for case in [
        Case::OpenUnavailable,
        Case::MissingLearningTrust,
        Case::ChangedObjective,
        Case::ChangedInvocation,
        Case::RevokedDuringBuild,
    ] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let revocation = if matches!(case, Case::RevokedDuringBuild) {
            let mut trust: serde_json::Value =
                serde_json::from_slice(&std::fs::read(&fixture.trust_file).unwrap()).unwrap();
            trust["revoked"] = serde_json::Value::Bool(true);
            Some((fixture.trust_file.clone(), serde_json::to_vec(&trust).unwrap()))
        } else {
            None
        };
        let owner = input_owner(&fixture);
        let calls = Arc::new(AtomicUsize::new(0));
        let provider = Arc::new(HooksProvider {
            case,
            revocation,
            built: Mutex::new(Vec::new()),
            opened: Mutex::new(Vec::new()),
            evaluation_calls: Arc::clone(&calls),
        });
        attach_runner(&fixture);
        assert!(
            fixture
                .state
                .intelligence_invocation
                .set(provider.clone())
                .is_ok()
        );
        let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
        let ingress = request(&fixture, /*sequence*/ 1, &["read"]);
        let error = client.objective_start(ingress.clone()).await.unwrap_err();
        let expected_error = match case {
            Case::OpenUnavailable => OPEN_UNAVAILABLE,
            Case::MissingLearningTrust => "InvalidAuthorityVerifier",
            Case::ChangedObjective => "canonical provider substituted host-admitted objective inputs",
            Case::ChangedInvocation => "canonical intelligence invocation does not match",
            Case::RevokedDuringBuild => "durable run-start authentication is not current",
        };
        assert!(error.to_string().contains(expected_error), "{error}");
        let observed = owner.get(&id(&ingress.body.run_id)).unwrap().unwrap();
        assert_eq!(
            provider.built.lock().unwrap().as_slice(),
            &[observed.record().clone()]
        );
        let expected_opened = match case {
            Case::OpenUnavailable | Case::MissingLearningTrust => vec![observed.record().clone()],
            Case::ChangedObjective | Case::ChangedInvocation | Case::RevokedDuringBuild => Vec::new(),
        };
        assert_eq!(*provider.opened.lock().unwrap(), expected_opened);
        assert_eq!(calls.load(Ordering::SeqCst), 0);
        assert!(
            client
                .run_status(ingress.body.run_id)
                .await
                .unwrap()
                .is_none()
        );
        assert!(
            !fixture
                .state
                .identity()
                .home_root
                .join("unprovisioned-canonical-authority.json")
                .exists()
        );
        cancellation.cancel();
        task.await.unwrap().unwrap();
    }
}

#[path = "objective_provider_budget_tests.rs"]
mod provider_budget;
